"""Phase 3A. Offline near-field change detection for PRISM coil recordings."""
from __future__ import annotations

import argparse
import csv
import json
from dataclasses import dataclass
from pathlib import Path
from tempfile import mkdtemp

import numpy as np

from radar_phase2.core import M, N, chirp
from radar_phase2.hardware import HIGH_OUTPUT_PEAK_V, MAX_OUTPUT_PEAK_V

FRAME = M * N
GUARD = 256
THRESHOLD = 5.0
LABELS = ("air before", "test", "air after")
# The chirp played at 19.5-175.8 kHz (256), 0.156-1.406 MHz (32), 0.625-5.625 MHz (8), 5-45 MHz (1).
DECIMATIONS = (1, 8, 32, 256)


@dataclass
class Capture:
    decimation: int
    amplitude: float
    template: np.ndarray
    rx: np.ndarray
    ref: np.ndarray
    # recorded with the owner's high-level exception (status high_level: true): settings up to 0.30 V
    high_level: bool = False


def load_run(folder: Path) -> Capture:
    """Read the board frame schema, never a Phase 2 synthetic echo file."""
    status = json.loads((folder / "status.json").read_text(encoding="utf-8"))
    if status.get("status") != "COMPLETE" or status.get("outputs_off_confirmed") is not True:
        raise ValueError("Require a completed recording with confirmed shutdown")
    dec = status["decimation"]
    with np.load(folder / "coil_frame.npz", allow_pickle=False) as data:
        if data["frame"].item() != FRAME or data["guard"].item() != GUARD:
            raise ValueError("Unexpected frame or guard size")
        raw = [np.atleast_2d(data[key]).astype(float) for key in ("in1_codes", "in2_codes")]
        capture = Capture(dec, float(data["amplitude_v"].item()), data["template"], *raw,
                          high_level=status.get("high_level") is True)
    frames = status.get("coil_frames") or [status["coil_frame"]]
    if len(frames) != len(capture.rx):
        raise ValueError("Capture and metadata counts differ")
    for row in frames:
        if (row.get("reference") != "IN2" or row.get("clipped") is not False
                or row.get("finite_burst_complete") is not True
                or row["evidence"].get("same_trigger") is not True
                or row.get("decimation", dec) != dec):
            raise ValueError("Require IN2 reference, no clipping, shared trigger and completed burst")
    return capture


def transfer(capture: Capture, *, details=False):
    """Use interior chirps to avoid edge transients and common trigger delay."""
    rx, ref = capture.rx, capture.ref
    if (rx.ndim != 2 or rx.shape != ref.shape or rx.shape[1] != GUARD + 2 * FRAME
            or not len(rx) or capture.decimation not in DECIMATIONS
            or not 0 < capture.amplitude <= (HIGH_OUTPUT_PEAK_V if capture.high_level else MAX_OUTPUT_PEAK_V)):
        raise ValueError("Invalid coil record geometry or settings")
    template = capture.template
    if (template.shape != (FRAME,) or not np.isfinite(template).all()
            or not np.allclose(template.reshape(M, N), template[:N])):
        raise ValueError("Expected repeated chirps")
    spectra = []
    for raw in (rx, ref):
        if not np.isfinite(raw).all() or np.max(np.abs(raw.astype(float))) >= 8100:
            raise ValueError("Non-finite or clipped ADC record")
        body = raw[:, GUARD:GUARD + FRAME].reshape(-1, M, N)
        spectra.append(np.fft.rfft(body[:, 1:-1], axis=-1))
    y, x = spectra
    power = np.sum(abs(x)**2, axis=1)
    cross = np.sum(y * x.conj(), axis=1)
    coherence = abs(cross)**2 / np.maximum(power * np.sum(abs(y)**2, axis=1), 1e-24)
    t = abs(np.fft.rfft(template[:N]))
    f = np.fft.rfftfreq(N, capture.decimation / 125e6)
    use = ((f >= 5e6 / capture.decimation) & (f <= 45e6 / capture.decimation)
           & (t > 0.1 * t.max()))
    reference = power > 1e-4 * power.max(axis=1, keepdims=True)
    h = cross / np.maximum(power, 1e-24)
    if details:
        # Standard error of the transfer estimate across interior chirps.
        # A deep attenuation can have low coherence yet small absolute error.
        residual = np.maximum(0, np.sum(abs(y)**2, axis=1) - abs(h)**2*power)
        error = np.sqrt(residual / (np.maximum(power, 1e-24)*(M-3)))
        return f[use], h[:, use], reference[:, use], coherence[:, use], error[:, use]
    return f[use], h[:, use], (reference & (coherence >= 0.7))[:, use]


