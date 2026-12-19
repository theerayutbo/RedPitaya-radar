import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path
from typing import Any, cast

import numpy as np

from radar_phase2 import board_agent as ba
from radar_phase2 import board_transport as bt
from radar_phase2.core import Scene, synthesize
from radar_phase2.hardware import run_hil
from tests.fake_rp import FakeBoard
from tests.test_board_agent import OTHER_BOARD, TEST_BOARD, Board

G, F = ba.GUARD, ba.FRAME
ROOT = Path(__file__).resolve().parents[1]


def chirp() -> np.ndarray:
    """A 512-sample periodic upchirp like the wired reference (repeats every chirp)."""
    n = np.arange(F) % 512
    return 0.8 * np.cos(2 * np.pi * (0.04 * n + 0.5 * (0.32 / 512) * n**2))


def waveforms():
    waves = synthesize(Scene.parse({}))
    return waves["out1"], waves["out2"], waves["leak_only"]


def record(template, *, shift=0, finite=True, gain=200.0, noise=2.0, dc=-40, seed=1):
    rng = np.random.default_rng(seed)
    k = np.arange(F + 2 * G) - G - shift
    inside = (k >= 0) & ((k < F) if finite else True)
    x = dc + noise * rng.standard_normal(k.size)
    x[inside] += gain * template[np.mod(k[inside], F)]
    return np.round(x).astype(np.int16)


def good_meta(**over):
    meta = dict(status="OK", trigger_source_ok=True, trigger_pointer=[100, 100],
                written_after_trigger=[F + G, F + G], deadline_armed=True, readback_ok=True,
                filled=True, outputs_off_confirmed=True)
    meta.update(over)
    return meta


