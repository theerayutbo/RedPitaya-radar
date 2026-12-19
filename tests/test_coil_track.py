"""Agent mode ``track``: finite coil frames looped on the board, full record each (fake board only)."""
import os
import sys
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest import mock

import numpy as np

from radar_phase2 import __main__ as cli
from radar_phase2 import board_agent as ba
from radar_phase2 import board_transport as bt
from radar_phase2 import coil_track as ct
from tests.fake_rp import FakeBoard
from tests.test_board_agent import TEST_BOARD, Board
from tests.test_cli_board import InProcessRunner
from tools import nems
from tools import prism_scope as scope

TEMPLATE = scope.coil_template()
RECORD = ba.GUARD + 2 * ba.FRAME


def fake_board(**kw):
    return FakeBoard(source=(0, 0), gain=(0.75, 0.88), **kw)


class TrackAgentTests(unittest.TestCase):
    def run_fake(self, fake, changes=None, *, frames=4, decimation=1, fail=False, deadline=None, slow=0.0):
        board = Board(fake, deadline=deadline)
        self.addCleanup(board.tmp.cleanup)
        env = board.env()
        clock = [0.]
        env.monotonic = lambda: clock[0]
        env.sleep = lambda s: clock.__setitem__(0, clock[0] + s)
        records = []

        def sink(i, t, trig, written, data):
            self.assertEqual(fake.enabled, [False, False])  # a frame leaves the board only with outputs off
            if fail:
                raise BrokenPipeError()
            clock[0] += slow
            records.append((i, t, tuple(trig), tuple(written), data))

        env.record_sink = sink
        job, arrays = ba.unpack(ct.request(TEST_BOARD, TEMPLATE, frames, 0.05, decimation, 0.125))
        job.update(changes or {})
        rc, meta, _ = ba.run_job(job, arrays, env)
        self.assertEqual(fake.enabled, [False, False])
        self.assertFalse(fake.ever_enabled[1])
        return rc, meta, records, board

    def test_full_records_arrive_at_the_period_with_outputs_off(self):
        fake = fake_board(origin_shift=40)
        rc, meta, records, _ = self.run_fake(fake)
        self.assertEqual(rc, 0, meta)
        np.testing.assert_allclose([t for _, t, *_ in records], np.arange(4) * 0.125)
        for i, _, trig, written, data in records:
            self.assertEqual(data.shape, (2, RECORD))
            self.assertEqual(trig[0], trig[1])
            self.assertTrue(all(abs(w - 2 * ba.FRAME) <= 16 for w in written))
        body = records[0][4][1, ba.GUARD:ba.GUARD + ba.FRAME]
        tail = records[0][4][1, ba.GUARD + ba.FRAME + ba.GUARD:]
        self.assertGreater(float(np.std(body)), 20 * max(float(np.std(tail)), 1e-9))  # TX-off window is in the record
        self.assertEqual((meta["decimation"], meta["streamed"], meta["filled"]), (1, 4, True))
        self.assertEqual(meta["readback"]["ch1"]["burst_count"], 1)
        self.assertTrue(meta["outputs_off_confirmed"])
        self.assertEqual(fake.acq["dec"], 1)

    def test_the_deadline_is_rearmed_per_frame_and_only_with_outputs_off(self):
        fake = fake_board()
        armed = []

        def deadline(seconds):
            armed.append((seconds, list(fake.enabled)))
            return True

        rc, meta, records, _ = self.run_fake(fake, frames=5, deadline=deadline)
        self.assertEqual(rc, 0, meta)
        self.assertEqual(len(armed), 1 + 5)  # once for the job, then once per frame
        self.assertTrue(all(state == [False, False] for _, state in armed))
        self.assertTrue(all(0 < s <= ba.MAX_DEADLINE_S for s, _ in armed))

    def test_a_failed_rearm_stops_before_the_next_frame(self):
        fake = fake_board()
        calls = []

        def deadline(seconds):
            calls.append(seconds)
            return len(calls) < 3  # job, frame 1, then refuse frame 2

        rc, meta, records, _ = self.run_fake(fake, frames=5, deadline=deadline)
        self.assertEqual(rc, ba.EXIT_REFUSED)
        self.assertEqual(len(records), 1)
        self.assertTrue(meta["outputs_off_confirmed"])

    def test_a_run_that_overruns_its_budget_times_out(self):
        rc, meta, records, _ = self.run_fake(fake_board(), frames=8, slow=3.0)
        self.assertEqual(rc, ba.EXIT_TIMEOUT)
        self.assertLess(len(records), 8)
        self.assertTrue(meta["outputs_off_confirmed"])

    def test_low_band_needs_no_rf_approval_but_rf_does(self):
        rc, meta, records, _ = self.run_fake(fake_board(), dict(allow_rf=False), decimation=256)
        self.assertEqual(rc, 0, meta)
        self.assertEqual(meta["decimation"], 256)
        fake = fake_board()
        rc, _, records, _ = self.run_fake(fake, dict(allow_rf=False), decimation=1)
        self.assertEqual(rc, ba.EXIT_REFUSED)
        self.assertFalse(any(fake.ever_enabled))

    def test_refusals_happen_before_any_output(self):
        for change in (dict(allow_track=False), dict(frames=0), dict(frames=ba.TRACK_MAX + 1),
                       dict(period_s=0.05), dict(period_s=None), dict(frames=200, period_s=0.2),
                       dict(amplitude_v=0.04), dict(outputs=[1, 2]), dict(post_samples=ba.GUARD),
                       dict(wiring_confirmed=False), dict(deadline_s=11.0)):
            fake = fake_board()
            rc, _, records, _ = self.run_fake(fake, change)
            self.assertEqual(rc, ba.EXIT_REFUSED, change)
            self.assertFalse(any(fake.ever_enabled), change)
            self.assertEqual(records, [])

    def test_errors_stop_transmission_and_confirm_outputs_off(self):
        for options in (dict(clip=True), dict(trigger_fires=False), dict(finite=False),
                        dict(trig_ptr_offset_ch2=2), dict(written_extra=-12), {}):
            rc, meta, records, _ = self.run_fake(fake_board(**options), fail=not options)
            self.assertNotEqual(rc, 0, options)
            self.assertTrue(meta["outputs_off_confirmed"], options)
            self.assertFalse(records, options)


