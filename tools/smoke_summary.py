"""Compare board runs with what Board A measured on 2026-12-18 (regression check).

Usage: python3 tools/smoke_summary.py runs/<check> runs/<dry> runs/<frame> [runs/<frame --rf> ...]

Each argument is a run folder written by ``python3 -m radar_phase2 board ...``. The kind of run is
read from its status.json. A line says PASS when the run matches the reference below, DIFF when it
does not; the exit code is 0 only if every line passes. The reference values are measurements of
2026-12-18 (coil wiring of round C/D, setting 0.025 V), not specifications: a DIFF means "look", not
"broken". Delays are computed from the measured records (phase slope over the chirp band).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

G, F = 256, 16384
# measured on 2026-12-18; delay = phase-slope delay of IN2 after the AWG trigger pointer, in samples
REFERENCE = {
    # at decimation 256 the delay sits at a random point of a one-sample window (ZOH DAC + averaging ADC);
    # 1.25-2.35 from the first 20 frames was widened to 1.1-2.4 after a frame at 1.18 (18:13 UTC, model
    # offset 1.27, model gain unchanged at 0.774), see SESSION_LOG
    256: {"delay": (1.1, 2.4), "written": (32766, 32771), "ref_gain": (0.45, 0.85)},
    1: {"delay": (39.70, 39.83), "written": (32766, 32773), "ref_gain": (2.85, 3.05)},
}


def phase_delay(codes: np.ndarray, template: np.ndarray, decimation: int) -> float:
    fs = 125e6 / decimation
    band = (19_531.25 * 256 / decimation, 175_781.25 * 256 / decimation)
    x = codes.astype(float)
    x -= np.median(x[:G])
    f = np.fft.rfftfreq(F, 1 / fs)
    T = np.fft.rfft(template)
    use = (np.abs(T) > 0.1 * np.abs(T).max()) & (f >= band[0]) & (f <= band[1])
    phase = np.unwrap(np.angle(np.fft.rfft(x[G:G + F])[use] / T[use]))
    return float(-np.polyfit(f[use], phase, 1)[0] * fs / (2 * np.pi))


def line(ok: bool, text: str) -> tuple[bool, str]:
    return ok, f"{'PASS' if ok else 'DIFF'}  {text}"


def summarise(run: Path) -> list[tuple[bool, str]]:
    status = json.loads((run / "status.json").read_text())
    out: list[tuple[bool, str]] = []
    board = status.get("board") or {}
    kind = board.get("mode") or ("frame" if "coil_frames" in status else status.get("mode"))
    out.append(line(status.get("status") == "COMPLETE", f"{run.name}: status {status.get('status')}"
                    + (f" ({status.get('error')})" if status.get("error") else "")))
    if kind == "check":
        caps = board.get("capabilities", {})
        out.append(line(caps.get("missing") == [], f"rp names missing: {caps.get('missing')}"))
        out.append(line(board.get("fpga_state") == "operating", f"FPGA state {board.get('fpga_state')}"))
        out.append(line(board.get("reasons") == [], f"other owners: {board.get('reasons')}"))
    elif kind == "dry":
        out.append(line(board.get("readback_ok") is True, "generator read-back matches"))
        out.append(line(board.get("outputs_ever_enabled") is False, "outputs never enabled"))
        out.append(line(board.get("outputs_off_confirmed") is True, "outputs read back off"))
        out.append(line(board.get("ring_running_without_trigger") is True and board.get("filled") is False,
                        "acquisition armed, no trigger"))
    elif "coil_frames" in status:
        dec = int(status.get("decimation", 256))
        ref = REFERENCE[dec]
        frames = status["coil_frames"]
        rep = status["repeatability"]
        data = np.load(run / "coil_frame.npz")
        template = np.asarray(data["template"], dtype=float)
        delays = [phase_delay(r, template, dec) for r in np.atleast_2d(data["in2_codes"])]
        written = [w[0] for w in rep["written_after_trigger"]]
        gains = [f["evidence"]["ch2"]["gain"] for f in frames]
        band = "5-45 MHz (radiated)" if dec == 1 else "19.5-175.8 kHz"
        out.append(line(status.get("outputs_off_confirmed") is True and all(
            e.get("outputs_off_confirmed") for e in status.get("board_log", []) if e.get("mode") == "frame"),
            f"{len(frames)} frames, {band}: outputs read back off after every frame"))
        out.append(line(all(f["evidence"]["board"]["outputs_requested"] == [1] for f in frames),
                        "OUT1 only, OUT2 never enabled"))
        out.append(line(bool(rep["finite_burst_all"]), "burst ended by itself in every frame"))
        out.append(line(bool(rep["same_trigger_all"]), "both ADC channels share the trigger pointer"))
        lo, hi = ref["delay"]
        out.append(line(all(lo <= d <= hi for d in delays),
                        f"IN2 delay {np.mean(delays):.3f} ± {np.std(delays):.3f} samples "
                        f"(min {min(delays):.3f}, max {max(delays):.3f}; reference {lo}–{hi})"))
        lo, hi = ref["written"]
        out.append(line(all(lo <= w <= hi for w in written),
                        f"samples written after trigger {min(written)}–{max(written)} (reference {lo}–{hi})"))
        lo, hi = ref["ref_gain"]
        out.append(line(all(lo <= g <= hi for g in gains),
                        f"IN2 per volt of setting {np.mean(gains):.3f} ± {np.std(gains):.3f} (reference {lo}–{hi})"))
    else:
        out.append(line(False, f"unknown run kind in {run.name}"))
    return out


def main(argv: list[str]) -> int:
    results: list[tuple[bool, str]] = []
    for arg in argv:
        results += summarise(Path(arg))
    for _, text in results:
        print(text)
    good = all(ok for ok, _ in results) and bool(results)
    print("ALL PASS" if good else "SOME DIFF: look at the lines above")
    return 0 if good else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