class EvaluateCaptureTests(unittest.TestCase):
    def evaluate(self, meta=None, **kw):
        t = chirp()
        return bt.evaluate_capture(meta or good_meta(), (record(t, **kw), record(t, **kw)), (t, t),
                                   amplitude_v=0.05)

    def test_level_is_measured_against_the_programmed_amplitude(self):
        result = self.evaluate()
        self.assertAlmostEqual(result["evidence"]["ch1"]["gain"], 200 / 8192 / 0.05, places=2)
        self.assertTrue(result["level_ok"])
        for gain in (400.0, 60.0):  # unterminated input or 50 ohm mode / a lost cable
            with self.subTest(gain):
                self.assertFalse(self.evaluate(gain=gain)["level_ok"])

    def test_swapped_or_duplicated_channels_are_detected(self):
        ref, echo, _ = (w.reshape(-1) for w in waveforms())
        ref, echo = ref / np.max(np.abs(ref)), echo / np.max(np.abs(echo))
        good = bt.evaluate_capture(good_meta(), (record(ref), record(echo)), (ref, echo), amplitude_v=0.05)
        self.assertTrue(good["channel_identity_ok"])
        for codes in ((record(ref), record(ref)), (record(echo), record(ref)), (record(echo), record(echo))):
            result = bt.evaluate_capture(good_meta(), codes, (ref, echo), amplitude_v=0.05)
            self.assertFalse(result["channel_identity_ok"])
        same = bt.evaluate_capture(good_meta(), (record(ref), record(ref)), (ref, ref), amplitude_v=0.05)
        self.assertIsNone(same["channel_identity_ok"])

    def test_long_post_window_is_read_from_the_record_length(self):
        t = chirp()
        long = np.concatenate([record(t), np.round(-40 + 2 * np.random.default_rng(3).standard_normal(F - G)).astype(np.int16)])
        result = bt.evaluate_capture(good_meta(written_after_trigger=[2 * F, 2 * F], post_samples=F),
                                     (long, long), (t, t), amplitude_v=0.05)
        self.assertTrue(result["finite_burst_complete"])
        self.assertEqual(result["dropped_samples"], 0)
        self.assertEqual(result["evidence"]["post_samples"], F)

    def test_samples_the_dma_never_wrote_are_not_judged(self):
        """Board A sometimes writes one count short; the stale ring value after it is not a signal."""
        t = chirp()
        noise = np.random.default_rng(3).standard_normal(F - G)
        tail = np.concatenate([record(t), np.round(-40 + 2 * noise).astype(np.int16)])
        stale = tail.copy()
        stale[-1] = 900  # left over in the ring from an earlier capture
        short = good_meta(written_after_trigger=[2 * F - 1, 2 * F - 1], post_samples=F)
        result = bt.evaluate_capture(short, (stale, stale), (t, t), amplitude_v=0.05)
        self.assertTrue(result["finite_burst_complete"])
        self.assertEqual(result["dropped_samples"], 2)
        # The final sample is not judged even when the count is full: measured on Board A at dec 32 and 8
        # (3 of 40 frames, written counts 32768-32770, last IN2 sample -848..915 codes in a quiet window).
        written = good_meta(written_after_trigger=[2 * F, 2 * F], post_samples=F)
        self.assertTrue(bt.evaluate_capture(written, (stale, stale), (t, t), amplitude_v=0.05)["finite_burst_complete"])
        earlier = tail.copy()
        earlier[-3] = 900  # an outlier before the final sample, inside the written window, still counts
        self.assertFalse(bt.evaluate_capture(written, (earlier, earlier), (t, t), amplitude_v=0.05)["finite_burst_complete"])
        late = tail.copy()
        late[-200:] = np.round(-40 + 300 * np.sin(np.arange(200))).astype(np.int16)  # real signal after the burst
        self.assertFalse(bt.evaluate_capture(short, (late, late), (t, t), amplitude_v=0.05)["finite_burst_complete"])

    def test_good_record_earns_every_attestation_from_the_data(self):
        result = self.evaluate()
        for key in ("frame_origin_verified", "common_adc_dac_trigger", "board_timeout_armed",
                    "finite_burst_complete"):
            self.assertIs(result[key], True, key)
        self.assertIs(result["clipped"], False)
        self.assertEqual(result["dropped_samples"], 0)
        self.assertEqual(result["ch1"].shape, (F,))
        self.assertEqual(result["evidence"]["ch1"]["origin_lag"], 0)
        self.assertAlmostEqual(float(np.median(result["ch1"])) * 8192, 0.0, delta=3)

    def test_a_whole_chirp_early_or_late_is_not_a_frame_origin(self):
        for shift in (-512, 512):
            with self.subTest(shift):
                result = self.evaluate(shift=shift)
                self.assertFalse(result["frame_origin_verified"])
                self.assertFalse(result["common_adc_dac_trigger"])

    def test_a_few_samples_of_offset_is_reported_and_rejected(self):
        result = self.evaluate(shift=3)
        self.assertEqual(result["evidence"]["ch1"]["origin_lag"], 3)
        self.assertFalse(result["frame_origin_verified"])

    def test_signal_after_the_frame_means_the_burst_was_not_finite(self):
        self.assertFalse(self.evaluate(finite=False)["finite_burst_complete"])

    def test_clipping_and_sample_count_come_from_the_record(self):
        t = chirp()
        clipped = record(t)
        clipped[G + 10] = 8191
        result = bt.evaluate_capture(good_meta(), (clipped, record(t)), (t, t), amplitude_v=0.05)
        self.assertTrue(result["clipped"])
        result = self.evaluate(good_meta(written_after_trigger=[F + G, F + G + 5]))
        self.assertEqual(result["dropped_samples"], 5)
        result = self.evaluate(good_meta(written_after_trigger=None))
        self.assertIsNone(result["dropped_samples"])

    def test_board_side_facts_are_required_for_trigger_and_timeout(self):
        self.assertFalse(self.evaluate(good_meta(trigger_pointer=[100, 101]))["common_adc_dac_trigger"])
        self.assertFalse(self.evaluate(good_meta(trigger_source_ok=False))["common_adc_dac_trigger"])
        self.assertFalse(self.evaluate(good_meta(deadline_armed=False))["board_timeout_armed"])
        self.assertFalse(self.evaluate(good_meta(readback_ok=False))["board_timeout_armed"])
        self.assertFalse(self.evaluate(good_meta(filled=False))["finite_burst_complete"])

    def test_wrong_record_length_is_an_error(self):
        t = chirp()
        with self.assertRaises(ValueError):
            bt.evaluate_capture(good_meta(), (record(t)[:-1], record(t)), (t, t), amplitude_v=0.05)


