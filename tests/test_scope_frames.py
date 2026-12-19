"""The Phase 3C viewer fed by the proven `board frame` session (fake board, no hardware or browser)."""
import argparse
import json
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest import mock
from urllib.request import urlopen

import numpy as np

from radar_phase2 import __main__ as cli
from radar_phase2 import board_agent as ba
from radar_phase2 import board_transport as bt
from radar_phase2.core import synthesize
from tests.fake_rp import FakeBoard
from tests.test_board_agent import Board
from tests.test_cli_board import CONFIG, InProcessRunner
from tests.test_coil_track import in_process_exchange
from radar_phase2 import coil_track as ct
from tools import nems
from tools import prism_scope as scope


def options(**kw):
    base = dict(board_frames=True, band="low", frames=5, air_frames=3, vmax=0.05, allow_board_code=True,
                coil_wiring=True, lang="th", no_open=False, askpass=None, name=None, note=None, period=0.125)
    base.update(kw)
    return argparse.Namespace(**base)


class ScopeBoardCase(unittest.TestCase):
    """Fake Board A behind the real transport, session and viewer; no test methods of its own."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.sessions, self.urls = [], []
        for target, value in ((bt, "load_board"),):
            patcher = mock.patch.object(target, value, return_value=dict(CONFIG))
            patcher.start()
            self.addCleanup(patcher.stop)

    def fake_board(self, fake):
        board = Board(fake)
        self.addCleanup(board.tmp.cleanup)

        @contextmanager
        def session(check_cmd, lock, owner, **kw):
            self.sessions.append(owner)
            yield

        return [mock.patch.object(bt, "SshRunner", return_value=InProcessRunner(board.env())),
                mock.patch.object(bt, "board_session", session),
                mock.patch.object(ct, "exchange", in_process_exchange(board)),
                mock.patch("webbrowser.open", side_effect=self.urls.append)]

    def run_scope(self, args, answers, patches):
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        replies = iter(answers)

        def answer(prompt=""):
            reply = next(replies)
            return reply(prompt) if callable(reply) else reply

        with mock.patch("builtins.input", side_effect=answer):
            return scope.board_frames(args, self.folder)

    def fake(self):
        return FakeBoard(source=(0, 0), gain=(0.75, 0.88), status={"rp_GenSetLoadMode": 24, "rp_GenGetLoadMode": 24})



class BoardFramesScopeTests(ScopeBoardCase):
    def test_every_gate_is_checked_before_any_contact(self):
        never = AssertionError("the board must not be contacted")
        bad = [dict(allow_board_code=False), dict(coil_wiring=False), dict(vmax=None), dict(vmax=0.06),
               dict(vmax=0), dict(band="hf"), dict(frames=3), dict(frames=241), dict(air_frames=1),
               dict(period=0.05), dict(frames=200, period=0.2)]
        with mock.patch.object(bt, "SshRunner", side_effect=never), \
                mock.patch.object(bt, "board_session", side_effect=never), \
                mock.patch("builtins.input", side_effect=never):
            for change in bad:
                with self.subTest(change), self.assertRaises(ValueError):
                    scope.board_frames(options(**change), self.folder)

    def test_frames_stream_to_the_viewer_through_the_shared_session(self):
        fake = self.fake()
        seen = {}

        def close_viewer(prompt):
            with urlopen(self.urls[-1], timeout=3) as response:
                seen["page"] = response.read()
            with urlopen(self.urls[-1] + "frames/0", timeout=3) as response:
                seen["packet"] = json.load(response)
            return ""

        self.run_scope(options(), ["cancel"], self.fake_board(fake))
        self.assertEqual(self.sessions, [])
        self.assertEqual(fake.ever_enabled, [False, False])

        self.run_scope(options(), ["START", close_viewer], self.fake_board(fake))
        self.assertEqual(len(self.sessions), 1)
        self.assertIn(b'"source":"BOARD FRAMES"', seen["page"])
        self.assertIn(b'"language":"th"', seen["page"])
        frames = seen["packet"]["frames"]
        self.assertEqual(seen["packet"]["status"], "Complete")
        self.assertEqual([f["i"] for f in frames], [0, 1, 2, 3, 4])
        self.assertEqual([f["state"] for f in frames][:3], ["AIR CAL"] * 3)
        self.assertEqual(len(frames[0]["rx"]), 512)
        self.assertIsNotNone(frames[4]["change"])
        self.assertEqual(fake.enabled, [False, False])

        status = json.loads((self.folder / "status.json").read_text())
        self.assertEqual(status["status"], "COMPLETE")
        self.assertTrue(status["outputs_off_confirmed"])
        self.assertEqual([e["mode"] for e in status["board_log"]], ["check", "track", "off"])  # one SSH job
        self.assertEqual(status["track"]["streamed"], 5)
        self.assertEqual(status["period_s"], 0.125)
        self.assertEqual(status["decimation"], 256)
        self.assertFalse(status["radiates"])
        self.assertEqual(len(status["frame_times_s"]), 5)
        self.assertTrue((self.folder / "scope.html").is_file())
        self.assertEqual(len((self.folder / "metrics.csv").read_text().splitlines()), 6)
        capture = nems.load_run(self.folder)  # the record is a regular board frame record
        self.assertEqual(capture.rx.shape, (5, ba.GUARD + 2 * ba.FRAME))

    def test_rf_band_plays_the_real_band(self):
        fake = self.fake()
        self.run_scope(options(band="rf", frames=4), ["START", ""], self.fake_board(fake))
        status = json.loads((self.folder / "status.json").read_text())
        self.assertEqual(status["decimation"], 1)
        self.assertTrue(status["radiates"])
        self.assertEqual(fake.acq["dec"], 1)
        page = (self.folder / "scope.html").read_text()
        self.assertIn('"fs":125000000.0', page)

    def test_unconfirmed_shutdown_leaves_no_snapshot(self):
        fake = self.fake()

        def stuck(runner, payload, count, on_record, budget_s):
            raise TimeoutError("no reply")

        patches = self.fake_board(fake) + [
            mock.patch.object(ct, "exchange", stuck),
            mock.patch.object(bt.RedPitayaTransport, "outputs_off", lambda transport: None)]
        with self.assertRaises(TimeoutError):
            self.run_scope(options(), ["START", ""], patches)
        status = json.loads((self.folder / "status.json").read_text())
        self.assertEqual(status["status"], "STOP_UNCONFIRMED")
        self.assertFalse(status["outputs_off_confirmed"])
        self.assertFalse((self.folder / "scope.html").exists())

    def test_recorded_frame_runs_replay_with_the_same_states(self):
        fake = self.fake()
        live = {}

        def keep(prompt):
            with urlopen(self.urls[-1] + "frames/0", timeout=3) as response:
                live["frames"] = json.load(response)["frames"]
            return ""

        self.run_scope(options(frames=6), ["START", keep], self.fake_board(fake))
        model = scope.frames_offline([self.folder], air_frames=3)
        self.assertEqual(model["source"], "REPLAY / BOARD FRAMES")
        self.assertEqual(model["axis"], "frame")
        self.assertEqual([f["state"] for f in model["frames"]], [f["state"] for f in live["frames"]])
        self.assertEqual([f["t"] for f in model["frames"]], [f["t"] for f in live["frames"]])
        twice = scope.frames_offline([self.folder, self.folder], air_frames=3)
        self.assertEqual(len(twice["frames"]), 12)
        self.assertEqual(twice["count"], 12)
        self.assertNotIn("/*PRISM_DATA*/null", scope.html(twice))

    def test_replay_refuses_mixed_bands_or_incomplete_runs(self):
        fake = self.fake()
        self.run_scope(options(frames=4), ["START", ""], self.fake_board(fake))
        other = self.folder / "rf"
        other.mkdir()
        status = json.loads((self.folder / "status.json").read_text())
        (other / "status.json").write_text(json.dumps(dict(status, decimation=1)))
        (other / "coil_frame.npz").write_bytes((self.folder / "coil_frame.npz").read_bytes())
        with self.assertRaises(ValueError):
            scope.frames_offline([self.folder, other], air_frames=3)
        (other / "status.json").write_text(json.dumps(dict(status, status="STOPPED")))
        with self.assertRaises(ValueError):
            scope.frames_offline([other], air_frames=3)

    def test_the_template_is_the_one_board_frame_plays(self):
        expected = np.asarray(synthesize(cli.scene_for(argparse.Namespace(scene=None)))["out1"]).reshape(-1)
        np.testing.assert_array_equal(scope.coil_template(), expected)


if __name__ == "__main__":
    unittest.main()
