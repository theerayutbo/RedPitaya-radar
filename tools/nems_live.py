"""Phase 3B. Bounded streaming PRISM near-field motion monitor. Defaults to a paced simulation."""
from __future__ import annotations

import argparse
import csv
from collections import deque
import json
from pathlib import Path
from zipfile import BadZipFile
import sys
from tempfile import mkdtemp
import time

import numpy as np

from radar_phase2 import dma_stream as dma
from radar_phase2.core import chirp, M
from tools import nems

WARMUP = 45
PERIOD = 1 / dma.RATE
LAG = 4
LIMIT = 5.0


def spectrum(pair):
    if pair.shape != (2, nems.FRAME) or not np.isfinite(pair).all():
        raise ValueError("Invalid pair of ADC frames")
    padded = np.pad(pair, ((0, 0), (nems.GUARD, nems.FRAME)))
    run = nems.Capture(256, .025, dma.TEMPLATE, padded[:1], padded[1:])
    f, h, valid = nems.transfer(run)
    return f, h[0], valid[0]


class Detector:
    """Causal fixed-background detector. Recent change and displacement have separate scales."""

    def __init__(self):
        self.air = []
        self.history = deque(maxlen=LAG)
        self.hits = 0
        self.hold = 0

    def step(self, pair):
        f, h, valid = spectrum(pair)
        if valid.sum() < 8:
            raise ValueError("Weak reference or too few coherent bins")
        if len(self.air) < WARMUP:
            self.air.append((h, valid))
            if len(self.air) == WARMUP:
                self.mask = np.all([v for _, v in self.air], axis=0)
                if self.mask.sum() < 8:
                    raise ValueError("Unstable reference during baseline")
                base = np.array([x[self.mask] for x, _ in self.air])
                self.freq = f[self.mask]
                self.h0 = nems.centre(base)
                floor = np.maximum(abs(self.h0) * 1e-4, 1e-10)
                self.level_scale = np.maximum(np.median(abs(base-self.h0), axis=0), floor)
                self.step_scale = np.maximum(np.median(abs(base[LAG:]-base[:-LAG]), axis=0), floor)
                self.history.extend(base[-LAG:])
            return "AIR CAL", 0., 0., 0., 0.
        x = h[self.mask]
        good = valid[self.mask]
        if good.sum() < max(8, 0.8 * len(good)):
            raise ValueError("Lost coherence in calibrated band")
        change = abs(x - self.history[0]) / self.step_scale
        level = abs(x - self.h0) / self.level_scale
        self.history.append(np.where(good, x, self.history[-1]))
        motion, offset = np.percentile([change[good], level[good]], 90, axis=1)
        self.hits = self.hits + 1 if motion >= LIMIT else 0
        self.hold = 4 if self.hits >= 2 else max(0, self.hold - 1)
        state = "MOVING" if self.hold else ("OFFSET" if offset >= LIMIT else "QUIET")
        mag = np.median((abs(x) - abs(self.h0))[good])
        phase = np.median(np.angle((x * self.h0.conj())[good], deg=True))
        return state, float(motion), float(offset), float(mag), float(phase)


def demo(count):
    """Repeatable gain/phase ramps with a stationary interval, no tissue or distance model."""
    rng = np.random.default_rng(351)
    wave = np.tile(chirp(0), M)
    for i in range(count):
        fraction = (i-WARMUP)/(count-WARMUP)
        a = np.interp(fraction, [0, .12, .30, .56, .74, 1], [0, 0, 1, 1, 0, 0])
        ref = wave * rng.uniform(270, 310)
        rx = .55 * ref * (1-.12*a) * np.exp(1j*(.45+.14*a))
        pair = np.stack([rx.real, ref.real])
        yield np.rint(pair + rng.normal(0, 3, pair.shape)).astype(np.int16)


def plot(folder, source, rows):
    from matplotlib.figure import Figure
    fig = Figure(figsize=(10, 6), layout="constrained")
    axes = fig.subplots(3, sharex=True)
    t = np.array([r["sample_s"] for r in rows])
    fig.suptitle(f"PRISM-R    /    {source}    /    Near-field motion", weight="bold")
    for ax, key, title in zip(axes, ["motion", "offset", "phase_deg"],
                              ["Motion score", "Offset score", "Median Δφ (°)"]):
        ax.axvspan(0, WARMUP * PERIOD, color="#e2e8f0")
        for r in rows:
            if r["state"] == "MOVING":
                ax.axvspan(r["sample_s"], r["sample_s"]+PERIOD, color="#ffedd5", lw=0)
        ax.plot(t[WARMUP:], [r[key] for r in rows[WARMUP:]], color="#006a70", lw=1.8)
        ax.set_ylabel(title)
        if key != "phase_deg":
            ax.axhline(LIMIT, color="#bc471b", ls="--", lw=1)
        ax.set_xlim(0, t[-1]+PERIOD)
    axes[0].text(0.03, .8, "Air baseline", transform=axes[0].transAxes)
    axes[2].set_xlabel("Sample time (s)     •     Orange shading indicates motion calls")
    fig.savefig(folder / "motion.png", dpi=145)