def centre(h):
    return np.median(h.real, axis=0) + 1j * np.median(h.imag, axis=0)


def analyse(before: Capture, test: Capture, after: Capture):
    if len(before.rx) < 8 or min(len(test.rx), len(after.rx)) < 3:
        raise ValueError("Need at least 8 baseline, 3 test and 3 return-to-air frames")
    for run in (test, after):
        if (run.decimation != before.decimation or run.amplitude != before.amplitude
                or not np.array_equal(run.template, before.template)):
            raise ValueError("Mismatched sweep, amplitude or template")
    rf = before.decimation == 1
    if rf:
        # Choose the RF mask from air alone. Do not use the target to select
        # responsive frequencies. Check reference and absolute error separately.
        f, base, ref, coh, _ = transfer(before, details=True)
        _, trial, tr, tc, te = transfer(test, details=True)
        _, control, cr, cc, ce = transfer(after, details=True)
        keep = ref.all(axis=0) & ((coh >= .7).mean(axis=0) >= .75)
    else:
        f, base, valid = transfer(before)
        _, trial, trial_ok = transfer(test)
        _, control, control_ok = transfer(after)
        keep = valid.all(axis=0) & trial_ok.all(axis=0) & control_ok.all(axis=0)
    if keep.sum() < 8:
        raise ValueError("Too few reliable common bins. Check reference and RX coherence")
    h = np.vstack((base, trial, control))[:, keep]
    n, m = len(base), len(trial)
    h0 = centre(h[:n])
    delta = h - h0
    noise = np.median(abs(delta[:n]), axis=0)
    # A relative floor prevents a repeated/quantised ADC value from dominating.
    scale = np.maximum(noise, np.maximum(abs(h0) * 1e-4, 1e-10))
    z = abs(delta) / scale
    # A group of responsive bins is more useful than a single spectral spike.
    quality = np.ones(h.shape, dtype=bool)
    diagnostics = {}
    if rf:
        coherence = np.vstack((coh, tc, cc))[:, keep]
        quality[len(base):] = (np.vstack((tr, cr))[:, keep]
                               & (np.vstack((te, ce))[:, keep] <= .25*abs(h0)))
        diagnostics = dict(coherence=coherence, usable=quality)
        z[~quality] = np.nan
    score = np.array([np.percentile(row[ok], 90) if ok.any() else 0.
                      for row, ok in zip(z, quality)])
    changed = score >= THRESHOLD
    if np.any(quality.mean(axis=1) < .75):
        verdict = "LOW_QUALITY"
    elif changed[:n].mean() >= 0.25 or changed[n+m:].mean() >= 0.25:
        verdict = "UNSTABLE_AIR"
    elif changed[n:n+m].mean() >= 0.75:
        verdict = "SUSTAINED_CHANGE"
    else:
        verdict = "NO_SUSTAINED_CHANGE"
    effect = abs(centre(h[n:n+m]) - h0) / scale
    best = int(np.argmax(effect))
    stages = np.repeat(LABELS, [n, m, len(control)])
    summary = dict(verdict=verdict, min_usable_fraction=float(quality.mean(axis=1).min()), decimation=before.decimation, retained_bins=int(keep.sum()),
                   total_bins=len(f), threshold=THRESHOLD, exploratory_peak_hz=float(f[keep][best]),
                   median_score={s: float(np.median(score[stages == s])) for s in LABELS},
                   frames_above={s: int(changed[stages == s].sum()) for s in LABELS})
    return summary, dict(**diagnostics, frequency_hz=f[keep], h=h, h0=h0, delta=delta, scale=scale,
                         relative_phase_deg=np.angle(h * h0.conj(), deg=True),
                         delta_magnitude=abs(h)-abs(h0), z=z, score=score, stage=stages)


