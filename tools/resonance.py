"""Phase 3D. Causal RF resonance tracking for PRISM, with no board dependencies."""
from collections import deque

import numpy as np
from scipy.ndimage import median_filter

from radar_phase2 import dma_stream as dma
from tools import nems

FS = 125e6
WARMUP = 12
PERIOD = dma.ba.RF_PERIOD
N = nems.N
BINS = np.fft.rfftfreq(N, 1 / FS) / 1e6
F = BINS[(BINS >= 15) & (BINS <= 30)]
BAND = (F >= 22) & (F <= 25.5)


def demo(count, *, hand=True, noise=4., drift=.25, coupling=None):
    """Synthetic resonator with independent RX noise. No measured traces."""
    rng = np.random.default_rng(31415)
    drive = np.fft.rfft(dma.TEMPLATE[:N])
    for i, u in enumerate(np.linspace(0, 1, count)):
        near = np.interp(u, [0, .40, .48, .70, .78, 1], [0, 0, 1, 1, 0, 0]) if hand else 0.
        if coupling is not None:
            near = coupling[i]
        peak = 24.5 - 2.8*near + drift*u
        h = .35*(1 - .52*near)*(1 - (.12 if coupling is None else .015)*u) / (1 + 1j*(BINS - peak)/1.3)
        x = drive * rng.uniform(250, 320) * np.exp(-2j*np.pi*BINS*rng.integers(20, 45)/125)
        data = np.tile(np.fft.irfft(np.stack((x*h, x))), (1, nems.M))
        data[0] += rng.normal(0, noise + 10*near, nems.FRAME)
        data[1] += rng.normal(0, 2, nems.FRAME)
        yield np.rint(data).astype(np.int16)


def observe(pair):
    if pair.shape != (2, nems.FRAME):
        raise ValueError("Expected IN1, IN2 RF frame")
    raw = np.pad(pair, ((0, 0), (nems.GUARD, nems.FRAME)))
    cap = nems.Capture(1, .025, dma.TEMPLATE, raw[:1], raw[1:])
    hz, h, valid, coh, se = nems.transfer(cap, details=True)
    use = (hz >= 15e6) & (hz <= 30e6)
    if not np.allclose(hz[use]/1e6, F):
        raise ValueError("Unexpected RF grid")
    return abs(h[0, use]), valid[0, use], coh[0, use], se[0, use]


def smooth(y, valid, coh):
    # Isolated spikes cannot select the peak. Coherence is a weight, not
    # a veto on attenuation. Never fill gaps in the displayed response.
    y = np.interp(F, F[valid], y[valid])
    weights = valid * (.15 + .85*np.clip(coh, 0, 1))
    taps = np.array([1., 2., 3., 2., 1.])
    return np.convolve(median_filter(y, 3)*weights, taps, "same") / np.maximum(
        np.convolve(weights, taps, "same"), 1e-12)


def peak(curve):
    k = int(np.argmax(curve))
    if k < 2 or k >= len(F)-2 or curve[k] < 1.35*np.median(curve):
        return None
    a, b, c = curve[k-1:k+2]
    shift = np.clip(.5*(a-c)/min(a-2*b+c, -1e-12), -.5, .5)
    return float(F[k] + shift*(F[1]-F[0]))


