"""Per-frame PRISM coil metrics without the coherence mask, and a baseline tracker for slow frames.

The Phase 3A coherence mask (>= 0.7 in every frame) drops exactly the RF bins that respond to a
hand (bench 2026-12-19). These metrics use |H| over fixed frequency ranges instead:

- low band (decimation 256): median |H| over 19-40 kHz, the steadiest range in the control round;
- RF (decimation 1): median |H| over 22-25.5 MHz near the coil resonance, plus the peak in 15-30 MHz;
- both: RMS of IN1 in the TX-off post window (pickup by a body nearby, not coupling of our TX).

The tracker takes its baseline from the first frames and reports the Phase 3B states. At about one
frame per 5-7 s, MOVING means "changed since the previous frame", not motion within a frame.
Thresholds are experimental, set from the bench rounds of 2026-12-18/19, not validated separately.
"""
from __future__ import annotations

from typing import Any

import numpy as np

from tools import nems

RANGES = {
    256: (("19-40 kHz", 19e3, 40e3), ("40-80 kHz", 40e3, 80e3)),
    1: (("22-25.5 MHz", 22e6, 25.5e6), ("18-22 MHz", 18e6, 22e6), ("12.5-15 MHz", 12.5e6, 15e6)),
}
PEAK_HZ = (15e6, 30e6)
LIMIT = 5.0        # score at which a change counts, as in Phase 3A/3B
FLOOR = 0.02       # smallest relative scale: frame-to-frame spread of the steadiest ranges, ~2%


def measure(rx, ref, *, decimation: int, template, amplitude: float, high_level: bool = False) -> dict[str, Any]:
    """Metrics of one recorded frame (IN1 = rx, IN2 = ref, codes with guard and post window)."""
    if decimation not in RANGES:
        raise ValueError(f"decimation must be one of {tuple(RANGES)}")
    rx, ref = np.asarray(rx, dtype=float), np.asarray(ref, dtype=float)
    capture = nems.Capture(decimation, float(amplitude), np.asarray(template, dtype=float), rx[None], ref[None],
                           high_level=high_level)
    f, h, _ = nems.transfer(capture)
    h = h[0]
    ranges = {}
    for name, lo, hi in RANGES[decimation]:
        ranges[name] = float(np.median(abs(h[(f >= lo) & (f < hi)])))
    key, lo, hi = RANGES[decimation][0]
    peak = None
    if decimation == 1:
        band = (f >= PEAK_HZ[0]) & (f <= PEAK_HZ[1])
        peak = float(f[band][np.argmax(abs(h[band]))])
    post = rx[nems.GUARD + nems.FRAME + nems.GUARD:-1]  # the final sample is not always data
    return dict(decimation=decimation, key=key, value=ranges[key], ranges=ranges, peak_hz=peak,
                txoff_rms=float(np.std(post - post.mean())), h_key=h[(f >= lo) & (f < hi)])


class Tracker:
    """Baseline from the first ``warmup`` frames; then QUIET, MOVING (jump since last frame) or OFFSET."""

    def __init__(self, warmup: int = 3):
        if type(warmup) is not int or warmup < 2:
            raise ValueError("warmup needs at least two frames")
        self.warmup = warmup
        self.air: list[dict[str, Any]] = []
        self.previous: float | None = None

    def step(self, m: dict[str, Any]) -> dict[str, Any]:
        out = dict(state="AIR CAL", motion=0.0, offset=0.0, mag=0.0, phase=0.0, level=None,
                   change=None, pickup=None, value=m["value"], peak_hz=m["peak_hz"], txoff_rms=m["txoff_rms"])
        if len(self.air) < self.warmup:
            self.air.append(m)
            if len(self.air) == self.warmup:
                values = np.array([a["value"] for a in self.air])
                self.base = float(np.median(values))
                spread = 1.4826 * float(np.median(abs(values - self.base)))
                self.scale = self.base * max(spread / self.base, FLOOR)
                self.h0 = np.median(np.array([a["h_key"] for a in self.air]), axis=0)
                self.noise = float(np.median([a["txoff_rms"] for a in self.air]))
                self.previous = self.base
            return out
        value = m["value"]
        motion = abs(value - self.previous) / self.scale
        offset = abs(value - self.base) / self.scale
        mag = value - self.base
        phase = float(np.median(np.angle(m["h_key"] * self.h0.conj(), deg=True)))
        self.previous = value
        state = "MOVING" if motion >= LIMIT else ("OFFSET" if offset >= LIMIT else "QUIET")
        out.update(state=state, motion=float(motion), offset=float(offset), mag=float(mag), phase=phase,
                   level=float(np.hypot(mag, self.base * np.radians(phase))),
                   change=float(value / self.base - 1), pickup=float(m["txoff_rms"] / max(self.noise, 1e-9)))
        return out
