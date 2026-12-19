"""Offline checks only. No board, browser or credentials needed."""
import argparse
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.request import urlopen

import numpy as np
from tools import prism_scope as scope


class ScopeTest(unittest.TestCase):
    def test_demo(self):
        model = scope.offline()
        self.assertEqual(model["source"], "SIMULATION")
        self.assertEqual(len(model["tx"]), 512)
        frames = model["frames"]
        self.assertEqual([frames[i]["state"] for i in (0, 73, 105, 155)],
                         ["AIR CAL", "MOVING", "OFFSET", "QUIET"])
        self.assertIsNone(frames[44]["level"])
        self.assertGreater(frames[105]["level"], 0)
        pair = next(iter(scope.demo(180)))
        for key, row in (("rx", 0), ("ref", 1)):
            np.testing.assert_array_equal(frames[0][key], pair[row, 8192:8704])
        self.assertNotIn("/*PRISM_DATA*/null", scope.html(model))

    def test_local_viewer(self):
        args = argparse.Namespace(enable_stream=True, allow_board_code=True,
                                  coil_wiring=True, vmax=.05, frames=180, stream_demo=False, live=True,
                                  lang="th", no_open=False)
        urls = []

        def fake_live(options, accept):
            with urlopen(urls[-1], timeout=3) as response:
                body = response.read()
                self.assertIn(b'"streaming":true', body)
                self.assertIn(b'"language":"th"', body)

            def forward(i, elapsed, pair):
                accept(i, elapsed, pair)
                if i in (0, 50, 179):
                    with urlopen(urls[-1]+"frames/"+str(i), timeout=3) as response:
                        batch = json.load(response)
                    self.assertEqual([f["i"] for f in batch["frames"]], [i])
                    self.assertEqual(batch["status"], "Receiving")
                    self.assertEqual(batch["frames"][0]["read"], i*scope.PERIOD)
            # Exercise the actual Phase 3B binary protocol, detector and HTTP viewer.
            wire = io.BytesIO()
            agent = scope.dma.ba
            for i, pair in enumerate(scope.demo(options.frames)):
                wire.write(agent.STREAM_HEADER.pack(b"DMA1", i, i*scope.PERIOD))
                wire.write(pair.astype("<i2").tobytes())
            wire.write(agent.pack(dict(status="OK", outputs_off_confirmed=True,
                                       filled=True, streamed=options.frames), {}))
            wire.seek(0)
            return scope.dma.receive(wire, options.frames, forward)

        with tempfile.TemporaryDirectory() as tmp, \
                patch.object(scope.dma, "live", side_effect=fake_live) as run, \
                patch("builtins.input", side_effect=["cancel", "START", ""]), \
                patch("webbrowser.open", side_effect=urls.append):
            folder = Path(tmp)
            scope.stream(args, folder)
            run.assert_not_called()
            scope.stream(args, folder)
            result = scope.offline(folder/"stream.npz")
            self.assertEqual(len(result["frames"]), 180)
            self.assertEqual(result["source"], "REPLAY / BOARD DMA")
            self.assertTrue((folder/"scope.html").is_file())
            args.enable_stream = False
            with self.assertRaises(ValueError):
                scope.stream(args, folder)
            run.assert_called_once()

    def test_simulated_stream_never_touches_board(self):
        args = argparse.Namespace(stream_demo=True, live=False, frames=100, lang="en", no_open=True)
        with tempfile.TemporaryDirectory() as tmp, \
                patch.object(scope.dma, "live") as board, \
                patch("builtins.input", return_value=""), \
                patch.object(scope.time, "sleep"), patch.object(scope.webbrowser, "open") as browser:
            folder = Path(tmp)
            scope.stream(args, folder)
            board.assert_not_called()
            browser.assert_not_called()
            model = scope.offline(folder / "stream.npz")
            self.assertEqual(model["source"], "REPLAY / SIMULATION")
            self.assertEqual(len(model["frames"]), 100)
            self.assertNotIn("/*PRISM_DATA*/null", (folder / "scope.html").read_text())

    def test_reject_non_phase3b_recording(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "stream.npz"
            np.savez(path, source="BOARD DMA", sample_rate=125e6,
                     pairs=np.zeros((100, 2, scope.nems.FRAME), dtype=np.int16))
            with self.assertRaises(ValueError):
                scope.offline(path)

    def test_no_snapshot_after_failed_shutdown(self):
        args = argparse.Namespace(stream_demo=False, live=True, frames=100, lang="en", no_open=True,
                                  enable_stream=True, allow_board_code=True, coil_wiring=True, vmax=.05)
        with tempfile.TemporaryDirectory() as tmp, patch("builtins.input", return_value="START"), \
                patch.object(scope.dma, "live", return_value={"outputs_off_confirmed": False}):
            folder = Path(tmp)
            with self.assertRaises(RuntimeError):
                scope.stream(args, folder)
            self.assertFalse((folder / "scope.html").exists())