def run(args):
    detector = Detector()
    rows, raw = [], []
    count = args.frames
    label = "SIMULATION"
    if args.live:
        label = "BOARD DMA"
    elif args.replay:
        with np.load(args.replay, allow_pickle=False) as archive:
            saved = archive["pairs"]
            origin = str(archive["source"])
            if (origin not in ("SIMULATION", "BOARD DMA") or saved.ndim != 3
                    or saved.shape[1:] != (2, nems.FRAME) or saved.dtype != np.int16
                    or float(archive["sample_rate"]) != 125e6 / 256):
                raise ValueError("Invalid Phase 3B recording")
            label = f"REPLAY / {origin}"
            count = len(saved)
    if not 100 <= count <= dma.ba.STREAM_MAX:
        raise ValueError("Use 100 to 210 frames")
    if args.live and args.fast:
        raise ValueError("--fast is for offline input only")
    args.out.mkdir(parents=True, exist_ok=True)
    folder = Path(mkdtemp(prefix="motion-", dir=args.out))
    print(f"{label}  |  Keep coil clear during AIR CAL  |  {folder}", flush=True)
    start = None

    def on_frame(i, elapsed, pair):
        nonlocal start
        now = time.monotonic()
        if start is None:
            start = now
        state, motion, offset, mag, phase = detector.step(pair)
        ms = (time.monotonic()-now) * 1000
        rows.append(dict(index=i, sample_s=i*PERIOD, read_s=elapsed, received_s=now-start,
                         state=state, motion=motion, offset=offset, delta_mag=mag, phase_deg=phase, dsp_ms=ms))
        raw.append(pair)
        if sys.stdout.isatty() or i == 0 or state != rows[-2]["state"]:
            end = "\r" if sys.stdout.isatty() else "\n"
            print(f"{label}  {i+1:3}/{count}  {state:8}  motion {motion:6.1f}  "
                  f"offset {offset:6.1f}  Δφ {phase:+6.2f}°  ", end=end, flush=True)

    meta = dict(source=label, status="INCOMPLETE", nominal_fps=dma.RATE, threshold=LIMIT,
                calibration_frames=WARMUP, motion_lag_frames=LAG)
    try:
        if args.live:
            meta.update(dma.live(args, on_frame), approved_vmax=args.vmax)
        else:
            begin = time.monotonic()
            for i, pair in enumerate(saved if args.replay else demo(count)):
                if not args.fast:
                    time.sleep(max(0., begin+i*PERIOD-time.monotonic()))
                on_frame(i, (i+1)*PERIOD, pair)
        if len(rows) != count:
            raise RuntimeError("Incomplete run")
        dt = rows[-1]["received_s"]
        gaps = np.diff([r["received_s"] for r in rows])
        meta.update(status="COMPLETE", frames=count, received_fps=(count-1)/dt if dt else None,
                    max_host_gap_ms=1000*float(max(gaps)),
                    dsp_p95_ms=float(np.percentile([r["dsp_ms"] for r in rows], 95)),
                    motion_frames=sum(r["state"] == "MOVING" for r in rows),
                    calibrated_bins=len(detector.freq))
        if args.live:
            # No common wall clock is assumed between host and device.
            meta["first_frame_while_capturing"] = rows[0]["read_s"] < (count-1)*PERIOD
            meta["host_pacing_ok"] = bool(abs(dt-(count-1)*PERIOD) < 3*PERIOD and max(gaps) < 3*PERIOD)
            meta["transport_missing_frames"] = count-len(rows)
            meta["hardware_lost_samples"] = None
            if not (meta["host_pacing_ok"] and meta["first_frame_while_capturing"]):
                print("\nWARNING: delayed or batched delivery. Check trace.csv before interpreting motion.")
    finally:
        print()
        (folder / "summary.json").write_text(json.dumps(meta, indent=2, allow_nan=False)+"\n")
        if rows:
            with (folder / "trace.csv").open("w", newline="") as fp:
                writer = csv.DictWriter(fp, fieldnames=rows[0].keys())
                writer.writeheader()
                writer.writerows(rows)
    if not args.replay:
        np.savez(folder / "stream.npz", pairs=np.stack(raw), source=label, sample_rate=125e6 / 256)
    plot(folder, label, rows)
    print(f"{label}  |  {count} pairs  |  {meta['motion_frames']} motion frames  |  "
          f"DSP p95 {meta['dsp_p95_ms']:.2f} ms")
    return folder


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--live", action="store_true", help="Use one finite OUT1 burst on Board A")
    modes.add_argument("--demo", action="store_true", help="Offline synthetic gesture (default)")
    modes.add_argument("--replay", type=Path, help="Phase 3B stream.npz")
    parser.add_argument("--out", type=Path, default=Path("runs"))
    parser.add_argument("--frames", type=int, default=180)
    parser.add_argument("--fast", action="store_true", help="Unpaced offline processing")
    parser.add_argument("--coil-wiring", action="store_true")
    parser.add_argument("--enable-stream", action="store_true")
    parser.add_argument("--allow-board-code", action="store_true")
    parser.add_argument("--vmax", type=float)
    parser.add_argument("--askpass")
    args = parser.parse_args(argv)
    try:
        return run(args)
    except (ValueError, RuntimeError, OSError, KeyError, BadZipFile) as err:
        parser.error(str(err))


if __name__ == "__main__":
    main()
