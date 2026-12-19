"""One locked Board A session of finite PRISM coil frames, shared by `board frame` and the scope.

Each frame is its own finite OUT1 burst with outputs confirmed off afterwards (measured on Board A
since 2026-12-18). The callback runs between frames, after that confirmation, so a viewer can show
each frame as it arrives without holding an output on.
"""
from __future__ import annotations

from typing import Any, Callable, Sequence

import numpy as np

from . import board_transport as bt

MAX_FRAMES = 100
DECIMATIONS = (1, bt.DECIMATION)


def coil_frames(transport: bt.RedPitayaTransport, template: np.ndarray, decimations: Sequence[int],
                owner: str, status: dict[str, Any], results: list[dict[str, Any]],
                on_frame: Callable[[int, dict[str, Any]], None] | None = None) -> list[dict[str, Any]]:
    """Capture one frame per entry of ``decimations`` (256 slowed band, 1 real 5-45 MHz).

    ``results`` is filled as frames complete, so the caller keeps them when a later frame fails.
    """
    plan = list(decimations)
    if not 1 <= len(plan) <= MAX_FRAMES or any(type(d) is not int or d not in DECIMATIONS for d in plan):
        raise ValueError(f"plan 1..{MAX_FRAMES} frames of decimation {DECIMATIONS}")
    with bt.board_session(bt.CHECK_COMMAND, bt.MAC_LOCK, owner):
        status["device_access_attempted"] = True
        try:
            report = transport.verify_capabilities()
            status["capability_check"] = {k: report.get(k) for k in ("ok", "status", "error", "capabilities")}
            if not report["ok"]:
                raise RuntimeError(f"Board A capability check failed: {report.get('error')}")
            for i, decimation in enumerate(plan):
                results.append(transport.capture_coil_frame(template, decimation=decimation))
                if transport.outputs_enabled:
                    raise RuntimeError("STOP_UNCONFIRMED: an output was not confirmed off after a frame")
                if on_frame is not None:
                    on_frame(i, results[-1])
        finally:
            try:
                transport.outputs_off()
            finally:
                status["board_log"] = transport.log
                status["outputs_off_confirmed"] = not transport.outputs_enabled
    return results