def demo(decimation=256, change=0.045):
    """Synthetic gain/phase perturbation, no physical model of a hand."""
    rng = np.random.default_rng(4321)
    wave = np.tile(chirp(0), M)
    template = wave.real / 1.3

    def make(n, step):
        # Independent common delay and drive gain in each record.
        shift = np.rint(rng.uniform(1, 4, n)).astype(int) if decimation == 256 else np.full(n, 40)
        signal = np.stack([np.roll(wave, lag) for lag in shift])
        signal *= rng.uniform(290, 310, (n, 1))
        rx = signal * 0.55 * (1 - step) * np.exp(1j * (0.45 + step))

        def adc(x):
            data = np.pad(x.real, ((0, 0), (GUARD, FRAME)))
            return np.rint(data + rng.normal(0, 4, data.shape))

        return Capture(decimation, 0.025, template, adc(rx), adc(signal))

    return make(16, 0), make(12, change), make(10, 0)


def save_report(parent, source, summary, data):
    from matplotlib.figure import Figure

    parent.mkdir(parents=True, exist_ok=True)
    out = Path(mkdtemp(dir=parent, prefix="nems-"))
    summary = dict(source=source, **summary)
    (out / "summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n")
    np.savez_compressed(out / "response.npz", **data)
    with (out / "frames.csv").open("w", newline="") as fp:
        writer = csv.writer(fp)
        writer.writerow(["source", "frame", "stage", "change_score", "above_threshold"])
        for i, (stage, score) in enumerate(zip(data["stage"], data["score"]), 1):
            writer.writerow([source, i, stage, score, int(score >= THRESHOLD)])

    fig = Figure(figsize=(10, 7.5), layout="constrained")
    ax, heat, mag, phase = fig.subplots(4, sharex=True, gridspec_kw={"height_ratios": [2, 3, 1.4, 1.4]})
    fig.suptitle(f'PRISM-R   /   {source}   /   {summary["verdict"]}', weight="bold")
    x = np.arange(1, len(data["score"]) + 1)
    ax.plot(x, data["score"], color="#006b69", marker=".", lw=1.6)
    ax.axhline(THRESHOLD, color="#b44b14", ls="--", label="Screening threshold")
    ax.set_ylabel("Change score")
    ax.legend(loc="upper left", fontsize=8)
    divisor, unit = (1e6, "MHz") if summary["decimation"] == 1 else (1e3, "kHz")
    # Preserve gaps between masked bins so they cannot appear as measurements.
    df = 125e6 / summary["decimation"] / N
    bins = np.rint(data["frequency_hz"] / df).astype(int)
    grid = np.arange(bins.min(), bins.max() + 1)
    pixels = np.full((len(grid), len(x)), np.nan)
    pixels[bins - grid[0]] = data["z"].T
    im = heat.pcolormesh(x, grid * df / divisor, pixels, shading="nearest", cmap="magma", vmin=0)
    heat.set_ylabel(f"Frequency ({unit})")
    fig.colorbar(im, ax=heat, label="|ΔH| / scale")
    for a, key, ylabel in [(mag, "delta_magnitude", "Median Δ|H|"),
                            (phase, "relative_phase_deg", "Median Δφ (°)")]:
        a.plot(x, np.median(data[key], axis=1), color="#195887")
        a.set_ylabel(ylabel)
    for stage in LABELS:
        idx = x[data["stage"] == stage]
        ax.text(idx.mean(), 1.03, stage, ha="center", transform=ax.get_xaxis_transform())
        if stage != LABELS[-1]:
            for a in (ax, heat, mag, phase):
                a.axvline(idx[-1] + 0.5, ls=":", color="#8495a5")
    phase.set_xlabel("Recorded frame index (spacing does not represent elapsed time)")
    fig.savefig(out / "near-field.png", dpi=155)
    return out


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, default=Path("runs"))
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--demo", action="store_true")
    group.add_argument("--runs", type=Path, nargs=3, metavar=("AIR_BEFORE", "TEST", "AIR_AFTER"))
    args = p.parse_args(argv)
    try:
        if args.demo:
            recordings, source = demo(), "SIMULATION"
        else:
            if len({path.resolve() for path in args.runs}) != 3:
                raise ValueError("Use three independent capture directories")
            recordings, source = [load_run(path) for path in args.runs], "COIL REPLAY"
        summary, data = analyse(*recordings)
        out = save_report(args.out, source, summary, data)
    except (ValueError, OSError, KeyError, TypeError) as exc:
        p.error(str(exc))
    print(source, summary["verdict"], out)


if __name__ == "__main__":
    main()
