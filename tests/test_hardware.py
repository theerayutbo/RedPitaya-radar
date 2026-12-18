import unittest

import numpy as np

from radar_phase2.hardware import FRAME_SAMPLES, MockTransport, preflight, run_hil


def waveforms():
    t = np.arange(FRAME_SAMPLES).reshape(32, 512)
    reference = 0.8 * np.cos(2 * np.pi * t / 127.0)
    echo = 0.55 * reference + 0.12 * np.cos(2 * np.pi * t / 53.0)
    leakage = 0.55 * reference
    return reference, echo, leakage


class HardwareSafetyTests(unittest.TestCase):
    def test_preflight_is_json_friendly_and_blocked(self):
        status = preflight()
        self.assertFalse(status["ready"])
        self.assertFalse(status["device_access_attempted"])
        self.assertGreaterEqual(len(status["blockers"]), 2)

    def test_mock_calibrates_and_always_turns_outputs_off(self):
        transport = MockTransport()
        arrays, metrics = run_hil(
            *waveforms(), enable=True, wiring_confirmed=True, transport=transport
        )
        self.assertEqual(arrays["in1"].shape, (32, 512))
        self.assertEqual(arrays["background"].shape, (32, 512))
        self.assertTrue(metrics["outputs_off_confirmed"])
        self.assertEqual(metrics["dropped_samples"], 0)
        self.assertEqual(metrics["captures"], ["calibration", "background", "full"])
        self.assertEqual(transport.outputs_off_calls, 1)
        np.testing.assert_allclose(arrays["in2"], waveforms()[1], atol=2e-3)

    def test_operator_gates_and_real_transport_fail_closed(self):
        args = waveforms()
        with self.assertRaisesRegex(RuntimeError, "explicit enable"):
            run_hil(*args, transport=MockTransport())
        with self.assertRaisesRegex(RuntimeError, "wiring"):
            run_hil(*args, enable=True, transport=MockTransport())
        with self.assertRaisesRegex(RuntimeError, "real HIL remains blocked"):
            run_hil(*args, enable=True, wiring_confirmed=True, transport=object())

    def test_timeout_still_turns_outputs_off(self):
        transport = MockTransport(timeout_on="background")
        with self.assertRaises(TimeoutError):
            run_hil(
                *waveforms(), enable=True, wiring_confirmed=True, transport=transport
            )
        self.assertFalse(transport.outputs_enabled)
        self.assertEqual(transport.outputs_off_calls, 1)

    def test_interruption_still_turns_outputs_off(self):
        transport = MockTransport(interrupt_on="full")
        with self.assertRaises(KeyboardInterrupt):
            run_hil(
                *waveforms(), enable=True, wiring_confirmed=True, transport=transport
            )
        self.assertFalse(transport.outputs_enabled)
        self.assertEqual(transport.outputs_off_calls, 1)

    def test_rejects_bad_frame_drops_clipping_and_drift(self):
        cases = [
            (MockTransport(sample_count_delta=-1), ValueError),
            (MockTransport(dropped_samples=1), RuntimeError),
            (MockTransport(clipped=True), RuntimeError),
            (MockTransport(capture_gain_drift=0.03), RuntimeError),
        ]
        for transport, error in cases:
            with self.subTest(transport=transport):
                with self.assertRaises(error):
                    run_hil(
                        *waveforms(),
                        enable=True,
                        wiring_confirmed=True,
                        transport=transport,
                    )
                self.assertFalse(transport.outputs_enabled)

    def test_rejects_invalid_waveform_before_arming(self):
        reference, echo, leakage = waveforms()
        reference[0, 0] = 1.1
        transport = MockTransport()
        with self.assertRaises(ValueError):
            run_hil(
                reference,
                echo,
                leakage,
                enable=True,
                wiring_confirmed=True,
                transport=transport,
            )
        self.assertEqual(transport.capture_labels, [])

    def test_failed_calibration_does_not_advance_to_measurements(self):
        transport = MockTransport(channel2_delay_samples=5)
        with self.assertRaisesRegex(RuntimeError, "channel delay"):
            run_hil(
                *waveforms(), enable=True, wiring_confirmed=True, transport=transport
            )
        self.assertEqual(transport.capture_labels, ["calibration"])
        self.assertFalse(transport.outputs_enabled)

    def test_unverified_timing_and_cutoff_are_rejected(self):
        for flag in (
            "frame_origin_verified",
            "common_adc_dac_trigger",
            "board_timeout_armed",
            "finite_burst_complete",
        ):

            class Unqualified(MockTransport):
                def capture_finite_frame(self, *args, **kwargs):
                    result = super().capture_finite_frame(*args, **kwargs)
                    result[flag] = False
                    return result

            transport = Unqualified()
            with self.subTest(flag=flag), self.assertRaises(RuntimeError):
                run_hil(
                    *waveforms(),
                    enable=True,
                    wiring_confirmed=True,
                    transport=transport,
                )
            self.assertFalse(transport.outputs_enabled)
            self.assertEqual(transport.capture_labels, ["calibration"])

    def test_unconfirmed_shutdown_cannot_pass(self):
        class Stuck(MockTransport):
            def outputs_off(self):
                pass

        with self.assertRaisesRegex(RuntimeError, "shutdown unconfirmed"):
            run_hil(*waveforms(), enable=True, wiring_confirmed=True, transport=Stuck())

    def test_missing_capture_attestations_are_rejected(self):
        class MissingAttestationTransport(MockTransport):
            def capture_finite_frame(self, *args, **kwargs):
                result = super().capture_finite_frame(*args, **kwargs)
                result.pop("clipped")
                return result

        transport = MissingAttestationTransport()
        with self.assertRaisesRegex(RuntimeError, "clipping attestation"):
            run_hil(
                *waveforms(), enable=True, wiring_confirmed=True, transport=transport
            )
        self.assertEqual(transport.capture_labels, ["calibration"])


if __name__ == "__main__":
    unittest.main()
