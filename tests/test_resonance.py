"""Phase 3D. Synthetic signals and a simulated rp module only."""
import argparse
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from radar_phase2 import board_agent as ba, dma_stream as dma
from tests.fake_rp import FakeBoard
from tests.test_board_agent import Board, TEST_BOARD
from tests.test_nems import save_capture
from tests.test_nems_round import Bench, manifest
from tools import nems, prism_scope as scope, resonance as rf


def segment(pairs):
    rx, ref = np.stack(pairs).transpose(1, 0, 2)
    pads = ((0, 0), (nems.GUARD, nems.FRAME))
    return nems.Capture(1, .025, dma.TEMPLATE, np.pad(rx, pads), np.pad(ref, pads))


class Tracking(unittest.TestCase):
    def test_air_hold_and_return(self):
        model = scope.offline(count=56, radio=True)
        json.dumps(model, allow_nan=False)
        rows = model["frames"]
        self.assertEqual(rows[0]["state"], "AIR CAL")
        self.assertEqual(rows[15]["state"], "QUIET")
        self.assertEqual(rows[32]["state"], "HAND LIKELY")
        self.assertLess(rows[32]["coherence"], .7)
        self.assertAlmostEqual(rows[32]["shift"], -2.8, delta=.35)
        self.assertGreater(rows[32]["drop"], 55)
        self.assertEqual(rows[30]["baseline"], rows[40]["baseline"])
        self.assertEqual(rows[-1]["state"], "QUIET")

    def test_slow_drift_and_bad_reference(self):
        tr = rf.Tracker()
        rows = [tr.step(pair, i, i/8) for i, pair in enumerate(rf.demo(56, hand=False, drift=.8))]
        self.assertEqual({r["state"] for r in rows}, {"AIR CAL", "QUIET"})
        self.assertGreater(rows[-1]["base_peak"], rows[12]["base_peak"] + .35)
        baseline = tr.base.copy()
        bad = np.zeros((2, ba.FRAME), dtype=np.int16)
        self.assertEqual(tr.step(bad, 56, 7)["state"], "LOW QUALITY")
        np.testing.assert_equal(tr.base, baseline)
        bad[0, 0] = -8192
        with self.assertRaises(ValueError):
            tr.step(bad, 57, 8)

    def test_moderate_after_hand_drift_can_recover(self):
        pairs = list(rf.demo(56))
        tr = rf.Tracker()
        for i, pair in enumerate(pairs):
            if i >= 44:
                pair[0] = np.rint(.88*pair[0])
            row = tr.step(pair, i, i/8)
            if i == 45:
                self.assertGreater(row["drop"], 15)
        self.assertEqual(row["state"], "QUIET")
        self.assertLess(row["drop"], 14)

    def test_amplitude_only_does_not_call_a_hand(self):
        tr = rf.Tracker()
        for i, pair in enumerate(rf.demo(56, hand=False)):
            if i > 20:
                pair[0] //= 2
            row = tr.step(pair, i, i/8)
            self.assertNotEqual(row["state"], "HAND LIKELY")
        self.assertEqual(row["state"], "DRIFT")

    def test_three_stage_data_and_target_independent_mask(self):
        pairs = list(rf.demo(56))
        runs = [segment(pairs[:8]), segment(pairs[29:35]), segment(pairs[-6:])]
        # Strong attenuation reduces coherence even with small absolute error.
        result, data = nems.analyse(*runs)
        self.assertTrue(np.any(data["coherence"][8:14] < .7))
        self.assertGreater(result["retained_bins"], 8)
        self.assertEqual(result["frames_above"]["test"], 6)
        with tempfile.TemporaryDirectory() as tmp:
            paths = [Path(tmp)/str(i) for i in range(3)]
            for path, capture in zip(paths, runs):
                save_capture(path, capture)
            model = scope.rf_runs(paths)
            self.assertTrue(model["indexed"])
            self.assertIsNone(model["frames"][10]["t"])
            self.assertEqual(model["frames"][10]["state"], "HAND LIKELY")
            with self.assertRaises(ValueError):
                scope.rf_runs([paths[0]]*3)
        runs[1].ref[:] = 0
        self.assertEqual(nems.analyse(*runs)[0]["verdict"], "LOW_QUALITY")

    def test_failed_air_analysis_preserves_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            bench = Bench(tmp)
            with patch.object(nems, "analyse", side_effect=ValueError("insufficient reference")):
                with self.assertRaises(ValueError):
                    bench.go(bands=("rf",))
            record = manifest(bench)
            self.assertEqual(record["status"], "ANALYSIS_FAILED")
            self.assertEqual([r["folder"] for r in record["steps"] if r["band"] == "rf"],
                             [str(bench.folders[stage, "rf"]) for stage in nems.LABELS])

    def test_bad_air_cannot_be_replaced_with_test_data(self):
        pairs = list(rf.demo(56))
        runs = [segment(pairs[:8]), segment(pairs[29:35]), segment(pairs[-6:])]
        runs[0].ref[:] = 0
        with tempfile.TemporaryDirectory() as tmp:
            paths = [Path(tmp)/str(i) for i in range(3)]
            for path, capture in zip(paths, runs):
                save_capture(path, capture)
            self.assertEqual({r["state"] for r in scope.rf_runs(paths)["frames"]}, {"LOW QUALITY"})

    def test_stream_roundtrip_and_confirmation(self):
        args = argparse.Namespace(rf=True, stream_demo=True, live=False, frames=56, no_open=True,
                                  lang="th", enable_stream=True, allow_board_code=True,
                                  coil_wiring=True, vmax=.05)
        with tempfile.TemporaryDirectory() as tmp, patch.object(dma, "live") as board, \
                patch("builtins.input", return_value="START"), patch.object(scope.time, "sleep"):
            path = Path(tmp)
            scope.stream(args, path)
            model = scope.offline(path/"stream.npz")
            self.assertEqual(model["fs"], 125e6)
            self.assertEqual(model["frames"][32]["state"], "HAND LIKELY")
            args.live, args.stream_demo = True, False
            scope.stream(args, path)
            board.assert_not_called()
            args.frames = 57
            with self.assertRaises(ValueError):
                scope.stream(args, path)