class TransportCase(unittest.TestCase):
    def board(self, fake=None, **kw):
        board = Board(fake or FakeBoard(), **kw)
        self.addCleanup(board.tmp.cleanup)
        return board

    def transport(self, board, *, verify=True, runner=None, **kw):
        options: dict[str, Any] = dict(wiring_confirmed=True, allow_board_code=True, approved_vmax=0.05,
                                       board=dict(TEST_BOARD))
        options.update(kw)
        env = board.env()
        transport = bt.RedPitayaTransport(runner or (lambda payload: ba.execute(payload, env)), **options)
        if verify:
            self.assertTrue(transport.verify_capabilities()["ok"])
        return transport


class RedPitayaTransportTests(TransportCase):
    def test_wired_loopback_through_run_hil_uses_measured_records(self):
        board = self.board()
        transport = self.transport(board)
        arrays, metrics = run_hil(*waveforms(), enable=True, wiring_confirmed=True, transport=transport)
        self.assertEqual(metrics["mode"], "WIRED LOOPBACK WITH SYNTHETIC ECHO")
        self.assertTrue(metrics["device_access_attempted"])
        self.assertEqual(metrics["captures"], ["calibration", "background", "full"])
        self.assertTrue(metrics["outputs_off_confirmed"])
        self.assertEqual(set(metrics["capture_evidence"]), {"calibration", "background", "full"})
        self.assertEqual(arrays["in1"].shape, (32, 512))
        corr = np.corrcoef(arrays["in2"].ravel(), waveforms()[1].ravel())[0, 1]
        self.assertGreater(corr, 0.99)
        self.assertFalse(transport.outputs_enabled)
        self.assertEqual(board.fake.enabled, [False, False])

    def test_calibration_frame_uses_a_long_post_window(self):
        board = self.board()
        transport = self.transport(board)
        _, metrics = run_hil(*waveforms(), enable=True, wiring_confirmed=True, transport=transport)
        posts = {k: v["post_samples"] for k, v in metrics["capture_evidence"].items()}
        self.assertEqual(posts, {"calibration": F, "background": G, "full": G})

    def test_wrong_loopback_level_stops_after_calibration(self):
        for gain in ((1.0, 1.0), (0.1, 0.1)):
            with self.subTest(gain):
                fake = FakeBoard(gain=gain)
                transport = self.transport(self.board(fake))
                with self.assertRaisesRegex(RuntimeError, "loopback gain"):
                    run_hil(*waveforms(), enable=True, wiring_confirmed=True, transport=transport)
                self.assertEqual([e["label"] for e in transport.log if e["mode"] == "frame"], ["calibration"])
                self.assertEqual(fake.enabled, [False, False])

    def test_lower_approval_scales_the_output_instead_of_failing(self):
        board = self.board()
        env = board.env()
        sent = []

        def runner(payload):
            job, _ = ba.unpack(payload)
            sent.append(job.get("amplitude_v"))
            return ba.execute(payload, env)

        transport = self.transport(board, runner=runner, approved_vmax=0.03)
        arrays, _ = run_hil(*waveforms(), enable=True, wiring_confirmed=True, transport=transport)
        self.assertEqual([a for a in sent if a is not None], [0.03, 0.03, 0.03])
        self.assertEqual(arrays["in1"].shape, (32, 512))

    def test_off_step_waits_for_a_board_agent_that_still_holds_the_lock(self):
        board = self.board()
        env = board.env()
        refusals = [2]

        def runner(payload):
            job, _ = ba.unpack(payload)
            if job["mode"] == "off" and refusals[0]:
                refusals[0] -= 1
                return ba.EXIT_REFUSED, ba.pack({"status": "REFUSED", "exit": 2,
                                                 "error": "board lock prism-r.lock is held elsewhere"}, {})
            return ba.execute(payload, env)

        transport = self.transport(board, runner=runner, sleep=lambda s: None)
        transport.frames_sent = 1
        transport.outputs_enabled = True
        transport.outputs_off()
        self.assertFalse(transport.outputs_enabled)
        self.assertEqual([e["status"] for e in transport.log if e["mode"] == "off"], ["REFUSED", "REFUSED", "OK"])

    def test_lost_reply_keeps_the_ssh_error_text(self):
        board = self.board()
        env = board.env()

        class Runner:
            last_stderr = b"Host key verification failed.\n"

            def __call__(self, payload):
                job, _ = ba.unpack(payload)
                return ba.execute(payload, env) if job["mode"] == "check" else (255, b"")

        transport = self.transport(board, runner=Runner())
        with self.assertRaises(RuntimeError):
            run_hil(*waveforms(), enable=True, wiring_confirmed=True, transport=transport)
        self.assertIn("Host key verification failed", transport.log[1]["error"])

    def test_run_hil_refuses_a_board_transport_that_was_not_checked(self):
        transport = self.transport(self.board(), verify=False)
        with self.assertRaisesRegex(RuntimeError, "real HIL remains blocked"):
            run_hil(*waveforms(), enable=True, wiring_confirmed=True, transport=transport)
        self.assertEqual(transport.capture_labels, [])

    def test_run_hil_checks_the_capability_flag_itself(self):
        calls = []

        class ClaimsToBeReal:
            real_board = True
            outputs_enabled = False

            def __init__(self, verified):
                self.capabilities_verified = verified

            def capture_finite_frame(self, *args, **kwargs):
                calls.append(kwargs.get("label"))
                raise AssertionError("run_hil must refuse before any capture")

            def outputs_off(self):
                pass

        for verified in (False, "yes", 1, None):
            with self.subTest(verified), self.assertRaisesRegex(RuntimeError, "real HIL remains blocked"):
                run_hil(*waveforms(), enable=True, wiring_confirmed=True,
                        transport=ClaimsToBeReal(verified))
        self.assertEqual(calls, [])

    def test_capability_check_fails_closed(self):
        cases = {
            "missing API": self.board(FakeBoard(missing=("rp_AcqAxiGetWritePointerAtTrig",))),
            "scpi running": self.board(scpi="active"),
            "other board": self.board(mac=OTHER_BOARD["mac"]),
        }
        for name, board in cases.items():
            with self.subTest(name):
                transport = self.transport(board, verify=False)
                report = transport.verify_capabilities()
                self.assertFalse(report["ok"])
                self.assertFalse(transport.capabilities_verified)
                with self.assertRaisesRegex(RuntimeError, "real HIL remains blocked"):
                    run_hil(*waveforms(), enable=True, wiring_confirmed=True, transport=transport)

    def test_operator_gates_are_required_to_build_a_transport(self):
        board = self.board()
        for kw in (dict(allow_board_code=False), dict(wiring_confirmed=False),
                   dict(approved_vmax=0.06), dict(approved_vmax=0.0), dict(approved_vmax=None)):
            with self.subTest(kw), self.assertRaises((RuntimeError, ValueError)):
                self.transport(board, verify=False, **kw)

    def test_unproven_frame_origin_is_rejected_and_outputs_are_off(self):
        fake = FakeBoard(origin_shift=3)
        transport = self.transport(self.board(fake))
        with self.assertRaisesRegex(RuntimeError, "frame origin"):
            run_hil(*waveforms(), enable=True, wiring_confirmed=True, transport=transport)
        self.assertFalse(transport.outputs_enabled)
        self.assertEqual(fake.enabled, [False, False])

    def test_a_burst_that_keeps_playing_is_rejected(self):
        transport = self.transport(self.board(FakeBoard(finite=False)))
        with self.assertRaisesRegex(RuntimeError, "finite burst"):
            run_hil(*waveforms(), enable=True, wiring_confirmed=True, transport=transport)

    def test_board_timeout_propagates_and_outputs_are_off(self):
        fake = FakeBoard(trigger_fires=False)
        transport = self.transport(self.board(fake))
        with self.assertRaises(TimeoutError):
            run_hil(*waveforms(), enable=True, wiring_confirmed=True, transport=transport)
        self.assertFalse(transport.outputs_enabled)
        self.assertEqual(fake.enabled, [False, False])

    def test_stuck_output_stops_the_run_and_stays_unconfirmed(self):
        transport = self.transport(self.board(FakeBoard(stuck_on=True)))
        with self.assertRaisesRegex(RuntimeError, "Output shutdown unconfirmed"):
            run_hil(*waveforms(), enable=True, wiring_confirmed=True, transport=transport)
        self.assertEqual([entry["mode"] for entry in transport.log], ["check", "frame", "off"])
        self.assertEqual(transport.log[1]["status"], "STOP_UNCONFIRMED")
        self.assertFalse(transport.log[2]["outputs_off_confirmed"])
        self.assertTrue(transport.outputs_enabled)

    def test_disable_fault_recovered_by_reset_is_still_reported(self):
        transport = self.transport(self.board(FakeBoard(disable_works=False)))
        _, metrics = run_hil(*waveforms(), enable=True, wiring_confirmed=True, transport=transport)
        warnings = metrics["capture_evidence"]["calibration"]["board"]["warnings"]
        self.assertTrue(any("disable" in w for w in warnings))
        self.assertTrue(metrics["outputs_off_confirmed"])

    def test_host_interruption_still_runs_the_board_off_step(self):
        board = self.board()
        env = board.env()
        jobs = []

        def runner(payload):
            job, _ = ba.unpack(payload)
            jobs.append(job["mode"] if job["mode"] != "frame" else job["label"])
            if job.get("label") == "background":
                raise KeyboardInterrupt("operator pressed Ctrl-C")
            return ba.execute(payload, env)

        transport = self.transport(board, runner=runner)
        with self.assertRaises(KeyboardInterrupt):
            run_hil(*waveforms(), enable=True, wiring_confirmed=True, transport=transport)
        self.assertEqual(jobs, ["check", "calibration", "background", "off"])
        self.assertFalse(transport.outputs_enabled)

    def test_lost_board_reply_leaves_outputs_unconfirmed(self):
        board = self.board()
        env = board.env()

        def runner(payload):
            job, _ = ba.unpack(payload)
            if job["mode"] == "check":
                return ba.execute(payload, env)
            return 255, b""

        transport = self.transport(board, runner=runner)
        with self.assertRaisesRegex(RuntimeError, "Output shutdown unconfirmed"):
            run_hil(*waveforms(), enable=True, wiring_confirmed=True, transport=transport)

    def test_unsafe_capture_settings_are_rejected(self):
        transport = self.transport(self.board())
        v = waveforms()[0].reshape(-1) * 0.05
        with self.assertRaises(ValueError):
            transport.capture_finite_frame(v, v, label="calibration", decimation=256, timeout_s=0.5,
                                           table_rate_hz=ba.TABLE_RATE_HZ, burst_count=1,
                                           output_offset_v=0.0)
        with self.assertRaises(ValueError):
            transport.capture_finite_frame(v * 2, v, label="calibration", decimation=256,
                                           timeout_s=0.25, table_rate_hz=ba.TABLE_RATE_HZ,
                                           burst_count=1, output_offset_v=0.0)
        self.assertEqual(transport.capture_labels, [])