def in_process_exchange(board):
    """Stand-in for the SSH stream: the same agent job, run in this process against the fake board."""
    def exchange(runner, payload, count, on_record, budget_s):
        job, arrays = ba.unpack(payload)
        env = board.env()
        env.record_sink = lambda i, t, trig, written, data: on_record(i, t, tuple(trig), tuple(written), data)
        rc, meta, _ = ba.run_job(job, arrays, env)
        if meta.get("status") != "OK" or meta.get("outputs_off_confirmed") is not True:
            raise RuntimeError(f"Board {meta.get('status')}: {meta.get('error')}")
        return meta
    return exchange


class TrackHostTests(unittest.TestCase):
    def setUp(self):
        self.sessions = []

        @contextmanager
        def session(check_cmd, lock, owner, **kw):
            self.sessions.append(owner)
            yield

        patcher = mock.patch.object(bt, "board_session", session)
        patcher.start()
        self.addCleanup(patcher.stop)

    def transport(self, fake):
        board = Board(fake)
        self.addCleanup(board.tmp.cleanup)
        transport = bt.RedPitayaTransport(InProcessRunner(board.env()), wiring_confirmed=True,
                                          allow_board_code=True, approved_vmax=0.05, board=TEST_BOARD)
        patcher = mock.patch.object(ct, "exchange", in_process_exchange(board))
        patcher.start()
        self.addCleanup(patcher.stop)
        return transport

    def test_frames_have_the_board_frame_shape_and_save_like_one(self):
        fake = fake_board(status={"rp_GenSetLoadMode": 24, "rp_GenGetLoadMode": 24})
        transport, seen, results, status = self.transport(fake), [], [], {}
        ct.track_frames(transport, TEMPLATE, 1, 6, 0.125, "owner", status, results,
                        lambda i, frame: seen.append((i, list(fake.enabled))))
        self.assertEqual(seen, [(i, [False, False]) for i in range(6)])
        self.assertEqual(len(self.sessions), 1)
        frame = results[0]
        self.assertEqual(frame["reference"], "IN2")
        self.assertEqual(frame["decimation"], 1)
        self.assertTrue(frame["finite_burst_complete"])
        self.assertTrue(frame["evidence"]["same_trigger"])
        self.assertFalse(frame["clipped"])
        self.assertAlmostEqual(frame["amplitude_v"], 0.025)
        self.assertEqual(frame["records"]["in1_codes"].shape, (RECORD,))
        times = [r["elapsed_s"] for r in results]  # real clock here; pacing is tested on the agent
        self.assertEqual(times[0], 0.0)
        self.assertTrue(all(b > a for a, b in zip(times, times[1:])))
        self.assertTrue(status["outputs_off_confirmed"])
        self.assertEqual([e["mode"] for e in status["board_log"]], ["check", "track", "off"])
        self.assertEqual(status["track"]["streamed"], 6)
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            status.update(status="COMPLETE", decimation=1)
            cli.save_coil_frames(folder, TEMPLATE, results, status)
            (folder / "status.json").write_text(cli.json_text(status))
            self.assertEqual(nems.load_run(folder).rx.shape, (6, RECORD))

    def test_bad_plans_are_refused_before_the_lock(self):
        transport = self.transport(fake_board())
        for args in ((16, 4, 0.125), (1, 0, 0.125), (1, ba.TRACK_MAX + 1, 0.125), (1, 4, 0.05), (1, 200, 0.2)):
            with self.subTest(args), self.assertRaises(ValueError):
                ct.track_frames(transport, TEMPLATE, *args, "owner", {}, [])
        self.assertEqual(self.sessions, [])

    def test_a_board_error_keeps_earlier_frames_and_checks_outputs(self):
        fake = fake_board(status={"rp_GenSetLoadMode": 24, "rp_GenGetLoadMode": 24})
        transport, results, status = self.transport(fake), [], {}

        def on_frame(i, frame):
            if i == 1:
                fake.clip = True  # the third frame clips on the board

        with self.assertRaisesRegex(RuntimeError, "Board"):
            ct.track_frames(transport, TEMPLATE, 1, 6, 0.125, "owner", status, results, on_frame)
        self.assertEqual(len(results), 2)
        self.assertTrue(status["outputs_off_confirmed"])
        self.assertEqual([e["mode"] for e in status["board_log"]][-1], "off")
        self.assertEqual(fake.enabled, [False, False])

    def test_binary_stream_from_agent_to_host(self):
        runner = bt.SshRunner(host="fake", known_hosts="unused", ssh_timeout_s=20)
        bootstrap = bt.BOOTSTRAP.replace(
            "sys.exit(m.entry(d[i+1+n:]))",
            "from tests.test_board_agent import Board,FakeBoard;"
            "b=Board(FakeBoard(source=(0,0)));e=b.env();e.record_sink=m.send_record;"
            "rc,reply=m.execute(d[i+1+n:],e);sys.stdout.buffer.write(reply);sys.exit(rc)")
        records = []
        with mock.patch.object(runner, "command", return_value=([sys.executable, "-c", bootstrap], os.environ)):
            meta = ct.exchange(runner, ct.request(TEST_BOARD, TEMPLATE, 3, 0.05, 1, 0.125), 3,
                               lambda i, t, trig, written, data: records.append((i, trig, written, data.shape)),
                               20.0)
        self.assertEqual([r[0] for r in records], [0, 1, 2])
        self.assertEqual(records[-1][3], (2, RECORD))
        self.assertEqual(records[0][1][0], records[0][1][1])
        self.assertEqual(meta["streamed"], 3)
        self.assertTrue(meta["outputs_off_confirmed"])
        self.assertEqual((runner.kill_after_s, runner.ssh_timeout_s), (30, 20))  # limits restored


