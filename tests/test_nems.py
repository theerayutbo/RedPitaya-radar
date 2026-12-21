import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from radar_phase2.__main__ import save_coil_frames
from tools import nems


def save_capture(folder, capture):
    folder.mkdir()
    status = {"status": "COMPLETE", "decimation": capture.decimation, "outputs_off_confirmed": True}
    records = [
        dict(amplitude_v=capture.amplitude, decimation=capture.decimation, reference="IN2",
             clipped=False, finite_burst_complete=True, reference_volts_per_setting_volt=1.,
             records=dict(in1_codes=rx, in2_codes=ref),
             evidence=dict(ch1=dict(origin_lag=2), ch2=dict(origin_lag=2), same_trigger=True,
                           trigger_pointer=[1, 1], written_after_trigger=[32768, 32768]))
        for rx, ref in zip(capture.rx, capture.ref)
    ]
    save_coil_frames(folder, capture.template, records, status)
    (folder / "status.json").write_text(json.dumps(status))


class NearFieldTests(unittest.TestCase):
    def test_change_in_both_bands_and_channel_direction(self):
        for dec in (1, 256):
            result, data = nems.analyse(*nems.demo(dec))
            self.assertEqual(result["verdict"], "SUSTAINED_CHANGE")
            self.assertEqual(result["frames_above"], {"air before": 0, "test": 12, "air after": 0})
            self.assertAlmostEqual(np.median(abs(data["h0"])), 0.55, places=2)
            self.assertAlmostEqual(np.median(data["relative_phase_deg"][16:28]), np.degrees(.045), delta=.2)
            self.assertTrue(np.all(data["frequency_hz"] * dec <= 45e6))

    def test_shared_gain_and_delay_changes(self):
        before, test, after = nems.demo(change=0)
        test.rx *= 1.4
        test.ref *= 1.4
        result, _ = nems.analyse(before, test, after)
        self.assertEqual(result["verdict"], "NO_SUSTAINED_CHANGE")

    def test_drift_without_recovery(self):
        before, test, after = nems.demo()
        after.rx *= 1.2
        self.assertEqual(nems.analyse(before, test, after)[0]["verdict"], "UNSTABLE_AIR")

    def test_incompatible_sweeps(self):
        before, test, after = nems.demo()
        test.decimation = 1
        with self.assertRaisesRegex(ValueError, "Mismatched"):
            nems.analyse(before, test, after)

    def test_missing_reference(self):
        runs = nems.demo()
        runs[1].ref[0] = 0
        with self.assertRaisesRegex(ValueError, "reliable"):
            nems.analyse(*runs)

    def test_invalid_input(self):
        before, test, after = nems.demo()
        for bad in [8110, np.nan, -8192]:
            test.rx[1, 450] = bad
            with self.assertRaisesRegex(ValueError, "clipped"):
                nems.analyse(before, test, after)
        before.rx = before.rx[:4]
        with self.assertRaisesRegex(ValueError, "baseline"):
            nems.analyse(before, test, after)

    def test_phase2_writer_and_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = [Path(tmp) / i for i in ("a", "b", "c")]
            for path, run in zip(paths, nems.demo()):
                save_capture(path, run)
            nems.main(["--runs", *map(str, paths), "--out", tmp])
            report = next(Path(tmp).glob("nems-*"))
            info = json.loads((report / "summary.json").read_text())
            self.assertEqual(info["source"], "COIL REPLAY")
            self.assertEqual(info["verdict"], "SUSTAINED_CHANGE")
            self.assertEqual(len((report / "frames.csv").read_text().splitlines()), 39)
            self.assertTrue((report / "near-field.png").is_file())
            with np.load(report / "response.npz", allow_pickle=False) as data:
                self.assertEqual(data["h"].shape, (38, info["retained_bins"]))

    def test_reject_partial_or_wrong_channel(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "run"
            save_capture(folder, nems.demo()[0])
            path = folder / "status.json"
            original = path.read_text()
            for key, value in [("status", "BLOCKED"), ("reference", "IN1"), ("clipped", True)]:
                status = json.loads(original)
                (status if key == "status" else status["coil_frames"][0])[key] = value
                path.write_text(json.dumps(status))
                with self.assertRaises(ValueError):
                    nems.load_run(folder)


class MiddleBandNemsTests(unittest.TestCase):
    def test_middle_band_decimations_are_analysed(self):
        for decimation in (32, 8):
            with self.subTest(decimation=decimation):
                before, test, after = nems.demo(decimation)
                f, h, _ = nems.transfer(before)
                self.assertGreater(f.min(), 5e6 / decimation - 1)
                self.assertLess(f.max(), 45e6 / decimation + 1)
                summary, _ = nems.analyse(before, test, after)
                self.assertEqual(summary["decimation"], decimation)

    def test_other_decimations_are_refused(self):
        before, _, _ = nems.demo(256)
        for decimation in (2, 16, 64):
            with self.subTest(decimation=decimation), self.assertRaises(ValueError):
                nems.transfer(nems.Capture(decimation, before.amplitude, before.template, before.rx, before.ref))


class HighLevelNemsTests(unittest.TestCase):
    """Runs recorded with the owner's 0.30 V high-level exception (track mode, status high_level: true)."""

    def scaled(self, capture, amplitude, high_level):
        k = amplitude / capture.amplitude
        return nems.Capture(capture.decimation, amplitude, capture.template, capture.rx * k, capture.ref * k,
                            high_level=high_level)

    def save(self, root, name, capture, high_level):
        folder = root / name
        save_capture(folder, capture)
        status = json.loads((folder / "status.json").read_text())
        status["high_level"] = high_level
        (folder / "status.json").write_text(json.dumps(status))
        return folder

    def test_a_high_level_run_loads_and_gives_the_same_ratio(self):
        before, _, _ = nems.demo(256)
        high = self.scaled(before, 0.30, True)
        with tempfile.TemporaryDirectory() as tmp:
            loaded = nems.load_run(self.save(Path(tmp), "high", high, True))
        self.assertTrue(loaded.high_level)
        self.assertAlmostEqual(loaded.amplitude, 0.30)
        f0, h0, _ = nems.transfer(before)
        f1, h1, _ = nems.transfer(loaded)
        np.testing.assert_allclose(f1, f0)
        np.testing.assert_allclose(h1, h0, rtol=1e-3, atol=1e-6)  # H is IN1/IN2: the level cancels

    def test_the_high_level_limit_needs_the_recorded_flag(self):
        before, _, _ = nems.demo(256)
        with tempfile.TemporaryDirectory() as tmp:
            loaded = nems.load_run(self.save(Path(tmp), "unflagged", self.scaled(before, 0.30, False), False))
        self.assertFalse(loaded.high_level)
        with self.assertRaisesRegex(ValueError, "settings"):
            nems.transfer(loaded)

    def test_levels_above_the_high_limit_are_refused(self):
        before, _, _ = nems.demo(256)
        with self.assertRaisesRegex(ValueError, "settings"):
            nems.transfer(self.scaled(before, 0.31, True))
        nems.transfer(self.scaled(before, 0.30, True))

    def test_runs_at_different_levels_are_not_compared(self):
        before, test, after = nems.demo(256)
        with self.assertRaisesRegex(ValueError, "Mismatched"):
            nems.analyse(before, self.scaled(test, 0.30, True), self.scaled(after, 0.30, True))
        summary, _ = nems.analyse(*(self.scaled(c, 0.30, True) for c in (before, test, after)))
        self.assertEqual(summary["verdict"], "SUSTAINED_CHANGE")

    def test_frame_metrics_and_replay_take_high_level_runs(self):
        from tools import coil_metrics
        from tools import prism_scope as scope
        before, _, _ = nems.demo(256)
        high = self.scaled(before, 0.30, True)
        m = coil_metrics.measure(high.rx[0], high.ref[0], decimation=256, template=high.template,
                                 amplitude=0.30, high_level=True)
        low = coil_metrics.measure(before.rx[0], before.ref[0], decimation=256, template=before.template,
                                   amplitude=before.amplitude)
        self.assertAlmostEqual(m["value"], low["value"], places=4)
        with self.assertRaises(ValueError):
            coil_metrics.measure(high.rx[0], high.ref[0], decimation=256, template=high.template, amplitude=0.30)
        with tempfile.TemporaryDirectory() as tmp:
            model = scope.frames_offline([self.save(Path(tmp), "high", high, True)], air_frames=3)
        self.assertEqual(len(model["frames"]), len(high.rx))