NOTS = {"rp_GenSetLoadMode": 24, "rp_GenGetLoadMode": 24}  # Board A, OS 3.00-57, measured 2026-12-18


def coil_board(**kw):
    """PRISM coil wiring of round C/D: OUT1 -> Y -> TX coil and IN2; IN1 = RX Donut; OUT2 open."""
    options: dict[str, Any] = dict(source=(0, 0), gain=(0.75, 0.88), status=NOTS)
    options.update(kw)
    return FakeBoard(**options)


def coil_template():
    return np.asarray(synthesize(Scene.parse({}))["out1"], dtype=float).reshape(-1)


class CoilFrameTests(TransportCase):
    def test_coil_frame_sends_out1_only_at_half_the_approval(self):
        board = self.board(coil_board())
        transport = self.transport(board)
        result = transport.capture_coil_frame(coil_template())
        transport.outputs_off()
        self.assertEqual(board.fake.ever_enabled, [True, False])
        self.assertEqual(board.fake.enabled, [False, False])
        self.assertFalse(transport.outputs_enabled)
        self.assertEqual([e["mode"] for e in transport.log], ["check", "frame", "off"])
        self.assertAlmostEqual(result["amplitude_v"], 0.025)
        self.assertAlmostEqual(result["worst_case_dac_peak_v"], 0.05)
        self.assertEqual(result["reference"], "IN2")
        for key in ("frame_origin_verified", "common_adc_dac_trigger", "finite_burst_complete",
                    "board_timeout_armed"):
            self.assertIs(result[key], True, key)
        self.assertEqual(result["dropped_samples"], 0)
        self.assertFalse(result["clipped"])
        self.assertEqual(result["evidence"]["post_samples"], F)
        # the fake keeps librp's 50 ohm default, so IN2 per volt of setting shows the doubling (0.88 x 2)
        self.assertAlmostEqual(result["reference_volts_per_setting_volt"], 1.76, delta=0.05)
        self.assertEqual(result["records"]["in1_codes"].size, G + 2 * F)
        self.assertGreater(result["evidence"]["ch1"]["body_std_codes"], 10 * result["evidence"]["ch1"]["pre_std_codes"])

    def test_realtime_coil_frame_plays_the_same_template_at_decimation_1(self):
        board = self.board(coil_board())
        transport = self.transport(board)
        result = transport.capture_coil_frame(coil_template(), decimation=1)
        transport.outputs_off()
        self.assertEqual(result["decimation"], 1)
        self.assertEqual(result["sample_rate_hz"], 125e6)
        self.assertEqual(result["evidence"]["board"]["decimation_readback"], 1)
        self.assertEqual(board.fake.ever_enabled, [True, False])
        self.assertIs(result["finite_burst_complete"], True)

    def test_coil_frame_decimation_is_checked_before_contact(self):
        board = self.board(coil_board())
        transport = self.transport(board)
        bads: tuple[Any, ...] = (2, 0, 1.0, 512)
        for bad in bads:
            with self.assertRaises(ValueError):
                transport.capture_coil_frame(coil_template(), decimation=cast(Any, bad))
        self.assertEqual(transport.frames_sent, 0)

    def test_every_job_names_the_configured_board(self):
        board = self.board(coil_board())
        env = board.env()
        sent = []

        def runner(payload):
            sent.append(ba.unpack(payload)[0])
            return ba.execute(payload, env)

        transport = self.transport(board, runner=runner)
        transport.capture_coil_frame(coil_template())
        transport.outputs_off()
        self.assertEqual([j["mode"] for j in sent], ["check", "frame", "off"])
        self.assertTrue(all(j["board"] == TEST_BOARD for j in sent))
        with self.assertRaises(ValueError):
            bt.RedPitayaTransport(runner, wiring_confirmed=True, allow_board_code=True, approved_vmax=0.05,
                                  board={"host": "rp-test-a"})

    def test_coil_frame_needs_the_capability_check_first(self):
        board = self.board(coil_board())
        transport = self.transport(board, verify=False)
        with self.assertRaisesRegex(RuntimeError, "capability"):
            transport.capture_coil_frame(coil_template())
        self.assertEqual(board.fake.ever_enabled, [False, False])

    def test_coil_frame_rejects_a_waveform_beyond_full_scale_before_contact(self):
        board = self.board(coil_board())
        transport = self.transport(board)
        for bad in (coil_template() * 1.5, coil_template()[:100], np.full(F, np.nan)):
            with self.assertRaises(ValueError):
                transport.capture_coil_frame(bad)
        self.assertEqual([e["mode"] for e in transport.log], ["check"])
        self.assertEqual(transport.frames_sent, 0)

    def test_coil_frame_reports_an_unproven_origin_instead_of_claiming_it(self):
        board = self.board(coil_board(origin_shift=3))
        transport = self.transport(board)
        result = transport.capture_coil_frame(coil_template())
        transport.outputs_off()
        self.assertIs(result["frame_origin_verified"], False)
        self.assertIs(result["common_adc_dac_trigger"], False)
        self.assertEqual(result["evidence"]["ch2"]["origin_lag"], 3)
        self.assertEqual(board.fake.enabled, [False, False])

    def test_coil_frame_board_error_raises_and_the_off_step_still_runs(self):
        board = self.board(coil_board(status={"rp_GenSetLoadMode": 6}))
        transport = self.transport(board)
        with self.assertRaisesRegex(RuntimeError, "status 6"):
            transport.capture_coil_frame(coil_template())
        transport.outputs_off()
        self.assertEqual([e["mode"] for e in transport.log], ["check", "frame", "off"])
        self.assertFalse(transport.outputs_enabled)
        self.assertEqual(board.fake.ever_enabled, [False, False])


