"""Finite PRISM coil frames looped on Board A in one SSH job (agent mode ``track``).

The one-job-per-frame path (``coil_session``) spends about 5.6 s per frame on SSH and agent start
(measured 2026-12-19). Here the agent loops on the board and streams each full record: guard, one
frame and the TX-off window. A frame has the same shape as one from ``capture_coil_frame``, so the
same checks, metrics and files apply. Each frame is still its own finite OUT1 burst with outputs
read back off before the record leaves the board. Not yet run on a real board.
"""
from __future__ import annotations

import math
import subprocess
import threading
from typing import Any, Callable

import numpy as np

from . import board_agent as ba
from . import board_transport as bt

RECORD = ba.RECORD
DECIMATIONS = ba.DECIMATIONS
MARGIN_S = 25.0  # agent start, ownership checks and generator setup before the first frame
FRAME_DEADLINE_S = 5.0


def check_plan(decimation: int, count: int, period_s: float) -> None:
    if type(decimation) is not int or decimation not in DECIMATIONS:
        raise ValueError(f"decimation must be one of {DECIMATIONS}, got {decimation!r}")
    if type(count) is not int or not 1 <= count <= ba.TRACK_MAX:
        raise ValueError(f"track 1..{ba.TRACK_MAX} frames, got {count!r}")
    if (type(period_s) not in (int, float) or not ba.TRACK_MIN_PERIOD_S <= period_s <= ba.TRACK_MAX_PERIOD_S
            or count * period_s > ba.TRACK_MAX_S):
        raise ValueError(f"period {ba.TRACK_MIN_PERIOD_S}..{ba.TRACK_MAX_PERIOD_S} s and at most "
                         f"{ba.TRACK_MAX_S:g} s per run, got {count!r} x {period_s!r} s")


def request(board: dict[str, str], template: np.ndarray, count: int, vmax: float, decimation: int,
            period_s: float, *, high_level: bool = False) -> bytes:
    """Without high_level the setting is half of vmax (load mode unknown); with it, the setting is vmax
    (at most HIGH_PEAK_V) and the agent stops at the input headroom instead."""
    check_plan(decimation, count, period_s)
    if not 0 < vmax <= (ba.HIGH_PEAK_V if high_level else ba.MAX_PEAK_V):
        raise ValueError("Invalid output approval")
    wave = np.asarray(template, dtype=np.float32)
    job = dict(board=board, mode="track", allow_track=True, allow_rf=decimation != ba.DECIMATION,
               label=bt.COIL_LABEL,
               outputs=[1], decimation=decimation, wiring_confirmed=True, frames=count, period_s=period_s,
               approved_vmax=vmax, amplitude_v=vmax if high_level else vmax / 2, timeout_s=ba.MAX_TIMEOUT_S,
               allow_high_level=bool(high_level),
               deadline_s=FRAME_DEADLINE_S, post_samples=ba.FRAME)
    return ba.pack(job, {"out1": wave, "out2": np.zeros_like(wave)})


def receive(pipe, count: int, on_record: Callable) -> dict[str, Any]:
    """Full records, then the standard agent reply (also after a board-side error)."""
    received = 0
    previous = -1.0
    while True:
        magic = pipe.read(4)
        if magic != b"FRM1":
            if magic != b"PK\x03\x04":
                raise RuntimeError("Missing track trailer or broken SSH stream")
            meta, _ = ba.unpack(magic + pipe.read())
            if meta.get("status") != "OK" or meta.get("outputs_off_confirmed") is not True:
                raise RuntimeError(f"Board {meta.get('status')}: {meta.get('error', meta.get('reasons'))}")
            if received != count or meta.get("streamed") != count or meta.get("filled") is not True:
                raise RuntimeError("Incomplete track sequence")
            return meta
        header = magic + pipe.read(ba.RECORD_HEADER.size - 4)
        if len(header) != ba.RECORD_HEADER.size:
            raise RuntimeError("Short record header")
        _, index, elapsed, trig1, trig2, written1, written2 = ba.RECORD_HEADER.unpack(header)
        if index != received or index >= count or not np.isfinite(elapsed) or elapsed <= previous:
            raise RuntimeError("Track sequence or timestamp discontinuity")
        data = pipe.read(4 * RECORD)
        if len(data) != 4 * RECORD:
            raise RuntimeError("Truncated track record")
        on_record(index, elapsed, (trig1, trig2), (written1, written2),
                  np.frombuffer(data, dtype="<i2").reshape(2, RECORD))
        previous = elapsed
        received += 1


