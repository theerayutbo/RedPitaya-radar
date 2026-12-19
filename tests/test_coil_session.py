"""One shared coil-frame session for `board frame` and the scope (fake board, no hardware)."""
import unittest
from contextlib import contextmanager
from unittest import mock

import numpy as np

from radar_phase2 import board_agent as ba
from radar_phase2 import board_transport as bt
from radar_phase2 import coil_session as cs
from tests.fake_rp import FakeBoard
from tests.test_board_agent import TEST_BOARD, Board
from tests.test_cli_board import InProcessRunner

TEMPLATE = np.tile(np.sin(np.linspace(0, 40 * np.pi, 512)), 32)


class CoilSessionTests(unittest.TestCase):
    def setUp(self):
        self.sessions = []

        @contextmanager
        def session(check_cmd, lock, owner, **kw):
            self.sessions.append((lock, owner))
            yield

        patcher = mock.patch.object(bt, "board_session", session)
        patcher.start()
        self.addCleanup(patcher.stop)

    def transport(self, fake):
        board = Board(fake)
        self.addCleanup(board.tmp.cleanup)
        return bt.RedPitayaTransport(InProcessRunner(board.env()), wiring_confirmed=True,
                                     allow_board_code=True, approved_vmax=0.05, board=TEST_BOARD)

    def fake(self, **kw):
        return FakeBoard(source=(0, 0), gain=(0.75, 0.88),
                         status={"rp_GenSetLoadMode": 24, "rp_GenGetLoadMode": 24}, **kw)

    def test_frames_reach_the_callback_one_by_one_in_one_locked_session(self):
        fake, seen, results, status = self.fake(), [], [], {}
        transport = self.transport(fake)

        def on_frame(i, frame):
            # the callback runs between finite frames: nothing is enabled at that moment
            seen.append((i, frame["decimation"], list(fake.enabled)))

        cs.coil_frames(transport, TEMPLATE, [256, 1, 256], "test owner", status, results, on_frame)
        self.assertEqual(seen, [(0, 256, [False, False]), (1, 1, [False, False]), (2, 256, [False, False])])
        self.assertEqual(len(results), 3)
        self.assertEqual(self.sessions, [(bt.MAC_LOCK, "test owner")])
        self.assertEqual([e["mode"] for e in status["board_log"]], ["check", "frame", "frame", "frame", "off"])
        self.assertTrue(status["device_access_attempted"])
        self.assertTrue(status["outputs_off_confirmed"])
        self.assertEqual(results[0]["records"]["in1_codes"].shape, (ba.GUARD + 2 * ba.FRAME,))

    def test_a_failing_callback_stops_the_run_and_still_turns_outputs_off(self):
        fake, results, status = self.fake(), [], {}
        transport = self.transport(fake)

        def on_frame(i, frame):
            raise KeyboardInterrupt

        with self.assertRaises(KeyboardInterrupt):
            cs.coil_frames(transport, TEMPLATE, [256, 256, 256], "test owner", status, results, on_frame)
        self.assertEqual(len(results), 1)
        self.assertEqual([e["mode"] for e in status["board_log"]], ["check", "frame", "off"])
        self.assertTrue(status["outputs_off_confirmed"])
        self.assertEqual(fake.enabled, [False, False])

    def test_an_unconfirmed_frame_stops_before_the_callback(self):
        fake, seen, results, status = self.fake(), [], [], {}
        transport = self.transport(fake)
        capture = transport.capture_coil_frame

        def unconfirmed(template, **kw):
            frame = capture(template, **kw)
            transport.outputs_enabled = True  # the reply did not confirm OUT1 off
            return frame

        with mock.patch.object(transport, "capture_coil_frame", side_effect=unconfirmed), \
                self.assertRaisesRegex(RuntimeError, "STOP_UNCONFIRMED"):
            cs.coil_frames(transport, TEMPLATE, [256, 256], "test owner", status, results,
                           lambda i, frame: seen.append(i))
        self.assertEqual(seen, [])
        self.assertEqual(len(results), 1)
        self.assertEqual([e["mode"] for e in status["board_log"]], ["check", "frame", "off"])

    def test_a_failed_capability_check_sends_nothing(self):
        fake, results, status = self.fake(), [], {}
        transport = self.transport(fake)
        with mock.patch.object(transport, "verify_capabilities", return_value={"ok": False, "error": "busy"}):
            with self.assertRaisesRegex(RuntimeError, "capability check failed: busy"):
                cs.coil_frames(transport, TEMPLATE, [256], "test owner", status, results)
        self.assertEqual(results, [])
        self.assertEqual(fake.ever_enabled, [False, False])
        self.assertTrue(status["outputs_off_confirmed"])

    def test_an_unknown_decimation_is_refused_before_the_lock(self):
        fake, status = self.fake(), {}
        transport = self.transport(fake)
        for plan in ([], [16], [256] * 101):
            with self.subTest(plan=len(plan)), self.assertRaises(ValueError):
                cs.coil_frames(transport, TEMPLATE, plan, "test owner", status, [])
        self.assertEqual(self.sessions, [])
        self.assertNotIn("device_access_attempted", status)


if __name__ == "__main__":
    unittest.main()