class Tracker:
    """Freeze the air model before deciding whether a change is persistent."""
    def __init__(self, warmup=WARMUP):
        self.warmup = warmup
        self.air = deque(maxlen=warmup)
        self.base = None
        self.air_reference = None
        self.locked = False
        self.active = False
        self.enter = self.leave = self.misses = 0
        self.returning = False

    def step(self, pair, i, t):
        y, ref, coh, se = observe(pair)
        baseline = self.base
        row = dict(i=i, t=t, read=t, state="LOW QUALITY", peak=None, base_peak=None,
                   shift=None, drop=None, coherence=float(np.median(coh[BAND])),
                   curve=None, baseline=None if baseline is None else baseline.tolist(),
                   rx=pair[0, 16*N:17*N].tolist(), ref=pair[1, 16*N:17*N].tolist())

        def reject():
            self.enter = self.leave = self.misses = 0
            self.active = False
            self.air.clear()
            return row

        # Evaluate uncertainty relative to air, not to a target-suppressed bin.
        scale = y if baseline is None else baseline
        ok = ref & (se <= .25*scale)
        if (self.locked or np.std(pair[1]) < 3 or ok.mean() < .5 or ok[BAND].mean() < .7
                or np.count_nonzero(ok & (coh >= .35)) < 5):
            return reject()
        curve = smooth(y, ok, coh)
        freq = peak(curve)
        k = int(np.argmax(curve))
        if (freq is None or ok[k-2:k+3].sum() < 4
                or np.median(coh[k-2:k+3]) < .35):
            return reject()
        row.update(curve=[float(v) if good else None for v, good in zip(curve, ok)], peak=freq)
        if baseline is None:
            if np.median(coh[k-2:k+3]) < .7:
                row.update(curve=None, peak=None)
                return reject()
            self.air.append((freq, curve))
            row.update(state="AIR CAL", air_count=len(self.air))
            if len(self.air) == self.warmup:
                peaks, curves = zip(*self.air)
                base = np.median(curves, axis=0)
                # Require positive support for the fixed air reference. Avoid
                # treating zero-filled gaps in smoothed spectra as real bins.
                usable = BAND & (base > 0)
                if usable.sum() < .7*BAND.sum():
                    return reject()
                levels = np.median(np.array(curves)[:, usable]/base[usable], axis=1)
                if (peak(base) is None or np.ptp(peaks) > .8 or np.ptp(levels) > .25):
                    row["state"] = "DRIFT"
                    return reject()
                self.base = base
                # Preserve each run's original air reference. The adaptive
                # detector can otherwise learn away a weak, stationary hand.
                self.air_reference = base.copy()
                self.air_peak = peak(base)
                self.air_band = float(np.median(base[usable]))
                # Approx. three robust standard deviations, in MHz and
                # percentage points, with floors for quiet or quantised data.
                self.floor_mhz = max(.05, 4.45*float(np.median(abs(peaks - np.median(peaks)))))
                self.floor_pct = max(2., 4.45*100*float(np.median(abs(levels - np.median(levels)))))
            return row

        f0 = peak(baseline)
        shift = freq - f0
        band = BAND & ok & (baseline > 0)
        if band.sum() < .7*BAND.sum():
            return reject()
        drop = 100*(1 - np.median(curve[band]/baseline[band]))
        row.update(shift=shift, drop=float(drop), base_peak=f0)
        # Reference the same subset of reliable bins in numerator and denominator.
        fixed = BAND & ok & (self.air_reference > 0)
        if fixed.sum() >= .7*BAND.sum():
            row["gap_features"] = dict(
                shift=freq - self.air_peak,
                drop=float(100*(1 - np.median(curve[fixed]/self.air_reference[fixed]))),
                air=self.air_peak, band=self.air_band,
                floorMHz=self.floor_mhz, floorPct=self.floor_pct)
        candidate = shift <= -1.0 and drop >= 35
        # Allow modest residual detuning after withdrawal only once a
        # candidate was confirmed. A large one-axis change is ambiguous.
        recovered = abs(shift) <= .45 and abs(drop) <= 15
        if self.returning and abs(shift) < .55 and abs(drop) < 25:
            recovered = True
        self.enter = self.enter + 1 if candidate else 0
        self.leave = self.leave + 1 if recovered else 0
        self.misses = 0 if candidate else self.misses + 1
        if self.enter >= 2:
            self.active = self.returning = True
        elif self.misses >= 3:
            self.active = False
        if self.active:
            row["state"] = "HAND LIKELY" if candidate else "HOLD"
        elif candidate:
            row["state"] = "CHECKING"
        elif recovered:
            row["state"] = "QUIET"
            # Capped per-frame update, never adapt through a candidate or a hold.
            if self.leave >= 3:
                if abs(shift) <= .45 and abs(drop) <= 15:
                    self.returning = False
                update = baseline + .12*np.clip(curve-baseline, -.12*baseline, .12*baseline)*ok
                if peak(update) is not None:
                    self.base = update
        else:
            row["state"] = "DRIFT"
        return row