class BoardConfigTests(unittest.TestCase):
    def write(self, text):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / "board_a.env"
        path.write_text(text)
        return path

    def test_reads_the_local_file_and_resolves_relative_paths(self):
        path = self.write("# comment\nBOARD_A_IP=192.0.2.10\nBOARD_A_HOSTNAME=rp-test-a\n"
                          "BOARD_A_MAC=02:00:5E:00:00:0A\nBOARD_A_KNOWN_HOSTS=keys/kh\nBOARD_A_IFACE=en9\n")
        cfg = bt.load_board(path, environ={})
        self.assertEqual(cfg["BOARD_A_IP"], "192.0.2.10")
        self.assertEqual(cfg["BOARD_A_MAC"], "02:00:5e:00:00:0a")
        self.assertEqual(cfg["BOARD_A_KNOWN_HOSTS"], str(path.parent / "keys/kh"))
        self.assertEqual(bt.board_identity(cfg), TEST_BOARD)

    def test_environment_wins_over_the_file(self):
        path = self.write("BOARD_A_IP=192.0.2.10\nBOARD_A_HOSTNAME=rp-test-a\n"
                          "BOARD_A_MAC=02:00:5e:00:00:0a\nBOARD_A_KNOWN_HOSTS=/kh\n")
        cfg = bt.load_board(path, environ={"BOARD_A_IP": "192.0.2.99"})
        self.assertEqual(cfg["BOARD_A_IP"], "192.0.2.99")

    def test_missing_or_bad_values_stop_before_any_contact(self):
        with self.assertRaisesRegex(RuntimeError, "BOARD_A_MAC"):
            bt.load_board(self.write("BOARD_A_IP=192.0.2.10\nBOARD_A_HOSTNAME=x\nBOARD_A_KNOWN_HOSTS=/kh\n"), environ={})
        with self.assertRaisesRegex(RuntimeError, "BOARD_A_IP"):
            bt.load_board(Path("/nonexistent/board_a.env"), environ={})
        with self.assertRaisesRegex(RuntimeError, "BOARD_A_MAC"):
            bt.load_board(self.write("BOARD_A_IP=192.0.2.10\nBOARD_A_HOSTNAME=x\nBOARD_A_MAC=nope\n"
                                     "BOARD_A_KNOWN_HOSTS=/kh\n"), environ={})


