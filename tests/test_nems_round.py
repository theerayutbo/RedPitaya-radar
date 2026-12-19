import json
import tempfile
import unittest
from pathlib import Path

from tests import test_nems as tn
from tools import nems
from tools import nems_round as nr

FRAMES = (8, 6, 6)


class Bench:
    """Records every board call; frame runs return folders prepared from demo data."""

    def __init__(self, tmp, change=0.0, fail_at=None):
        self.tmp, self.calls, self.fail_at = Path(tmp), [], fail_at
        self.waits, self.sleeps = [], []
        self.answer = ""
        self.folders = {}
        for band, dec in (("low", 256), ("rf", 1)):
            for stage, run in zip(nems.LABELS, nems.demo(dec, change)):
                path = self.tmp / f"{band}-{stage.replace(' ', '-')}"
                tn.save_capture(path, run)
                self.folders[stage, band] = path

    def run_step(self, step):
        self.calls.append(step)
        if len(self.calls) == self.fail_at:
            return 2, None
        return 0, self.folders.get((step.stage, step.band), self.tmp)

    def wait(self, prompt):
        self.waits.append(prompt)
        return self.answer

    def go(self, hand=False, bands=("low", "rf"), lock=None, busy=False):
        options = nr.Options(vmax=0.05, bands=bands, frames=FRAMES, hand=hand, gap=20.0, note="")
        return nr.run_round(options, run_step=self.run_step, wait=self.wait,
                            sleep=self.sleeps.append, lock=lock or self.tmp / "no-lock",
                            busy=lambda: busy, out=self.tmp / "out")


def manifest(bench):
    return json.loads(next((bench.tmp / "out").glob("nems-round-*.json")).read_text())


class PlanTests(unittest.TestCase):
    def test_stages_outer_bands_inner(self):
        steps = nr.plan(0.05, ("low", "rf"), FRAMES)
        self.assertEqual([(s.stage, s.band) for s in steps], [
            ("check", None), ("dry", None),
            ("air before", "low"), ("air before", "rf"),
            ("test", "low"), ("test", "rf"),
            ("air after", "low"), ("air after", "rf")])
        self.assertEqual(steps[0].argv, ("board", "check", "--allow-board-code"))
        for step in steps[2:]:
            argv = list(step.argv)
            self.assertEqual(argv[:4], ["board", "frame", "--allow-board-code", "--coil-wiring"])
            self.assertEqual(argv[argv.index("--vmax") + 1], "0.05")
            self.assertEqual(argv[argv.index("--repeat") + 1], str(FRAMES[nems.LABELS.index(step.stage)]))
            self.assertEqual("--rf" in argv, step.band == "rf")

    def test_low_band_only_never_radiates(self):
        steps = nr.plan(0.05, ("low",), FRAMES)
        self.assertEqual(len(steps), 5)
        self.assertFalse(any("--rf" in s.argv for s in steps))

    def test_rejects_unsafe_or_short(self):
        for vmax, bands, frames in [(0.06, ("low",), FRAMES), (0, ("low",), FRAMES),
                                    (None, ("low",), FRAMES), (0.05, ("hf",), FRAMES),
                                    (0.05, (), FRAMES), (0.05, ("low", "low"), FRAMES),
                                    (0.05, ("low",), (7, 3, 3)), (0.05, ("low",), (8, 2, 3)),
                                    (0.05, ("low",), (8, 3, 2)), (0.05, ("low",), (51, 3, 3)),
                                    (0.05, ("low",), (8, 3))]:
            with self.subTest(vmax=vmax, bands=bands, frames=frames), self.assertRaises(ValueError):
                nr.plan(vmax, bands, frames)


class RoundTests(unittest.TestCase):
    def test_held_lock_stops_before_board_contact(self):
        with tempfile.TemporaryDirectory() as tmp:
            bench = Bench(tmp)
            lock = Path(tmp) / "lock"
            lock.mkdir()
            with self.assertRaisesRegex(nr.RoundStop, "lock"):
                bench.go(lock=lock)
            self.assertEqual(bench.calls, [])

    def test_open_board_connection_stops_before_board_contact(self):
        with tempfile.TemporaryDirectory() as tmp:
            bench = Bench(tmp)
            with self.assertRaisesRegex(nr.RoundStop, "connection"):
                bench.go(busy=True)
            self.assertEqual(bench.calls, [])

    def test_failed_step_stops_without_analysis(self):
        with tempfile.TemporaryDirectory() as tmp:
            bench = Bench(tmp, fail_at=3)
            self.assertNotEqual(bench.go(), 0)
            self.assertEqual(len(bench.calls), 3)
            info = manifest(bench)
            self.assertEqual(info["status"], "STOPPED")
            self.assertEqual(info["results"], {})
            self.assertEqual(list((bench.tmp / "out").glob("nems-*/")), [])

    def test_control_round_reports_each_band(self):
        with tempfile.TemporaryDirectory() as tmp:
            bench = Bench(tmp)
            self.assertEqual(bench.go(), 0)
            self.assertEqual(bench.waits, [])
            self.assertEqual(bench.sleeps, [20.0, 20.0])
            info = manifest(bench)
            self.assertEqual((info["status"], info["mode"]), ("COMPLETE", "control"))
            for band, dec in (("low", 256), ("rf", 1)):
                result = info["results"][band]
                self.assertEqual(result["decimation"], dec)
                self.assertEqual(result["verdict"], "NO_SUSTAINED_CHANGE")
                self.assertFalse(result["control_false_alarm"])
                self.assertGreater(result["air_relative_spread"], 0)
                self.assertTrue((Path(result["report"]) / "near-field.png").is_file())
                self.assertEqual(result["runs"], [str(bench.folders[s, band]) for s in nems.LABELS])

    def test_hand_round_waits_for_operator_before_each_stage(self):
        with tempfile.TemporaryDirectory() as tmp:
            bench = Bench(tmp, change=0.045)
            self.assertEqual(bench.go(hand=True), 0)
            self.assertEqual(bench.sleeps, [])
            self.assertEqual(len(bench.waits), 3)
            for prompt, stage in zip(bench.waits, ("1/3", "2/3", "3/3")):
                self.assertIn(stage, prompt)
            info = manifest(bench)
            self.assertEqual(info["mode"], "hand")
            for band in ("low", "rf"):
                self.assertEqual(info["results"][band]["verdict"], "SUSTAINED_CHANGE")
                self.assertNotIn("control_false_alarm", info["results"][band])

    def test_operator_can_abort_between_stages(self):
        with tempfile.TemporaryDirectory() as tmp:
            bench = Bench(tmp)
            bench.answer = "q"
            self.assertNotEqual(bench.go(hand=True), 0)
            self.assertEqual([s.stage for s in bench.calls], ["check", "dry"])
            self.assertEqual(manifest(bench)["status"], "ABORTED")

    def test_control_false_alarm_is_flagged(self):
        with tempfile.TemporaryDirectory() as tmp:
            bench = Bench(tmp, change=0.045)
            self.assertEqual(bench.go(bands=("low",)), 0)
            result = manifest(bench)["results"]["low"]
            self.assertEqual(result["verdict"], "SUSTAINED_CHANGE")
            self.assertTrue(result["control_false_alarm"])


if __name__ == "__main__":
    unittest.main()
