"""Coherence-free per-frame metrics and the baseline tracker (synthetic records, no hardware)."""
import unittest

import numpy as np

from radar_phase2 import board_agent as ba
from radar_phase2.core import M, chirp
from tools import coil_metrics as cm

TEMPLATE = np.tile(chirp(0).real / 1.3, M)
N = ba.FRAME // M


def record(gain=0.5, post_rms=2.0, shape=None, seed=0):
    """IN1/IN2 codes laid out like a board frame: guard, one frame, then the TX-off post window."""
    rng = np.random.default_rng(seed)
    ref = np.zeros(ba.GUARD + 2 * ba.FRAME)
    rx = np.zeros_like(ref)
    body = TEMPLATE * 3000
    ref[ba.GUARD:ba.GUARD + ba.FRAME] = body
    response = body.reshape(M, N)
    if shape is not None:  # a frequency-dependent coupling, applied to every (periodic) chirp
        response = np.fft.irfft(np.fft.rfft(response, axis=1) * shape, n=N, axis=1)
    rx[ba.GUARD:ba.GUARD + ba.FRAME] = gain * response.reshape(-1)
    rx[ba.GUARD + ba.FRAME:] = rng.normal(0, post_rms, ba.FRAME)
    return rx, ref


class MeasureTests(unittest.TestCase):
    def test_low_band_reads_the_transfer_gain_and_the_tx_off_noise(self):
        m = cm.measure(*record(gain=0.5, post_rms=2.0), decimation=256, template=TEMPLATE, amplitude=0.025)
        self.assertEqual(m["key"], "19-40 kHz")
        self.assertAlmostEqual(m["ranges"]["19-40 kHz"], 0.5, places=3)
        self.assertAlmostEqual(m["value"], 0.5, places=3)
        self.assertIsNone(m["peak_hz"])
        self.assertAlmostEqual(m["txoff_rms"], 2.0, delta=0.1)

    def test_rf_peak_and_ranges_follow_the_resonance(self):
        f = np.fft.rfftfreq(N, 1 / 125e6)
        shape = 1 + 4 * np.exp(-((f - 23e6) / 1e6) ** 2)
        m = cm.measure(*record(gain=0.1, shape=shape), decimation=1, template=TEMPLATE, amplitude=0.025)
        self.assertEqual(m["key"], "22-25.5 MHz")
        self.assertLess(abs(m["peak_hz"] - 23e6), 0.5e6)
        self.assertGreater(m["ranges"]["22-25.5 MHz"], 2 * m["ranges"]["12.5-15 MHz"])

    def test_bad_geometry_is_refused(self):
        rx, ref = record()
        with self.assertRaises(ValueError):
            cm.measure(rx[:-1], ref[:-1], decimation=256, template=TEMPLATE, amplitude=0.025)
        with self.assertRaises(ValueError):
            cm.measure(rx, ref, decimation=8, template=TEMPLATE, amplitude=0.025)


class TrackerTests(unittest.TestCase):
    def steps(self, frames, **kw):
        tracker = cm.Tracker(**kw)
        return [tracker.step(cm.measure(*record(gain=g, post_rms=r, seed=k), decimation=256,
                                        template=TEMPLATE, amplitude=0.025))
                for k, (g, r) in enumerate(frames)]

    def test_hand_like_drop_moves_then_holds_then_returns(self):
        air = [(0.5, 2.0), (0.502, 2.0), (0.498, 2.0)]
        out = self.steps(air + [(0.2, 10.0)] * 3 + [(0.5, 2.0)] * 2, warmup=3)
        self.assertEqual([o["state"] for o in out],
                         ["AIR CAL"] * 3 + ["MOVING", "OFFSET", "OFFSET", "MOVING", "QUIET"])
        hand = out[4]
        self.assertAlmostEqual(hand["change"], -0.6, delta=0.01)
        self.assertAlmostEqual(hand["pickup"], 5.0, delta=0.5)
        self.assertAlmostEqual(hand["mag"], -0.3, delta=0.01)
        self.assertAlmostEqual(hand["phase"], 0.0, delta=0.5)
        self.assertAlmostEqual(hand["level"], 0.3, delta=0.01)
        self.assertGreaterEqual(hand["offset"], cm.LIMIT)

    def test_a_change_within_the_relative_floor_stays_quiet(self):
        out = self.steps([(0.5, 2.0)] * 3 + [(0.505, 2.0), (0.495, 2.0)], warmup=3)
        self.assertEqual([o["state"] for o in out[3:]], ["QUIET", "QUIET"])
        self.assertLess(max(o["offset"] for o in out[3:]), cm.LIMIT)

    def test_air_frames_report_no_scores(self):
        out = self.steps([(0.5, 2.0)] * 2, warmup=3)
        for o in out:
            self.assertEqual(o["state"], "AIR CAL")
            self.assertIsNone(o["level"])
            self.assertIsNone(o["pickup"])
            self.assertEqual((o["motion"], o["offset"]), (0.0, 0.0))

    def test_warmup_needs_at_least_two_frames(self):
        with self.assertRaises(ValueError):
            cm.Tracker(warmup=1)


if __name__ == "__main__":
    unittest.main()
