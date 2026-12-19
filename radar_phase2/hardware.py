"""Guarded Red Pitaya HIL boundary.

This module performs no network or device I/O.  ``MockTransport`` exercises the
sequence offline.  The real Board A transport lives in ``board_transport`` (Mac
side) and ``board_agent`` (runs on the board); ``run_hil`` accepts it only after
its capability check passed in the same process, and every capture must carry
attestations computed from measured records.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
from scipy.signal import correlate, correlation_lags, hilbert


CHIRPS = 32
SAMPLES_PER_CHIRP = 512
FRAME_SAMPLES = CHIRPS * SAMPLES_PER_CHIRP
DECIMATION = 256
SAMPLE_RATE_HZ = 125_000_000 / DECIMATION
TABLE_RATE_HZ = SAMPLE_RATE_HZ / FRAME_SAMPLES
MAX_OUTPUT_PEAK_V = 0.050
HIGH_OUTPUT_PEAK_V = 0.30  # owner exception 2026-12-19, track mode only (see board_agent.HIGH_PEAK_V)
OUTPUT_OFFSET_V = 0.0
BURST_COUNT = 1
CAPTURE_TIMEOUT_S = 0.250
MAX_CHANNEL_DELAY_SAMPLES = 4
MIN_CHANNEL_GAIN_CORRECTION = 0.8
MAX_CHANNEL_GAIN_CORRECTION = 1.2
MAX_CHANNEL_PHASE_RAD = 0.10


def preflight() -> dict[str, Any]:
    """Return the current fail-closed hardware status without opening a device."""

    return {
        "mode": "HARDWARE PREFLIGHT ONLY",
        "ready": False,
        "device_access_attempted": False,
        "blockers": [
            "On Board A the transport has run check, dry and 21 finite OUT1 frames into the PRISM coil "
            "(2026-12-18 17:03 and 17:13 UTC, setting 0.025 V); no wired-loopback frame has been sent.",
            "Over 20 coil frames the burst onset sat 1.29-2.12 samples after the AWG trigger pointer (integer "
            "lag 1 or 2) and the write pointer ran 32767-32770 against 32768 programmed. A random sub-sample "
            "phase between the ZOH DAC and the averaging ADC fits this (residual 2.6 % against 9.8 % for a pure "
            "delay) and also cuts the top of the band by up to about half, so the trigger cannot be the time "
            "origin: read as range it alone gives 2.2 +- 0.3 m, inside the 2-2.5 m ceiling window. Whether two "
            "loopback channels share that phase is untested. At decimation 1 (real 5-45 MHz, radiated with the "
            "owner's approval, 2026-12-18 17:32 UTC) the same latency was fixed at 39.766 +- 0.0007 samples over "
            "20 frames, so the jitter belongs to decimation 256. The generator load mode is not supported "
            "(status 24), so frames run at half the approved peak.",
            "Frame origin, finite burst and sample count are checked per capture from measured records; the "
            "finite burst (silent 16,384-sample post window) and a shared trigger pointer were observed once.",
            "The operator wiring, 50 ohm termination, input jumpers, and load are not software-verifiable "
            "and have not been confirmed; the PRISM coils were still connected on 2026-12-18.",
        ],
        "requirements": [
            "Stop PRISM and disable both outputs before disconnecting the coil, switch, and amplifier assembly.",
            "Wire OUT1 to IN1 and OUT2 to IN2 using two short matched coaxial cables; never join outputs.",
            "Verify the board revision, ADC jumper ranges, 50 ohm terminations, output loading, and voltage convention.",
            "Verify 16384-point ARB, decimation 256, finite synchronous dual-channel capture, and a hardware frame-origin marker.",
            "Verify a board-side output timeout independent of the host before enabling a real transport.",
            "Owner permission to run the agent on Board A (--allow-board-code) and a separate output "
            "approval with a peak limit (--vmax, at most 0.05 V).",
        ],
        "limits": {
            "arb_samples": FRAME_SAMPLES,
            "decimation": DECIMATION,
            "table_rate_hz": TABLE_RATE_HZ,
            "burst_count": BURST_COUNT,
            "output_offset_v": OUTPUT_OFFSET_V,
            "maximum_initial_peak_v": MAX_OUTPUT_PEAK_V,
            "host_capture_timeout_s": CAPTURE_TIMEOUT_S,
        },
    }


@dataclass
class MockTransport:
    """Deterministic, device-free transport used to test HIL safety logic."""

    timeout_on: str | None = None
    fail_on: str | None = None
    interrupt_on: str | None = None
    dropped_samples: int = 0
    sample_count_delta: int = 0
    channel2_gain: float = 0.992
    channel2_delay_samples: int = 1
    capture_gain_drift: float = 0.001
    capture_delay_drift: int = 0
    clipped: bool = False

    def __post_init__(self) -> None:
        self.outputs_enabled = False
        self.outputs_off_calls = 0
        self.capture_labels: list[str] = []

    def capture_finite_frame(
        self,
        out1_v: np.ndarray,
        out2_v: np.ndarray,
        *,
        label: str,
        decimation: int,
        timeout_s: float,
        table_rate_hz: float,
        burst_count: int,
        output_offset_v: float,
    ) -> dict[str, Any]:
        if label == self.timeout_on:
            raise TimeoutError(f"mock capture timed out during {label}")
        if label == self.fail_on:
            raise RuntimeError(f"mock capture failed during {label}")
        if label == self.interrupt_on:
            raise KeyboardInterrupt(f"mock interruption during {label}")
        if (
            decimation != DECIMATION
            or timeout_s > CAPTURE_TIMEOUT_S
            or table_rate_hz != TABLE_RATE_HZ
            or burst_count != BURST_COUNT
            or output_offset_v != OUTPUT_OFFSET_V
        ):
            raise ValueError("unsafe mock capture settings")

        self.outputs_enabled = True
        self.capture_labels.append(label)
        drift_index = {"calibration": 0, "background": 1, "full": 2}[label]
        capture_gain = 1.0 + drift_index * self.capture_gain_drift
        capture_delay = drift_index * self.capture_delay_drift
        ch1 = np.roll(out1_v * capture_gain, capture_delay)
        ch2 = np.roll(
            out2_v * capture_gain * self.channel2_gain,
            self.channel2_delay_samples + capture_delay,
        )
        if self.sample_count_delta:
            stop = self.sample_count_delta
            ch1 = ch1[:stop] if stop < 0 else np.pad(ch1, (0, stop))
            ch2 = ch2[:stop] if stop < 0 else np.pad(ch2, (0, stop))
        return {
            "ch1": ch1,
            "ch2": ch2,
            "dropped_samples": self.dropped_samples,
            "clipped": self.clipped,
            "frame_origin_verified": True,
            "common_adc_dac_trigger": True,
            "board_timeout_armed": True,
            "finite_burst_complete": True,
        }

    def outputs_off(self) -> None:
        self.outputs_enabled = False
        self.outputs_off_calls += 1


def _waveform(value: np.ndarray, name: str) -> np.ndarray:
    if np.iscomplexobj(value):
        raise ValueError("Expected real DAC samples")
    array = np.asarray(value, dtype=float)
    if array.shape != (CHIRPS, SAMPLES_PER_CHIRP):
        raise ValueError(f"{name} must have shape ({CHIRPS}, {SAMPLES_PER_CHIRP})")
    if not np.all(np.isfinite(array)):
        raise ValueError(f"{name} contains non-finite values")
    peak = float(np.max(np.abs(array)))
    if peak > 1.0:
        raise ValueError(f"{name} exceeds normalized full scale")
    return array.reshape(-1)


def _capture(
    transport: Any, out1_v: np.ndarray, out2_v: np.ndarray, label: str
) -> dict[str, Any]:
    result = transport.capture_finite_frame(
        out1_v,
        out2_v,
        label=label,
        decimation=DECIMATION,
        timeout_s=CAPTURE_TIMEOUT_S,
        table_rate_hz=TABLE_RATE_HZ,
        burst_count=BURST_COUNT,
        output_offset_v=OUTPUT_OFFSET_V,
    )
    for channel in ("ch1", "ch2"):
        data = np.asarray(result.get(channel), dtype=float)
        if data.shape != (FRAME_SAMPLES,):
            raise ValueError(
                f"{label} {channel} returned {data.size} samples; expected {FRAME_SAMPLES}"
            )
        if not np.all(np.isfinite(data)):
            raise ValueError(f"{label} {channel} contains non-finite values")
        result[channel] = data
    if "dropped_samples" not in result:
        raise RuntimeError(f"{label} capture lacks a dropped-sample attestation")
    if result["dropped_samples"] != 0:
        raise RuntimeError(f"{label} capture reported dropped samples")
    if "clipped" not in result:
        raise RuntimeError(f"{label} capture lacks a clipping attestation")
    if result["clipped"] is not False:
        raise RuntimeError(f"{label} capture reported clipping")
    if result.get("frame_origin_verified") is not True:
        raise RuntimeError(f"{label} capture lacks a verified hardware frame origin")
    if result.get("common_adc_dac_trigger") is not True:
        raise RuntimeError(f"{label} capture lacks a verified common ADC/DAC trigger")
    if result.get("board_timeout_armed") is not True:
        raise RuntimeError(f"{label} capture lacks a board-side output timeout")
    if result.get("finite_burst_complete") is not True:
        raise RuntimeError(f"{label} finite burst did not complete")
    return result


def _delay(reference: np.ndarray, measured: np.ndarray, limit: int = 64) -> int:
    corr = correlate(measured, reference, mode="full", method="fft")
    lags = correlation_lags(measured.size, reference.size, mode="full")
    keep = np.abs(lags) <= limit
    return int(lags[keep][np.argmax(np.abs(corr[keep]))])


def _gain_phase(reference: np.ndarray, measured: np.ndarray) -> tuple[float, float]:
    denominator = float(np.dot(measured, measured))
    if denominator <= np.finfo(float).eps:
        raise RuntimeError("calibration capture has no usable signal")
    correction = float(np.dot(reference, measured) / denominator)
    phase = float(
        np.angle(np.vdot(np.asarray(hilbert(reference)), np.asarray(hilbert(measured))))
    )
    if not np.isfinite(correction) or abs(correction) <= np.finfo(float).eps:
        raise RuntimeError("calibration gain correction is zero or non-finite")
    if not np.isfinite(phase):
        raise RuntimeError("calibration phase is non-finite")
    return correction, phase


def run_hil(
    out1: np.ndarray,
    out2: np.ndarray,
    leak_only: np.ndarray,
    *,
    enable: bool = False,
    wiring_confirmed: bool = False,
    transport: Any = None,
) -> tuple[dict[str, np.ndarray], dict[str, Any]]:
    """Run the guarded calibration/background/full sequence.

    ``MockTransport`` exercises the sequence offline.  A board transport is
    accepted only when it declares ``real_board`` and has passed its capability
    check in this process; each capture must still carry attestations that the
    transport computed from measured records (see ``board_transport``).
    """

    if enable is not True:
        raise RuntimeError("HIL is disabled; explicit enable is required")
    if wiring_confirmed is not True:
        raise RuntimeError("HIL wiring has not been explicitly confirmed")
    if isinstance(transport, MockTransport):
        real_board = False
    elif (
        getattr(transport, "real_board", False) is True
        and getattr(transport, "capabilities_verified", False) is True
    ):
        real_board = True
    else:
        raise RuntimeError(
            "real HIL remains blocked: no board transport has passed its capability check "
            "on Board A in this session; frame origin and burst limits are proven per capture"
        )

    ref = _waveform(out1, "out1")
    echo = _waveform(out2, "out2")
    leak = _waveform(leak_only, "leak_only")
    ref_v, echo_v, leak_v = (item * MAX_OUTPUT_PEAK_V for item in (ref, echo, leak))

    captures: dict[str, dict[str, Any]] = {}
    try:
        captures["calibration"] = _capture(transport, ref_v, ref_v, "calibration")
        calibration = captures["calibration"]
        channel_delay = _delay(calibration["ch1"], calibration["ch2"])
        if abs(channel_delay) > MAX_CHANNEL_DELAY_SAMPLES:
            raise RuntimeError("calibration channel delay exceeds the accepted limit")
        aligned_cal2 = np.roll(calibration["ch2"], -channel_delay)
        channel_correction, channel_phase = _gain_phase(
            calibration["ch1"], aligned_cal2
        )
        if (
            not MIN_CHANNEL_GAIN_CORRECTION
            <= channel_correction
            <= MAX_CHANNEL_GAIN_CORRECTION
        ):
            raise RuntimeError("calibration channel gain exceeds the accepted limit")
        if abs(channel_phase) > MAX_CHANNEL_PHASE_RAD:
            raise RuntimeError("calibration channel phase exceeds the accepted limit")

        captures["background"] = _capture(transport, ref_v, leak_v, "background")
        captures["full"] = _capture(transport, ref_v, echo_v, "full")
    finally:
        transport.outputs_off()
        if transport.outputs_enabled:
            raise RuntimeError("Output shutdown unconfirmed")

    full1 = captures["full"]["ch1"]
    full2 = np.roll(captures["full"]["ch2"], -channel_delay) * channel_correction
    background1_raw = captures["background"]["ch1"]
    background2_raw = (
        np.roll(captures["background"]["ch2"], -channel_delay) * channel_correction
    )

    background_delay = _delay(full1, background1_raw)
    background1 = np.roll(background1_raw, -background_delay)
    background2 = np.roll(background2_raw, -background_delay)
    background_correction, background_phase = _gain_phase(full1, background1)
    background1 *= background_correction
    background2 *= background_correction

    gain_drift = abs(1.0 / background_correction - 1.0)
    if abs(background_delay) > 2 or gain_drift > 0.02 or abs(background_phase) > 0.10:
        raise RuntimeError(
            "background capture drift exceeds the coherent-subtraction limit"
        )

    shape = (CHIRPS, SAMPLES_PER_CHIRP)
    arrays = {
        "in1": (full1 / MAX_OUTPUT_PEAK_V).reshape(shape),
        "in2": (full2 / MAX_OUTPUT_PEAK_V).reshape(shape),
        "background": (background2 / MAX_OUTPUT_PEAK_V).reshape(shape),
        "background_in1": (background1 / MAX_OUTPUT_PEAK_V).reshape(shape),
        "raw_calibration_in1_v": calibration["ch1"].reshape(shape),
        "raw_calibration_in2_v": calibration["ch2"].reshape(shape),
        "raw_background_in1_v": captures["background"]["ch1"].reshape(shape),
        "raw_background_in2_v": captures["background"]["ch2"].reshape(shape),
        "raw_full_in1_v": captures["full"]["ch1"].reshape(shape),
        "raw_full_in2_v": captures["full"]["ch2"].reshape(shape),
    }
    metrics = {
        "mode": ("WIRED LOOPBACK WITH SYNTHETIC ECHO" if real_board
                 else "MOCK WIRED LOOPBACK WITH SYNTHETIC ECHO"),
        "device_access_attempted": real_board,
        "output_peak_v": MAX_OUTPUT_PEAK_V,
        "output_offset_v": OUTPUT_OFFSET_V,
        "table_rate_hz": TABLE_RATE_HZ,
        "burst_count": BURST_COUNT,
        "frame_samples": FRAME_SAMPLES,
        "captures": list(transport.capture_labels),
        "channel_delay_samples": channel_delay,
        "channel_gain_correction": channel_correction,
        "channel_phase_rad": channel_phase,
        "background_delay_samples": background_delay,
        "background_gain_correction": background_correction,
        "background_phase_rad": background_phase,
        "dropped_samples": 0,
        "outputs_off_confirmed": not transport.outputs_enabled,
    }
    if real_board:
        metrics["capture_evidence"] = {
            label: captures[label].get("evidence") for label in captures
        }
    return arrays, metrics