if __name__ == "__main__":
    unittest.main()


class TrackCliTests(unittest.TestCase):
    """``board frame --track``: the same command and saved record, one SSH job for the run."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)
        fake = fake_board(status={"rp_GenSetLoadMode": 24, "rp_GenGetLoadMode": 24})
        board = Board(fake)
        self.addCleanup(board.tmp.cleanup)
        self.fake, self.sessions = fake, []

        @contextmanager
        def session(check_cmd, lock, owner, **kw):
            self.sessions.append(owner)
            yield

        for patcher in (mock.patch.object(bt, "load_board", return_value=dict(
                            BOARD_A_IP="192.0.2.10", BOARD_A_HOSTNAME=TEST_BOARD["host"],
                            BOARD_A_MAC=TEST_BOARD["mac"], BOARD_A_KNOWN_HOSTS="/kh")),
                        mock.patch.object(bt, "SshRunner", return_value=InProcessRunner(board.env())),
                        mock.patch.object(bt, "board_session", session),
                        mock.patch.object(ct, "exchange", in_process_exchange(board))):
            patcher.start()
            self.addCleanup(patcher.stop)

    def status(self):
        import json
        folder = max(self.out.iterdir(), key=lambda p: p.stat().st_mtime)
        return folder, json.loads((folder / "status.json").read_text())

    def test_track_run_saves_a_regular_frame_record(self):
        code = cli.main(["board", "frame", "--allow-board-code", "--coil-wiring", "--vmax", "0.05", "--rf",
                         "--repeat", "6", "--track", "--period", "0.125", "--out", str(self.out)])
        self.assertEqual(code, 0)
        folder, status = self.status()
        self.assertEqual(status["status"], "COMPLETE")
        self.assertEqual([e["mode"] for e in status["board_log"]], ["check", "track", "off"])
        self.assertTrue(status["outputs_off_confirmed"])
        self.assertEqual(status["track"]["streamed"], 6)
        self.assertEqual(status["period_s"], 0.125)
        self.assertEqual(len(status["frame_times_s"]), 6)
        self.assertEqual(status["decimation"], 1)
        self.assertEqual(nems.load_run(folder).rx.shape, (6, RECORD))
        self.assertEqual(self.fake.enabled, [False, False])
        self.assertEqual(len(self.sessions), 1)

    def test_track_limits_are_checked_before_any_contact(self):
        for extra in (["--repeat", "241"], ["--period", "0.05"], ["--repeat", "200", "--period", "0.2"]):
            with self.subTest(extra):
                code = cli.main(["board", "frame", "--allow-board-code", "--coil-wiring", "--vmax", "0.05",
                                 "--track", *extra, "--out", str(self.out)])
                self.assertEqual(code, 2)
                _, status = self.status()
                self.assertEqual(status["status"], "BLOCKED")
                self.assertFalse(status["device_access_attempted"])
        self.assertEqual(self.sessions, [])
        self.assertFalse(any(self.fake.ever_enabled))

    def test_period_without_track_is_refused(self):
        code = cli.main(["board", "frame", "--allow-board-code", "--coil-wiring", "--vmax", "0.05",
                         "--period", "0.2", "--out", str(self.out)])
        self.assertEqual(code, 2)
        self.assertEqual(self.sessions, [])


class MiddleBandTests(unittest.TestCase):
    """Decimation 32 (0.156-1.406 MHz) and 8 (0.625-5.625 MHz) close the gap between 256 and 1."""

    def run_agent(self, decimation, changes=None):
        fake = fake_board()
        board = Board(fake)
        self.addCleanup(board.tmp.cleanup)
        env = board.env()
        records = []
        env.record_sink = lambda i, t, trig, written, data: records.append(data.shape)
        job, arrays = ba.unpack(ct.request(TEST_BOARD, TEMPLATE, 3, 0.05, decimation, 0.125))
        job.update(changes or {})
        rc, meta, _ = ba.run_job(job, arrays, env)
        self.assertEqual(fake.enabled, [False, False])
        return rc, meta, records, fake

    def test_middle_bands_record_full_frames(self):
        for decimation in (32, 8):
            with self.subTest(decimation=decimation):
                rc, meta, records, fake = self.run_agent(decimation)
                self.assertEqual(rc, 0, meta)
                self.assertEqual(records, [(2, RECORD)] * 3)
                self.assertEqual((meta["decimation"], fake.acq["dec"]), (decimation, decimation))
                self.assertTrue(meta["outputs_off_confirmed"])

    def test_every_band_below_256_radiates_and_needs_rf_approval(self):
        for decimation in (32, 8, 1):
            with self.subTest(decimation=decimation):
                rc, _, records, fake = self.run_agent(decimation, dict(allow_rf=False))
                self.assertEqual(rc, ba.EXIT_REFUSED)
                self.assertFalse(any(fake.ever_enabled))
        rc, meta, _, _ = self.run_agent(256, dict(allow_rf=False))
        self.assertEqual(rc, 0, meta)

    def test_other_decimations_are_refused(self):
        for decimation in (2, 4, 16, 64, 128, 512):
            with self.subTest(decimation=decimation):
                with self.assertRaises(ValueError):
                    ct.request(TEST_BOARD, TEMPLATE, 3, 0.05, decimation, 0.125)
                rc, _, _, fake = self.run_agent(8, dict(decimation=decimation))
                self.assertEqual(rc, ba.EXIT_REFUSED)
                self.assertFalse(any(fake.ever_enabled))

    def test_the_bands_join_without_a_gap(self):
        edges = sorted((19531.25 * 256 / d, 175781.25 * 256 / d) for d in ct.DECIMATIONS)
        self.assertEqual(edges[0][0], 19531.25)
        self.assertEqual(edges[-1][1], 45e6)
        for (_, hi), (lo, _) in zip(edges, edges[1:]):
            self.assertLess(lo, hi)


class MiddleBandCliTests(TrackCliTests):
    def test_cli_middle_band_needs_rf_and_saves_the_band(self):
        code = cli.main(["board", "frame", "--allow-board-code", "--coil-wiring", "--vmax", "0.05", "--rf",
                         "--decimation", "8", "--track", "--repeat", "4", "--out", str(self.out)])
        self.assertEqual(code, 0)
        folder, status = self.status()
        self.assertEqual((status["status"], status["decimation"]), ("COMPLETE", 8))
        self.assertEqual(status["band_hz"], [625000.0, 5625000.0])
        self.assertTrue(status["radiates"])
        self.assertEqual(nems.load_run(folder).decimation, 8)

    def test_cli_refuses_a_radiating_band_without_rf_and_rf_at_256(self):
        for extra in (["--decimation", "8"], ["--decimation", "32"], ["--rf", "--decimation", "256"],
                      ["--rf", "--decimation", "16"]):
            with self.subTest(extra):
                code = cli.main(["board", "frame", "--allow-board-code", "--coil-wiring", "--vmax", "0.05",
                                 "--track", *extra, "--out", str(self.out)])
                self.assertEqual(code, 2)
                _, status = self.status()
                self.assertFalse(status["device_access_attempted"])
        self.assertEqual(self.sessions, [])


class HighLevelTests(unittest.TestCase):
    """Owner exception 2026-12-19: up to 0.30 V setting in track mode, every band, with a 0.8 V input headroom stop."""

    def run_agent(self, decimation, amplitude, changes=None, gain=(0.75, 0.88)):
        # load mode not readable, as on Board A (RP_NOTS 24)
        fake = FakeBoard(source=(0, 0), gain=gain, status={"rp_GenSetLoadMode": 24, "rp_GenGetLoadMode": 24})
        board = Board(fake)
        self.addCleanup(board.tmp.cleanup)
        env = board.env()
        records = []
        env.record_sink = lambda i, t, trig, written, data: records.append(data)
        job, arrays = ba.unpack(ct.request(TEST_BOARD, TEMPLATE, 3, amplitude, decimation, 0.125, high_level=True))
        job.update(changes or {})
        rc, meta, _ = ba.run_job(job, arrays, env)
        self.assertEqual(fake.enabled, [False, False])
        return rc, meta, records, fake

    def test_high_level_plays_the_approved_setting_in_every_band(self):
        for decimation in (256, 32, 8, 1):
            with self.subTest(decimation=decimation):
                rc, meta, records, _ = self.run_agent(decimation, 0.30)
                self.assertEqual(rc, 0, meta)
                self.assertEqual(len(records), 3)
                self.assertAlmostEqual(meta["readback"]["ch1"]["amp_v"], 0.30)
                self.assertAlmostEqual(meta["worst_case_dac_peak_v"], 0.60)

    def test_high_level_needs_the_explicit_flag_and_stays_capped(self):
        for changes, amplitude in ((dict(allow_high_level=False), 0.30), ({}, 0.31),
                                   (dict(approved_vmax=0.2), 0.30), (dict(allow_track=False), 0.30)):
            with self.subTest(changes=changes, amplitude=amplitude):
                if amplitude > ba.HIGH_PEAK_V:
                    with self.assertRaises(ValueError):
                        ct.request(TEST_BOARD, TEMPLATE, 3, amplitude, 256, 0.125, high_level=True)
                    job, arrays = ba.unpack(ct.request(TEST_BOARD, TEMPLATE, 3, 0.30, 256, 0.125, high_level=True))
                    job.update(amplitude_v=amplitude, approved_vmax=amplitude)
                    fake = FakeBoard(source=(0, 0))
                    board = Board(fake)
                    self.addCleanup(board.tmp.cleanup)
                    env = board.env()
                    env.record_sink = lambda *a: None
                    rc, _, _ = ba.run_job(job, arrays, env)
                else:
                    rc, _, _, fake = self.run_agent(256, amplitude, changes)
                self.assertEqual(rc, ba.EXIT_REFUSED)
                self.assertFalse(any(fake.ever_enabled))

    def test_frame_mode_keeps_the_old_cap(self):
        fake = FakeBoard(source=(0, 0))
        board = Board(fake)
        self.addCleanup(board.tmp.cleanup)
        job, arrays = ba.unpack(ct.request(TEST_BOARD, TEMPLATE, 3, 0.30, 256, 0.125, high_level=True))
        job.update(mode="frame")
        rc, _, _ = ba.run_job(job, arrays, board.env())
        self.assertEqual(rc, ba.EXIT_REFUSED)
        self.assertFalse(any(fake.ever_enabled))

    def test_an_input_above_the_headroom_stops_before_the_frame_leaves_the_board(self):
        rc, meta, records, fake = self.run_agent(256, 0.30, gain=(3.0, 0.88))  # IN1 near 0.9 V peak
        self.assertNotEqual(rc, 0)
        self.assertIn("headroom", meta["error"])
        self.assertEqual(records, [])
        self.assertTrue(meta["outputs_off_confirmed"])

    def test_without_high_level_the_host_keeps_the_low_cap(self):
        with self.assertRaises(ValueError):
            ct.request(TEST_BOARD, TEMPLATE, 3, 0.30, 256, 0.125)
        job, _ = ba.unpack(ct.request(TEST_BOARD, TEMPLATE, 3, 0.05, 256, 0.125))
        self.assertEqual((job["amplitude_v"], job.get("allow_high_level", False)), (0.025, False))
        job, _ = ba.unpack(ct.request(TEST_BOARD, TEMPLATE, 3, 0.30, 1, 0.125, high_level=True))
        self.assertEqual((job["amplitude_v"], job["allow_high_level"], job["allow_rf"]), (0.30, True, True))
        with self.assertRaises(ValueError):
            bt.RedPitayaTransport(InProcessRunner(None), wiring_confirmed=True, allow_board_code=True,
                                  approved_vmax=0.30, board=TEST_BOARD)


    def test_the_one_job_per_frame_path_refuses_the_high_level(self):
        board = Board(FakeBoard(source=(0, 0)))
        self.addCleanup(board.tmp.cleanup)
        transport = bt.RedPitayaTransport(InProcessRunner(board.env()), wiring_confirmed=True, allow_board_code=True,
                                          approved_vmax=0.30, board=TEST_BOARD, high_level=True)
        self.assertTrue(transport.verify_capabilities()["ok"])
        with self.assertRaisesRegex(RuntimeError, "track mode only"):
            transport.capture_coil_frame(TEMPLATE)
        self.assertFalse(any(board.fake.ever_enabled))


class HighLevelCliTests(TrackCliTests):
    def test_cli_high_level_track_run(self):
        code = cli.main(["board", "frame", "--allow-board-code", "--coil-wiring", "--vmax", "0.30", "--high-level",
                         "--track", "--repeat", "4", "--out", str(self.out)])
        self.assertEqual(code, 0)
        _, status = self.status()
        self.assertEqual(status["status"], "COMPLETE")
        self.assertTrue(status["high_level"])
        self.assertAlmostEqual(status["coil_frames"][0]["amplitude_v"], 0.30)
        self.assertAlmostEqual(status["coil_frames"][0]["worst_case_dac_peak_v"], 0.60)

    def test_cli_high_level_needs_track_and_the_flag(self):
        for extra in (["--vmax", "0.30"], ["--vmax", "0.30", "--track"], ["--vmax", "0.30", "--high-level"],
                      ["--vmax", "0.31", "--high-level", "--track"]):
            with self.subTest(extra):
                code = cli.main(["board", "frame", "--allow-board-code", "--coil-wiring", *extra,
                                 "--out", str(self.out)])
                self.assertEqual(code, 2)
                _, status = self.status()
                self.assertFalse(status["device_access_attempted"])
        self.assertEqual(self.sessions, [])


class HighLevelBenchFixTests(unittest.TestCase):
    """Found by the empty-coil ramp on Board A, 2026-12-19 10:07-10:10 UTC."""

    def test_a_float32_readback_of_the_setting_is_accepted(self):
        fake = FakeBoard(source=(0, 0), gain=(0.75, 0.88))
        rp = fake.module()
        ok = ba.generator_readback  # the board reads back 0.30000001192092896 for a 0.30 V setting
        fake.gen[0]["amp"] = fake.gen[1]["amp"] = 0.30
        problems = [p for p in ok(rp, 0.30, cap=ba.HIGH_PEAK_V)[1] if "amplitude" in p]
        self.assertEqual(problems, [])
        fake.gen[0]["amp"] = fake.gen[1]["amp"] = float(np.float32(0.30))
        problems = [p for p in ok(rp, 0.30, cap=ba.HIGH_PEAK_V)[1] if "amplitude" in p]
        self.assertEqual(problems, [])
        fake.gen[0]["amp"] = 0.3001
        problems = [p for p in ok(rp, 0.30, cap=ba.HIGH_PEAK_V)[1] if "amplitude" in p]
        self.assertEqual(len(problems), 1)

    def test_the_headroom_stop_names_the_channel_the_peak_and_the_part_of_the_record(self):
        rc, meta, records, _ = HighLevelTests.run_agent(self, 256, 0.30, gain=(3.0, 0.88))
        self.assertNotEqual(rc, 0)
        self.assertRegex(meta["error"], r"IN1 \d+ codes in the (guard|frame|TX-off window)")


class StaleTailTests(unittest.TestCase):
    """The final sample of a record is not data (stale ring value); the board-side stops must ignore it."""

    def run_with_stale_tail(self, value, high_level):
        original = ba.read_record

        def stale(rp, ch, start, ring, post):
            record = original(rp, ch, start, ring, post)
            record[-1] = value
            return record

        fake = FakeBoard(source=(0, 0), gain=(0.75, 0.88), status={"rp_GenSetLoadMode": 24, "rp_GenGetLoadMode": 24})
        board = Board(fake)
        self.addCleanup(board.tmp.cleanup)
        env = board.env()
        env.record_sink = lambda *a: None
        vmax = 0.30 if high_level else 0.05
        job, arrays = ba.unpack(ct.request(TEST_BOARD, TEMPLATE, 2, vmax, 256, 0.125, high_level=high_level))
        with mock.patch.object(ba, "read_record", stale):
            return ba.run_job(job, arrays, env)

    def test_a_large_stale_final_sample_does_not_stop_a_frame(self):
        for high_level, value in ((True, 7000), (False, 8191)):
            with self.subTest(high_level=high_level):
                rc, meta, _ = self.run_with_stale_tail(value, high_level)
                self.assertEqual(rc, 0, meta.get("error"))