class SshRunnerTests(unittest.TestCase):
    def test_command_keeps_host_key_checking_and_a_kill_timeout(self):
        runner = bt.SshRunner(host="192.0.2.10", known_hosts="/kh", askpass="/ask.sh")
        argv, env = runner.command()
        joined = " ".join(argv)
        for option in ("StrictHostKeyChecking=yes", "UserKnownHostsFile=/kh",
                       "GlobalKnownHostsFile=/dev/null", "HostKeyAlias=192.0.2.10",
                       "PubkeyAuthentication=no", "root@192.0.2.10"):
            self.assertIn(option, joined)
        self.assertNotIn("StrictHostKeyChecking=no", joined)
        self.assertTrue(argv[-1].startswith("timeout -s KILL "))
        self.assertEqual(env["SSH_ASKPASS"], "/ask.sh")
        self.assertEqual(env["SSH_ASKPASS_REQUIRE"], "force")
        self.assertNotIn("SSH_ASKPASS", bt.SshRunner(host="192.0.2.10", known_hosts="/kh").command()[1])

    def test_bootstrap_refuses_an_agent_that_does_not_match_its_hash(self):
        runner = bt.SshRunner(host="192.0.2.10", known_hosts="/kh")
        wire = runner.wire(ba.pack({"mode": "check"}, {}))
        header, rest = wire.split(b"\n", 1)
        tampered = header.replace(runner.agent_sha256.encode(), b"0" * 64) + b"\n" + rest
        done = subprocess.run([sys.executable, "-c", bt.BOOTSTRAP], input=tampered, capture_output=True, timeout=60)
        self.assertEqual(done.returncode, 7)
        self.assertEqual(done.stdout, b"")

    def test_bootstrap_runs_the_agent_from_memory(self):
        """The exact bytes ssh would send, run by a local python with a fake board."""
        with tempfile.TemporaryDirectory() as tmp:
            board = Board(FakeBoard())
            self.addCleanup(board.tmp.cleanup)
            rpdir = Path(tmp) / "rpmod"
            rpdir.mkdir()
            (rpdir / "rp.py").write_text(textwrap.dedent(f"""
                import sys
                sys.path.insert(0, {str(ROOT)!r})
                from tests.fake_rp import FakeBoard
                _m = FakeBoard().module()
                globals().update({{k: getattr(_m, k) for k in dir(_m) if not k.startswith("__")}})
            """))
            systemctl = Path(tmp) / "systemctl"
            systemctl.write_text('#!/bin/sh\nif [ "$1" = is-active ]; then shift; for u in "$@"; do echo inactive; done; exit 3; fi\nexit 0\n')
            systemctl.chmod(0o755)
            env = dict(os.environ, PRISM_R_RP_PATH=str(rpdir), PRISM_R_SYS_ROOT=str(board.root),
                       PRISM_R_LOCK_DIR=str(board.lock_dir), PRISM_R_SYSTEMCTL=str(systemctl))
            runner = bt.SshRunner(host="192.0.2.10", known_hosts="/kh")
            for job, arrays in ((dict(mode="check", board=dict(TEST_BOARD)), {}),
                                (dict(mode="frame", label="calibration", amplitude_v=0.05,
                                      approved_vmax=0.05, wiring_confirmed=True, timeout_s=0.25,
                                      deadline_s=5.0, board=dict(TEST_BOARD)),
                                 {"out1": chirp().astype(np.float32), "out2": chirp().astype(np.float32)})):
                done = subprocess.run([sys.executable, "-c", bt.BOOTSTRAP],
                                      input=runner.wire(ba.pack(job, arrays)),
                                      capture_output=True, env=env, timeout=60)
                meta, out = ba.unpack(done.stdout)
                self.assertEqual((done.returncode, meta["status"]), (0, "OK"), meta)
                if job["mode"] == "frame":
                    self.assertEqual(out["ch1_codes"].shape, (F + 2 * G,))
                    self.assertTrue(meta["outputs_off_confirmed"])


class BoardSessionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.lock = Path(self.tmp.name) / ".rp-board-lock"

    def ok_check(self, *a, **k):
        self.assertTrue(self.lock.is_dir(), "the lock must be taken before contacting the board")
        return subprocess.CompletedProcess(a, 0, "PASS", "")

    def test_lock_is_taken_first_and_always_released(self):
        with self.assertRaises(ZeroDivisionError):
            with bt.board_session(("check",), self.lock, "test", run=self.ok_check):
                self.assertTrue((self.lock / "owner").read_text().startswith("test"))
                raise ZeroDivisionError
        self.assertFalse(self.lock.exists())

    def test_failed_network_check_refuses_and_releases(self):
        def bad(*a, **k):
            return subprocess.CompletedProcess(a, 3, "MAC mismatch", "")
        with self.assertRaisesRegex(RuntimeError, "network"):
            with bt.board_session(("check",), self.lock, "test", run=bad):
                self.fail("must not enter")
        self.assertFalse(self.lock.exists())

    def test_lock_held_by_another_session_refuses(self):
        self.lock.mkdir()
        (self.lock / "owner").write_text("other session")
        with self.assertRaisesRegex(RuntimeError, "lock"):
            with bt.board_session(("check",), self.lock, "test", run=self.ok_check):
                self.fail("must not enter")
        self.assertTrue(self.lock.exists())


if __name__ == "__main__":
    unittest.main()
