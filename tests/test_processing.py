from contextlib import redirect_stderr, redirect_stdout
from dataclasses import asdict
from io import BytesIO, StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from scipy.signal import find_peaks

from radar_phase2.__main__ import main, parser, run
from radar_phase2.core import (
    DF,
    DR,
    F,
    FS,
    GRID,
    M,
    N,
    R,
    Scene,
    Target,
    analyze,
    dechirp,
    detect,
    simulate,
    synthesize,
    transform,
    waveform,
)
from radar_phase2.dashboard import serve
from radar_phase2.output import replay

STARTER = Path(__file__).resolve().parents[1] / "reference/results/synthetic_frame.npz"


class SignalTests(unittest.TestCase):
    def test_reference_reproduced_with_separate_background_reference(self):
        a = simulate(Scene())
        with np.load(STARTER, allow_pickle=False) as old:
            for k in old:
                np.testing.assert_allclose(
                    a[k],
                    old[k],
                    rtol=0,
                    atol=0 if k in ("in1", "in2", "background") else 1e-12,
                )
        self.assertFalse(np.array_equal(a["in1"], a["background_in1"]))
        self.assertEqual(M * N, 16384)
        self.assertEqual(FS, 488281.25)

    def test_isolated_targets_both_signs_and_off_grid(self):
        ref = waveform(Target(0, 0, 1))
        for t in [*Scene().truth().values(), Target(72.38, -174.5, 0.12)]:
            with self.subTest(t=t):
                spectrum = transform(dechirp(ref, waveform(t)))
                p = detect(spectrum, spectrum.max())[0]
                self.assertLess(abs(p["range_m"] - t.range_m), DR / 2)
                self.assertLess(abs(p["doppler_hz"] - t.doppler_hz), DF / 2)

    def test_ceiling_sweep_and_unresolved_raw_pair(self):
        for c in (2.0, 2.25, 2.5):
            with self.subTest(c=c):
                s = Scene(ceiling=c)
                d = analyze(simulate(s), s)
                self.assertIsNone(d["raw"]["errors"]["ceiling"])
                idx = find_peaks(d["raw"]["profile"])[0]
                self.assertEqual(sum(-2 <= d["range_m"][i] <= 6 for i in idx), 1)
                for k in ("target_1", "target_2", "ceiling"):
                    err = d["corrected"]["errors"][k]
                    self.assertLess(abs(err["error_m"]), DR / 2)
                    self.assertLess(abs(err["error_hz"]), DF / 2)
                if c == 2.25:
                    self.assertAlmostEqual(
                        d["corrected"]["errors"]["ceiling"]["error_m"], 0.092128578125
                    )

    def test_full_grid_detector_including_outside_display_and_seam(self):
        a = np.zeros((len(F), len(R)))
        a[0, 0], a[-1, 0], a[50, 1000] = 1, 0.8, 0.7
        peaks = detect(a, 1)
        self.assertEqual([p["range_m"] for p in peaks], [R[0], R[1000]])
        self.assertEqual(detect(a * 0, 1), [])

    def test_same_scene_background_cancels_ceiling(self):
        a = simulate(Scene())
        a["background"] = a["in2"]
        a["background_in1"] = a["in1"]
        self.assertEqual(analyze(a)["corrected"]["peaks"], [])

    def test_leakage_gain_mismatch_leaves_predictable_residual(self):
        s = Scene(ceiling_amp=0, targets=(), noise=0, drift=0.01)
        a = simulate(s)
        d = analyze(a, s)
        self.assertAlmostEqual(d["corrected"]["peaks"][0]["db"], -40, delta=0.1)
        self.assertEqual(d["corrected"]["peaks"][0]["range_m"], 0)

    def test_invalid_inputs_and_clipping(self):
        for case in (
            {"ceiling": 1.99},
            {"ceiling": 2.51},
            {"noise": float("nan")},
            {"targets": [dict(range_m=0, doppler_hz=480, amplitude=0.1)]},
        ):
            with self.assertRaises(ValueError):
                Scene.parse(case)
        with self.assertRaisesRegex(ValueError, "clipping"):
            synthesize(Scene(leakage=1.3))
        with self.assertRaisesRegex(ValueError, "clipping"):
            simulate(Scene(noise=0.1))


