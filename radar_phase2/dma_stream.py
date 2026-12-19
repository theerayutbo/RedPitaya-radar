"""One bounded DMA request. Stream successive IN1/IN2 frames over the existing SSH transport."""
from __future__ import annotations

import os
import subprocess
import threading
import time

import numpy as np

from . import board_agent as ba
from . import board_transport as bt
from .core import M, chirp

RATE = ba.TABLE_RATE_HZ
TEMPLATE = np.tile(chirp(0).real / 1.3, M).astype(np.float32)


def request(board, count, vmax, *, rf=False):
    if type(count) is not int or not 1 <= count <= ba.STREAM_MAX or not 0 < vmax <= 0.05:
        raise ValueError("Invalid finite run or output level")
    job = dict(board=board, mode="stream", allow_stream=True, label="PRISM coil stream",
               outputs=[1], decimation=256, wiring_confirmed=True, frames=count,
               approved_vmax=vmax, amplitude_v=vmax / 2, timeout_s=0.25, deadline_s=10.)
    if rf:
        if count > ba.RF_MAX:
            raise ValueError("Too many RF snapshots")
        job.update(mode="rf_track", label="PRISM RF resonance", decimation=1,
                   allow_rf=True, post_samples=ba.FRAME)
    return ba.pack(job, {"out1": TEMPLATE, "out2": np.zeros_like(TEMPLATE)})


class BoardStopped(RuntimeError):
    """Agent refused before touching hardware, or confirmed shutdown itself."""


def receive(pipe, count, on_frame):
    """A standard agent reply follows the binary frames, including on device error."""
    received = 0
    previous = -1.
    while True:
        magic = pipe.read(4)
        if magic != b"DMA1":
            if magic != b"PK\x03\x04":
                raise RuntimeError("Missing DMA trailer or broken SSH stream")
            meta, _ = ba.unpack(magic + pipe.read())
            if meta.get("status") != "OK" and (
                    meta.get("outputs_off_confirmed") is True or
                    (meta.get("outputs_off_confirmed") is None and meta.get("outputs_ever_enabled") is False)):
                raise BoardStopped(f"Board {meta.get('status')}: {meta.get('error', meta.get('reasons'))}")
            if meta.get("status") != "OK" or meta.get("outputs_off_confirmed") is not True:
                raise RuntimeError(f"Board {meta.get('status')}: {meta.get('error', meta.get('reasons'))}")
            if received != count or meta.get("streamed") != count or meta.get("filled") is not True:
                raise RuntimeError("Incomplete DMA sequence")
            return meta
        header = magic + pipe.read(ba.STREAM_HEADER.size - 4)
        if len(header) != ba.STREAM_HEADER.size:
            raise RuntimeError("Short frame header")
        _, i, elapsed = ba.STREAM_HEADER.unpack(header)
        if i != received or i >= count or not np.isfinite(elapsed) or elapsed < 0 or elapsed < previous:
            raise RuntimeError("DMA sequence or timestamp discontinuity")
        data = pipe.read(4 * ba.FRAME)
        if len(data) != 4 * ba.FRAME:
            raise RuntimeError("Truncated raw DMA pair")
        on_frame(i, elapsed, np.frombuffer(data, dtype="<i2").reshape(2, ba.FRAME))
        previous = elapsed
        received += 1


def exchange(runner, payload, count, on_frame):
    cmd, env = runner.command()
    with subprocess.Popen(cmd, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        timer = threading.Timer(runner.ssh_timeout_s, proc.kill)
        timer.start()
        try:
            proc.stdin.write(runner.wire(payload))
            proc.stdin.close()
            meta = receive(proc.stdout, count, on_frame)
            if proc.wait(timeout=3):
                raise RuntimeError("SSH failed after stream")
            return meta
        finally:
            timer.cancel()
            if proc.poll() is None:
                proc.kill()


def live(args, on_frame, *, rf=False):
    if not (args.coil_wiring and args.allow_board_code and args.enable_stream
            and args.vmax is not None and 0 < args.vmax <= 0.05):
        raise ValueError("Live requires --coil-wiring --allow-board-code --enable-stream and 0 < --vmax <= 0.05")
    config = bt.load_board()
    identity = bt.board_identity(config)
    payload = request(identity, args.frames, args.vmax, rf=rf)
    runner = bt.SshRunner(host=config["BOARD_A_IP"], known_hosts=config["BOARD_A_KNOWN_HOSTS"],
                          askpass=args.askpass or config.get("BOARD_A_ASKPASS"))
    transport = bt.RedPitayaTransport(runner, wiring_confirmed=True, allow_board_code=True,
                                      approved_vmax=args.vmax, board=identity)
    with bt.board_session(bt.CHECK_COMMAND, bt.MAC_LOCK, f"NEMS DMA {os.getpid()} {time.time()}"):
        if not transport.verify_capabilities()["ok"]:
            raise RuntimeError("Board capability or ownership check failed")
        try:
            meta = exchange(runner, payload, args.frames, on_frame)
        except BoardStopped:
            raise
        except BaseException:
            # The agent has its own deadline and cleanup. Confirm independently after a lost reply.
            transport.frames_sent = 1
            transport.outputs_enabled = True
            try:
                transport.outputs_off()
            except Exception as exc:
                raise RuntimeError("STOP_UNCONFIRMED: off check failed") from exc
            if transport.outputs_enabled:
                raise RuntimeError("STOP_UNCONFIRMED: check outputs on the board")
            raise
    return dict(outputs_off_confirmed=True, agent_sha256=runner.agent_sha256,
                capture_s=meta["capture_s"], written_after_trigger=meta["written_after_trigger"])
