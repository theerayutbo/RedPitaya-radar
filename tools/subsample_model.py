"""Fit the sub-sample timing model to repeated Board A coil frames.

Usage: python3 tools/subsample_model.py runs/<ts>-board-frame-<id>

Model (theory): the DAC holds each ARB point for 256 clocks (ZOH) and the ADC averages 256 clocks
per decimated sample (averaging on). If the two windows are offset by a fraction a of a sample, each
recorded sample is (1 - a) t[k - n0] + a t[k - n0 - 1], so per frequency
    H(w) = C(w) * exp(-j w n0) * ((1 - a) + a exp(-j w)),   w = 2 pi f / fs,
with C(w) the fixed analog response of the channel and x = n0 + a the frame's offset in samples.
Two fits, both computed from the measured records:

1. IN2 against the template with C a real constant (the reference at the Y is nearly flat);
   compared with a pure delay exp(-j w x) of the same freedom.
2. IN1 and IN2 each with an unknown fixed complex C(w), alternating between C and the per-frame
   offsets; the offsets of the two channels are then compared frame by frame.

Writes ``subsample_model_fit.json`` into the run folder.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

G, F, FS = 256, 16384, 125e6 / 256
BAND_HZ = (19_531.25, 175_781.25)


def responses(run: Path) -> tuple[np.ndarray, dict[str, np.ndarray]]:
    global FS, BAND_HZ
    dec = int(json.loads((run / "status.json").read_text()).get("decimation", 256))
    FS, BAND_HZ = 125e6 / dec, (19_531.25 * 256 / dec, 175_781.25 * 256 / dec)
    data = np.load(run / "coil_frame.npz")
    t = np.asarray(data["template"], dtype=float) * float(data["amplitude_v"])
    f = np.fft.rfftfreq(F, 1 / FS)
    T = np.fft.rfft(t)
    use = (np.abs(T) > 0.1 * np.abs(T).max()) & (f >= BAND_HZ[0]) & (f <= BAND_HZ[1])
    out = {}
    for key, name in (("in1_codes", "IN1"), ("in2_codes", "IN2")):
        rows = np.atleast_2d(data[key]).astype(float)
        out[name] = np.array([np.fft.rfft((r - np.median(r[:G]))[G:G + F] / 8192)[use] / T[use] for r in rows])
    return 2 * np.pi * f[use] / FS, out


def P(w: np.ndarray, x: float) -> np.ndarray:
    n0, a = np.floor(x), x % 1
    return np.exp(-1j * w * n0) * ((1 - a) + a * np.exp(-1j * w))


def main(run: Path) -> int:
    w, H = responses(run)
    grid = np.linspace(0.5, 3.5, 1201)
    # 1. IN2 with a real gain
    fits, pure = [], []
    for h in H["IN2"]:
        best = min((np.linalg.norm(h - g * m) / np.linalg.norm(h), x, g)
                   for x in grid for m in [P(w, x)] for g in [float(np.real(np.vdot(m, h) / np.vdot(m, m)))])
        fits.append(best)
        pure.append(min(float(np.linalg.norm(h - float(np.real(np.vdot(m, h) / len(m))) * m) / np.linalg.norm(h))
                        for x in grid for m in [np.exp(-1j * w * x)]))
    g = np.array([b[2] for b in fits])
    # 2. per channel, unknown fixed C(w)
    offsets, resid = {}, {}
    for name, Hc in H.items():
        x = np.full(len(Hc), 2.0)
        C = np.ones_like(Hc[0])
        for _ in range(6):
            C = np.mean([h / P(w, xi) for h, xi in zip(Hc, x)], axis=0)
            x = np.array([grid[int(np.argmin([np.linalg.norm(h - C * P(w, gx)) for gx in grid]))] for h in Hc])
        offsets[name] = x
        resid[name] = float(np.mean([np.linalg.norm(h - C * P(w, xi)) / np.linalg.norm(h) for h, xi in zip(Hc, x)]))
    diff = offsets["IN1"] - offsets["IN2"]
    result = {
        "run": run.name, "kind": "computed from measured Board A records (model: theory)",
        "in2_interpolation_model": {
            "offset_samples": [b[1] for b in fits], "gain_v_per_setting_v": g.tolist(),
            "gain_mean": float(g.mean()), "gain_std": float(g.std()),
            "residual_mean": float(np.mean([b[0] for b in fits])), "residual_max": float(np.max([b[0] for b in fits])),
        },
        "in2_pure_delay_model": {"residual_mean": float(np.mean(pure)), "residual_max": float(np.max(pure))},
        "per_channel_offsets": {
            "IN2": offsets["IN2"].tolist(), "IN1": offsets["IN1"].tolist(),
            "residual_IN2": resid["IN2"], "residual_IN1": resid["IN1"],
            "difference_std_samples": float(np.std(diff)), "correlation": float(np.corrcoef(*offsets.values())[0, 1]),
        },
    }
    (run / "subsample_model_fit.json").write_text(json.dumps(result, indent=1))
    m, pm, pc = result["in2_interpolation_model"], result["in2_pure_delay_model"], result["per_channel_offsets"]
    print(f"IN2 interpolation model: gain {m['gain_mean']:.4f} ± {m['gain_std']:.4f}, residual {100 * m['residual_mean']:.2f}% "
          f"(max {100 * m['residual_max']:.2f}%); pure delay residual {100 * pm['residual_mean']:.2f}% (max {100 * pm['residual_max']:.2f}%)")
    print(f"offsets IN2 {min(pc['IN2']):.3f}-{max(pc['IN2']):.3f}, IN1 {min(pc['IN1']):.3f}-{max(pc['IN1']):.3f}; "
          f"IN1-IN2 std {pc['difference_std_samples']:.3f} samples, corr {pc['correlation']:.3f}; "
          f"residual IN2 {100 * pc['residual_IN2']:.1f}%, IN1 {100 * pc['residual_IN1']:.1f}%")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1])))