def exchange(runner, payload: bytes, count: int, on_record: Callable, budget_s: float) -> dict[str, Any]:
    """One SSH job for the whole run; the board-side KILL and the host timer cover ``budget_s``."""
    limits = runner.kill_after_s, runner.ssh_timeout_s
    runner.kill_after_s, runner.ssh_timeout_s = max(limits[0], math.ceil(budget_s)), max(limits[1], budget_s + 15)
    try:
        cmd, env = runner.command()
        with subprocess.Popen(cmd, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
            assert proc.stdin is not None and proc.stdout is not None
            timer = threading.Timer(runner.ssh_timeout_s, proc.kill)
            timer.start()
            try:
                proc.stdin.write(runner.wire(payload))
                proc.stdin.close()
                meta = receive(proc.stdout, count, on_record)
                if proc.wait(timeout=3):
                    raise RuntimeError("SSH failed after the track run")
                return meta
            finally:
                timer.cancel()
                if proc.poll() is None:
                    proc.kill()
    finally:
        runner.kill_after_s, runner.ssh_timeout_s = limits


def track_frames(transport: bt.RedPitayaTransport, template: np.ndarray, decimation: int, count: int,
                 period_s: float, owner: str, status: dict[str, Any], results: list[dict[str, Any]],
                 on_frame: Callable[[int, dict[str, Any]], None] | None = None) -> list[dict[str, Any]]:
    """``count`` frames at ``period_s`` in one locked session; the same contract as ``coil_frames``.

    ``results`` is filled as frames arrive. The run ends with the same separate "off" job as the
    one-job-per-frame path, so the host confirms the outputs independently of the track job.
    """
    check_plan(decimation, count, period_s)
    t = np.asarray(template, dtype=float)
    if t.shape != (ba.FRAME,) or not np.all(np.isfinite(t)) or np.max(np.abs(t)) > 1.0:
        raise ValueError(f"the coil template must be {ba.FRAME} finite samples within -1..1")
    high = getattr(transport, "high_level", False)
    amplitude = transport.approved_vmax if high else transport.approved_vmax / 2
    payload = request(transport.board, t, count, transport.approved_vmax, decimation, period_s, high_level=high)

    def on_record(index, elapsed, trig, written, data):
        meta = dict(trigger_pointer=list(trig), written_after_trigger=list(written), trigger_source_ok=True,
                    deadline_armed=True, readback_ok=True, filled=True, worst_case_dac_peak_v=2 * amplitude)
        board = dict(mode="track", decimation=decimation, elapsed_s=elapsed, trigger_pointer=list(trig),
                     written_after_trigger=list(written))
        frame = bt.coil_frame_result(meta, (np.array(data[0]), np.array(data[1])), t, amplitude=amplitude,
                                     approved_vmax=transport.approved_vmax, decimation=decimation, board=board)
        frame["elapsed_s"] = float(elapsed)
        results.append(frame)
        if on_frame is not None:
            on_frame(index, frame)

    with bt.board_session(bt.CHECK_COMMAND, bt.MAC_LOCK, owner):
        status["device_access_attempted"] = True
        try:
            report = transport.verify_capabilities()
            status["capability_check"] = {k: report.get(k) for k in ("ok", "status", "error", "capabilities")}
            if not report["ok"]:
                raise RuntimeError(f"Board A capability check failed: {report.get('error')}")
            entry = dict(mode="track", label=bt.COIL_LABEL, status="NO_REPLY", error=None,
                         outputs_off_confirmed=None)
            transport.log.append(entry)
            transport.frames_sent += 1
            transport.outputs_enabled = True  # until the board's own reply and the "off" job say otherwise
            try:
                meta = exchange(transport.runner, payload, count, on_record, count * period_s + MARGIN_S)
            except BaseException as exc:
                entry.update(status="FAILED", error=f"{type(exc).__name__}: {exc}"[:300])
                raise
            entry.update(status=meta.get("status"), outputs_off_confirmed=meta.get("outputs_off_confirmed"))
            # the per-frame attestations above assumed these; the board's reply has to bear them out
            if not (meta.get("trigger_source_ok") is True and meta.get("deadline_armed") is True
                    and meta.get("readback_ok") is True):
                raise RuntimeError("the track reply does not confirm trigger source, deadline and readback")
            status["track"] = {k: meta.get(k) for k in (
                "agent_version", "streamed", "capture_s", "decimation", "readback", "load_mode_set",
                "trigger_source_ok", "deadline_armed", "readback_ok", "outputs_readback", "warnings",
                "fpga_state", "signals_during_cleanup")}
        finally:
            try:
                transport.outputs_off()
            finally:
                status["board_log"] = transport.log
                status["outputs_off_confirmed"] = not transport.outputs_enabled
    return results