class WorkflowTests(unittest.TestCase):
    def test_legacy_replay_and_no_invented_truth(self):
        a, d, meta = replay(STARTER)
        self.assertIsNone(d["scene"])
        self.assertEqual(meta["background_reference"], "starter shared IN1")
        self.assertEqual(d["label"], "REPLAY / SIMULATION")
        self.assertAlmostEqual(d["corrected"]["peaks"][2]["range_m"], 2.342128578125)

    def test_saved_run_replays_and_never_overwrites(self):
        with (
            tempfile.TemporaryDirectory() as root,
            redirect_stdout(StringIO()),
            redirect_stderr(StringIO()),
        ):
            self.assertEqual(main(["simulate", "--out", root]), 0)
            out = next(Path(root).iterdir())
            self.assertEqual(
                json.loads((out / "status.json").read_text())["status"], "COMPLETE"
            )
            self.assertTrue(
                (out / "Range-Doppler.png").read_bytes().startswith(b"\x89PNG")
            )
            self.assertNotIn("__INITIAL_DATA__", (out / "dashboard.html").read_text())
            _, d, _ = replay(out / "frame.npz")
            self.assertEqual(
                d["raw"]["peaks"],
                json.loads((out / "summary.json").read_text())["raw"]["peaks"],
            )
            self.assertEqual(main(["preflight", "--out", root]), 2)
            self.assertEqual(
                main(["hil", "--enable-hil", "--confirm-wiring", "--out", root]), 2
            )
            self.assertEqual(len(list(Path(root).iterdir())), 3)
            self.assertEqual(len(list(Path(root).glob("*/frame.npz"))), 1)

    def test_mock_uses_measured_inputs(self):
        a, d, m = run(parser().parse_args(["hil", "--mock"]))
        self.assertEqual(d["label"], "MOCK")
        self.assertTrue(m["acquisition"]["outputs_off_confirmed"])
        self.assertFalse(np.array_equal(a["in1"], a["out1"]))
        np.testing.assert_allclose(d["in1"], a["raw_full_in1_v"][0] / 0.05)
        self.assertIsNotNone(d["corrected"]["errors"]["ceiling"])

    def test_reject_bad_recordings(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "bad.npz"
            a = simulate(Scene())
            meta = dict(grid=GRID, source="SIMULATION", scene=asdict(Scene()))
            for changes, overrides in [
                ({"in1": a["in1"][:-1]}, {}),
                ({"in2": np.ones((M, N))}, {}),
                ({"in1": a["in1"] * np.nan}, {}),
                ({}, {"dropped_samples": 2}),
                ({}, {"grid": dict(GRID, fs=125e6)}),
            ]:
                np.savez(path, **(a | changes), metadata=json.dumps(meta | overrides))
                with self.assertRaises(ValueError):
                    replay(path)

    def test_dashboard_http_in_memory(self):
        # The test runs the real HTTP handler without opening a listening socket.
        with (
            patch("radar_phase2.dashboard.HTTPServer") as server,
            redirect_stdout(StringIO()),
        ):
            serve(analyze(simulate(Scene()), Scene()), 8765)
        addr, handler = server.call_args.args
        self.assertEqual(addr, ("127.0.0.1", 8765))

        def request(method, route, scene):
            body = json.dumps(scene).encode()
            raw = f"{method} {route} HTTP/1.0\r\nContent-Type: application/json\r\nContent-Length: {len(body)}\r\n\r\n".encode()
            buf = BytesIO()

            class Stream:
                def makefile(self, *args):
                    return BytesIO(raw + body)

                def sendall(self, chunk):
                    buf.write(chunk)

            with redirect_stderr(StringIO()):
                handler(Stream(), ("127.0.0.1", 0), object())
            return buf.getvalue().split(b"\r\n\r\n", 1)

        self.assertIn(b"PRISM-R", request("GET", "/", {})[1])
        header, result = request("POST", "/simulate", {"ceiling": 2.5})
        self.assertIn(b"200 OK", header)
        self.assertAlmostEqual(
            json.loads(result)["corrected"]["peaks"][2]["range_m"], 2.5763414359375
        )
        self.assertIn(b"400", request("POST", "/simulate", {"noise": -1})[0])
        self.assertIn(b"404", request("POST", "/hil", {})[0])