class RadioBoard(unittest.TestCase):
    def run_fake(self, fake, changes=None, fail=False):
        board = Board(fake)
        self.addCleanup(board.tmp.cleanup)
        env = board.env()
        clock = [0.]
        env.monotonic = lambda: clock[0]
        env.sleep = lambda s: clock.__setitem__(0, clock[0]+s)
        frames = []

        def send(i, t, pair):
            self.assertEqual(fake.enabled, [False, False])
            if fail:
                raise BrokenPipeError()
            frames.append((i, t, pair))

        env.stream_sink = send
        job, arrays = ba.unpack(dma.request(TEST_BOARD, 4, .05, rf=True))
        job.update(changes or {})
        rc, meta, _ = ba.run_job(job, arrays, env)
        self.assertEqual(fake.enabled, [False, False])
        self.assertFalse(fake.ever_enabled[1])
        return rc, meta, frames

    def test_rf_pacing(self):
        rc, meta, records = self.run_fake(FakeBoard(source=(0, 0), origin_shift=40))
        self.assertEqual(rc, 0, meta)
        np.testing.assert_allclose([t for _, t, _ in records], np.arange(4)*rf.PERIOD)
        self.assertEqual(meta["decimation"], 1)
        self.assertEqual(meta["readback"]["ch1"]["burst_count"], 1)
        self.assertTrue(meta["outputs_off_confirmed"])

    def test_refusals(self):
        for change in (dict(allow_rf=False), dict(allow_stream=False), dict(frames=57),
                       dict(amplitude_v=.04), dict(decimation=256), dict(outputs=[1, 2])):
            fake = FakeBoard(source=(0, 0))
            rc, _, _ = self.run_fake(fake, change)
            self.assertEqual(rc, ba.EXIT_REFUSED, change)
            self.assertFalse(any(fake.ever_enabled))

    def test_errors_stop_transmission(self):
        for options in (dict(clip=True), dict(trigger_fires=False), dict(finite=False),
                        dict(trig_ptr_offset_ch2=2), dict(written_extra=-12), {}):
            rc, meta, records = self.run_fake(FakeBoard(source=(0, 0), **options), fail=not options)
            self.assertNotEqual(rc, 0, options)
            self.assertTrue(meta["outputs_off_confirmed"])
            self.assertFalse(records)

    def test_binary_agent_to_host(self):
        runner = dma.bt.SshRunner(host="fake", known_hosts="unused", ssh_timeout_s=20)
        bootstrap = dma.bt.BOOTSTRAP.replace(
            "sys.exit(m.entry(d[i+1+n:]))",
            "from tests.test_board_agent import Board,FakeBoard;"
            "b=Board(FakeBoard(source=(0,0)));e=b.env();e.stream_sink=m.send_dma_frame;"
            "rc,reply=m.execute(d[i+1+n:],e);sys.stdout.buffer.write(reply);sys.exit(rc)")
        records = []
        with patch.object(runner, "command", return_value=([sys.executable, "-c", bootstrap], os.environ)):
            meta = dma.exchange(runner, dma.request(TEST_BOARD, 4, .05, rf=True), 4,
                                lambda i, t, pair: records.append((i, t, pair.shape)))
        self.assertEqual(records[-1][2], (2, ba.FRAME))
        self.assertEqual(meta["streamed"], 4)
        self.assertTrue(meta["outputs_off_confirmed"])
