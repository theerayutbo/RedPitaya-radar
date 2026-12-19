"""Phase 3E fixed-air features and profile demo. No board access."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from tools import prism_scope as scope
from tools import resonance as rf


class DistanceFeatures(unittest.TestCase):
    def test_air_is_frozen_while_detector_adapts(self):
        tracker = rf.Tracker()
        rows = [tracker.step(pair, i, i/8) for i, pair in enumerate(
            rf.demo(56, hand=False, drift=.8))]
        self.assertTrue(all("gap_features" not in r for r in rows[:rf.WARMUP]))
        f = rows[-1]["gap_features"]
        self.assertEqual(f["air"], rows[rf.WARMUP]["base_peak"])
        self.assertAlmostEqual(f["shift"], rows[-1]["peak"] - f["air"])
        self.assertGreater(f["shift"] - rows[-1]["shift"], .3)
        self.assertGreaterEqual(f["floorMHz"], .05)
        self.assertGreaterEqual(f["floorPct"], 2.)
        bad = tracker.step(np.zeros_like(next(rf.demo(56))), 56, 7.)
        self.assertNotIn("gap_features", bad)

    def test_five_references_and_held_out_window(self):
        model = scope.distance_demo()
        self.assertEqual(model["source"], "SIMULATION")
        self.assertEqual([cm for cm, _ in model["demoAnchors"]], [1, 2, 3, 5, 10])
        self.assertGreater(model["checkFrame"] - 4, model["demoAnchors"][-1][1])
        refs = [model["frames"][end]["gap_features"] for _, end in model["demoAnchors"]]
        for left, right in zip(refs, refs[1:]):
            self.assertLess(left["shift"], right["shift"])
            self.assertGreater(left["drop"], right["drop"])
        text = scope.html(model)
        self.assertNotIn("/*RF_GAP*/", text)
        self.assertIn("prism-rf-gap-v1", text)
        json.dumps(model, allow_nan=False)

    def test_replay_recomputes_features_from_adc(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"stream.npz"
            np.savez(path, pairs=np.stack(list(rf.demo(56))), sample_rate=rf.FS,
                     trigger_s=np.arange(56)*rf.PERIOD, source="BOARD DMA")
            model = scope.offline(path)
            self.assertNotIn("demoAnchors", model)
            self.assertNotIn("checkFrame", model)
            self.assertEqual(model["source"], "REPLAY / BOARD DMA")
            expected = scope.offline(count=56, radio=True)
            self.assertEqual(model["frames"][32]["gap_features"],
                             expected["frames"][32]["gap_features"])

    def test_distance_demo_is_offline(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(scope.dma, "live") as board, \
                patch("sys.argv", ["scope", "--distance-demo", "--no-open", "--out", tmp]):
            scope.main()
            board.assert_not_called()
            page = next(Path(tmp).glob("scope-*/scope.html")).read_text()
            self.assertIn('"demoAnchors":', page)
            self.assertIn('"source":"SIMULATION"', page)
