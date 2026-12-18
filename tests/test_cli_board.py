import json
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest import mock

import numpy as np

from radar_phase2 import __main__ as cli
from radar_phase2 import board_agent as ba
from radar_phase2 import board_transport as bt
from tests.fake_rp import FakeBoard
from tests.test_board_agent import TEST_BOARD, Board

CONFIG = {"BOARD_A_IP": "192.0.2.10", "BOARD_A_HOSTNAME": TEST_BOARD["host"],
          "BOARD_A_MAC": TEST_BOARD["mac"], "BOARD_A_KNOWN_HOSTS": "/kh"}

GATES = ["--enable-hil", "--confirm-wiring", "--allow-board-code"]


class InProcessRunner:
    agent_sha256 = "in-process-test"

    def __init__(self, env):
        self.env = env

    def __call__(self, payload):
        return ba.execute(payload, self.env)


class BoardCliTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)
        patcher = mock.patch.object(bt, "load_board", return_value=dict(CONFIG))
        self.load_board = patcher.start()
        self.addCleanup(patcher.stop)

    def status(self):
        latest = max(self.out.iterdir(), key=lambda p: p.stat().st_mtime)
        return latest, json.loads((latest / "status.json").read_text())

    def run_without_board(self, *argv):
        never = AssertionError("the board must not be contacted")
        with mock.patch.object(bt, "SshRunner", side_effect=never), \
                mock.patch.object(bt, "board_session", side_effect=never):
            return cli.main([*argv, "--out", str(self.out)])

    def run_with_fake_board(self, fake, *argv):
        board = Board(fake)
        self.addCleanup(board.tmp.cleanup)
        sessions = []

        @contextmanager
        def session(check_cmd, lock, owner, **kw):
            sessions.append(owner)
            yield

        with mock.patch.object(bt, "SshRunner", return_value=InProcessRunner(board.env())), \
                mock.patch.object(bt, "board_session", session):
            code = cli.main([*argv, "--out", str(self.out)])
        return code, sessions

    def test_real_hil_needs_every_gate_before_any_contact(self):
        for argv in (["hil", "--board"], ["hil", "--board", "--enable-hil", "--confirm-wiring"],
                     ["hil", "--board", *GATES], ["hil", "--board", *GATES, "--vmax", "0.06"],
                     ["hil", "--board", *GATES, "--vmax", "0"], ["hil", "--mock", "--board"],
                     ["hil", "--enable-hil", "--confirm-wiring"]):
            with self.subTest(argv):
                self.assertEqual(self.run_without_board(*argv), 2)
                _, status = self.status()
                self.assertEqual(status["status"], "BLOCKED")
                self.assertFalse(status["device_access_attempted"])

    def test_board_step_needs_permission_to_run_code_on_the_board(self):
        for step in ("check", "dry"):
            with self.subTest(step):
                self.assertEqual(self.run_without_board("board", step), 2)
                _, status = self.status()
                self.assertEqual(status["status"], "BLOCKED")
                self.assertFalse(status["device_access_attempted"])

    def test_missing_board_config_blocks_before_any_contact(self):
        self.load_board.side_effect = RuntimeError("Board A is not configured: set BOARD_A_IP")
        for argv in (["board", "check", "--allow-board-code"],
                     ["board", "frame", "--allow-board-code", "--coil-wiring", "--vmax", "0.05"],
                     ["hil", "--board", *GATES, "--vmax", "0.05"]):
            with self.subTest(argv):
                self.assertEqual(self.run_without_board(*argv), 2)
                _, status = self.status()
                self.assertEqual(status["status"], "BLOCKED")
                self.assertIn("not configured", status["error"])
                self.assertFalse(status["device_access_attempted"])

    def test_board_check_reports_the_agent_result(self):
        code, sessions = self.run_with_fake_board(FakeBoard(), "board", "check", "--allow-board-code")
        self.assertEqual(code, 0)
        folder, status = self.status()
        self.assertIn("board-check", folder.name)
        self.assertEqual(len(sessions), 1)
        self.assertTrue(status["device_access_attempted"])
        self.assertEqual(status["board"]["status"], "OK")
        self.assertEqual(status["board"]["capabilities"]["missing"], [])

    def test_board_check_with_missing_api_is_blocked(self):
        fake = FakeBoard(missing=("rp_GenTriggerOnlyBoth",))
        code, _ = self.run_with_fake_board(fake, "board", "check", "--allow-board-code")
        self.assertEqual(code, 2)
        _, status = self.status()
        self.assertEqual(status["status"], "BLOCKED")
        self.assertIn("rp_GenTriggerOnlyBoth|rp_GenSynchronise", status["board"]["capabilities"]["missing"])

    def test_board_dry_run_never_enables_outputs(self):
        fake = FakeBoard()
        code, _ = self.run_with_fake_board(fake, "board", "dry", "--allow-board-code")
        self.assertEqual(code, 0)
        _, status = self.status()
        self.assertEqual(status["board"]["status"], "OK")
        self.assertEqual(fake.ever_enabled, [False, False])
        self.assertFalse(fake.triggered)

    def test_board_frame_needs_coil_wiring_and_vmax_before_any_contact(self):
        base = ["board", "frame", "--allow-board-code"]
        for extra in ([], ["--vmax", "0.05"], ["--coil-wiring"], ["--coil-wiring", "--vmax", "0.06"],
                      ["--coil-wiring", "--vmax", "0"], ["--coil-wiring", "--vmax", "-0.01"]):
            with self.subTest(extra):
                self.assertEqual(self.run_without_board(*base, *extra), 2)
                _, status = self.status()
                self.assertEqual(status["status"], "BLOCKED")
                self.assertFalse(status["device_access_attempted"])
        self.assertEqual(self.run_without_board("board", "frame", "--coil-wiring", "--vmax", "0.05"), 2)

    def test_board_frame_sends_one_out1_frame_and_saves_the_records(self):
        fake = FakeBoard(source=(0, 0), gain=(0.75, 0.88),
                         status={"rp_GenSetLoadMode": 24, "rp_GenGetLoadMode": 24})
        code, sessions = self.run_with_fake_board(fake, "board", "frame", "--allow-board-code",
                                                  "--coil-wiring", "--vmax", "0.05")
        self.assertEqual(code, 0)
        folder, status = self.status()
        self.assertIn("board-frame", folder.name)
        self.assertEqual(status["status"], "COMPLETE")
        self.assertEqual(len(sessions), 1)
        self.assertEqual([e["mode"] for e in status["board_log"]], ["check", "frame", "off"])
        self.assertTrue(status["outputs_off_confirmed"])
        self.assertEqual(status["approved_vmax"], 0.05)
        frame = status["coil_frame"]
        self.assertAlmostEqual(frame["amplitude_v"], 0.025)
        self.assertIn("PRISM COIL", frame["label"])
        self.assertTrue(frame["frame_origin_verified"])
        self.assertEqual(fake.ever_enabled, [True, False])
        self.assertEqual(fake.enabled, [False, False])
        saved = np.load(folder / "coil_frame.npz")
        self.assertEqual(saved["in1_codes"].shape, (1, ba.GUARD + 2 * ba.FRAME))
        self.assertEqual(saved["in2_codes"].shape, (1, ba.GUARD + 2 * ba.FRAME))
        self.assertEqual(saved["template"].shape, (ba.FRAME,))

    def test_board_frame_repeat_sends_n_frames_in_one_session_and_stacks_records(self):
        fake = FakeBoard(source=(0, 0), gain=(0.75, 0.88),
                         status={"rp_GenSetLoadMode": 24, "rp_GenGetLoadMode": 24})
        code, sessions = self.run_with_fake_board(fake, "board", "frame", "--allow-board-code",
                                                  "--coil-wiring", "--vmax", "0.05", "--repeat", "3")
        self.assertEqual(code, 0)
        folder, status = self.status()
        self.assertEqual(len(sessions), 1)
        self.assertEqual([e["mode"] for e in status["board_log"]], ["check", "frame", "frame", "frame", "off"])
        self.assertEqual(len(status["coil_frames"]), 3)
        rep = status["repeatability"]
        self.assertEqual(rep["frames"], 3)
        self.assertEqual(rep["ch2_origin_lags"], [0, 0, 0])
        self.assertEqual(rep["written_after_trigger"], [[2 * ba.FRAME] * 2] * 3)
        self.assertTrue(rep["same_trigger_all"])
        self.assertTrue(rep["finite_burst_all"])
        saved = np.load(folder / "coil_frame.npz")
        self.assertEqual(saved["in2_codes"].shape, (3, ba.GUARD + 2 * ba.FRAME))
        self.assertEqual(fake.ever_enabled, [True, False])
        self.assertEqual(fake.enabled, [False, False])

    def test_board_frame_repeat_is_bounded_before_any_contact(self):
        for n in ("0", "-1", "51"):
            with self.subTest(n):
                self.assertEqual(self.run_without_board("board", "frame", "--allow-board-code", "--coil-wiring",
                                                        "--vmax", "0.05", "--repeat", n), 2)
                _, status = self.status()
                self.assertEqual(status["status"], "BLOCKED")
                self.assertFalse(status["device_access_attempted"])

    def test_board_frame_repeat_stops_at_the_first_failure_and_keeps_earlier_frames(self):
        fake = FakeBoard(source=(0, 0), status={"rp_GenSetLoadMode": 24, "rp_GenGetLoadMode": 24})
        fake.trigger_hook = lambda: fake.status.update({"rp_GenSetLoadMode": 6})  # the 2nd setup fails
        code, _ = self.run_with_fake_board(fake, "board", "frame", "--allow-board-code", "--coil-wiring",
                                           "--vmax", "0.05", "--repeat", "5")
        self.assertEqual(code, 2)
        folder, status = self.status()
        self.assertEqual(status["status"], "BLOCKED")
        self.assertIn("status 6", status["error"])
        self.assertEqual([e["mode"] for e in status["board_log"]], ["check", "frame", "frame", "off"])
        self.assertTrue(status["outputs_off_confirmed"])
        self.assertEqual(status["repeatability"]["frames"], 1)
        self.assertEqual(np.load(folder / "coil_frame.npz")["in2_codes"].shape[0], 1)
        self.assertEqual(fake.enabled, [False, False])

    def test_board_frame_rf_plays_the_real_band_at_decimation_1(self):
        fake = FakeBoard(source=(0, 0), gain=(0.75, 0.88),
                         status={"rp_GenSetLoadMode": 24, "rp_GenGetLoadMode": 24})
        code, _ = self.run_with_fake_board(fake, "board", "frame", "--allow-board-code", "--coil-wiring",
                                           "--vmax", "0.05", "--rf", "--repeat", "2")
        self.assertEqual(code, 0)
        folder, status = self.status()
        self.assertEqual(status["decimation"], 1)
        self.assertEqual(status["band_hz"], [5e6, 45e6])
        self.assertTrue(status["radiates"])
        self.assertEqual([f["decimation"] for f in status["coil_frames"]], [1, 1])
        self.assertEqual(fake.acq["dec"], 1)
        self.assertEqual(fake.enabled, [False, False])

    def test_board_frame_without_rf_keeps_the_slowed_band(self):
        fake = FakeBoard(source=(0, 0), status={"rp_GenSetLoadMode": 24, "rp_GenGetLoadMode": 24})
        code, _ = self.run_with_fake_board(fake, "board", "frame", "--allow-board-code", "--coil-wiring",
                                           "--vmax", "0.05")
        self.assertEqual(code, 0)
        _, status = self.status()
        self.assertEqual(status["decimation"], 256)
        self.assertFalse(status["radiates"])
        self.assertEqual(status["band_hz"], [19531.25, 175781.25])

    def test_board_frame_failure_still_turns_outputs_off(self):
        fake = FakeBoard(source=(0, 0), status={"rp_GenSetLoadMode": 6})
        code, _ = self.run_with_fake_board(fake, "board", "frame", "--allow-board-code",
                                           "--coil-wiring", "--vmax", "0.05")
        self.assertEqual(code, 2)
        _, status = self.status()
        self.assertEqual(status["status"], "BLOCKED")
        self.assertIn("status 6", status["error"])
        self.assertEqual([e["mode"] for e in status["board_log"]], ["check", "frame", "off"])
        self.assertTrue(status["outputs_off_confirmed"])
        self.assertEqual(fake.enabled, [False, False])

    def test_board_hil_saves_measured_records_with_the_wired_label(self):
        fake = FakeBoard()
        code, sessions = self.run_with_fake_board(fake, "hil", "--board", *GATES, "--vmax", "0.05")
        self.assertEqual(code, 0)
        folder, status = self.status()
        self.assertEqual(status["status"], "COMPLETE")
        self.assertTrue(status["device_access_attempted"])
        self.assertEqual(len(sessions), 1)
        self.assertEqual([e["mode"] for e in status["board_log"]], ["check", "frame", "frame", "frame", "off"])
        frame = np.load(folder / "frame.npz")
        meta = json.loads(frame["metadata"].item())
        self.assertEqual(meta["source"], "WIRED LOOPBACK WITH SYNTHETIC ECHO")
        self.assertEqual(meta["acquisition"]["mode"], "WIRED LOOPBACK WITH SYNTHETIC ECHO")
        self.assertEqual(meta["acquisition"]["approved_vmax"], 0.05)
        self.assertEqual(fake.enabled, [False, False])


if __name__ == "__main__":
    unittest.main()
