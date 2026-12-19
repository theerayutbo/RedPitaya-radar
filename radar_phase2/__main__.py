"""PRISM-R single-board loopback experiment. Offline by default."""

import argparse
from dataclasses import asdict
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
from zipfile import BadZipFile

import numpy as np

from . import board_agent as ba
from . import board_transport as bt
from .coil_session import coil_frames
from .coil_track import check_plan, track_frames
from .core import GRID, Scene, analyze, simulate, synthesize
from .hardware import CAPTURE_TIMEOUT_S, HIGH_OUTPUT_PEAK_V, MAX_OUTPUT_PEAK_V, MockTransport, preflight, run_hil
from .output import folder, json_text, replay, save


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    commands = p.add_subparsers(dest="mode", required=True)
    for name in ("simulate", "replay", "preflight", "hil", "board", "dashboard"):
        sub = commands.add_parser(name)
        if name == "board":
            sub.add_argument("step", choices=("check", "dry", "frame"),
                             help="check: API names only; dry: configure and read back, outputs off; "
                                  "frame: one finite OUT1 frame into the PRISM coil wiring")
            sub.add_argument("--coil-wiring", action="store_true",
                             help="Owner states the PRISM coil wiring: OUT1 -> Y -> TX coil and IN2, "
                                  "IN1 = RX coil, OUT2 open")
            sub.add_argument("--vmax", type=float, help="Approved output peak in V (at most 0.05)")
            sub.add_argument("--repeat", type=int, default=1, help="frame: number of frames in one session (1..50)")
            sub.add_argument("--rf", action="store_true",
                             help="frame: play the real 5-45 MHz chirp (decimation 1); it radiates, owner approval only")
            sub.add_argument("--decimation", type=int,
                             help="frame: play the chirp at 19.5-175.8 kHz (256), 0.156-1.406 MHz (32), "
                                  "0.625-5.625 MHz (8) or 5-45 MHz (1); below 256 it radiates and needs --rf")
            sub.add_argument("--high-level", action="store_true",
                             help="frame --track: owner exception, generator setting = --vmax up to 0.30 V, "
                                  "with a 0.8 V input headroom stop on the board")
            sub.add_argument("--track", action="store_true",
                             help="frame: loop the frames on the board in one SSH job (--repeat up to 240)")
            sub.add_argument("--period", type=float,
                             help="frame --track: seconds between frames (0.125..2, at most 30 s per run)")
        if name in ("hil", "board"):
            sub.add_argument("--allow-board-code", action="store_true",
                             help="Permit running the PRISM-R agent on Board A from memory")
            sub.add_argument("--askpass", type=Path, help="SSH_ASKPASS program approved by the owner")
        if name != "dashboard":
            sub.add_argument(
                "--out",
                type=Path,
                default=Path("runs"),
                help="Parent of a unique run folder",
            )
        if name == "replay":
            sub.add_argument("file", type=Path)
        if name == "hil":
            sub.add_argument("--mock", action="store_true", help="Offline mock only")
            sub.add_argument("--enable-hil", action="store_true")
            sub.add_argument("--confirm-wiring", action="store_true")
            sub.add_argument("--board", action="store_true", help="Real Board A transport")
            sub.add_argument("--vmax", type=float, help="Approved output peak in V (at most 0.05)")
        if name == "dashboard":
            sub.add_argument("--port", type=int, default=8765)
            sub.add_argument("--replay", type=Path, dest="file")
        if name in ("simulate", "dashboard", "hil", "board"):
            sub.add_argument("--scene", type=Path, help="JSON scene file")
            sub.add_argument("--ceiling", type=float)
            if name not in ("hil", "board"):
                for key in ("leakage", "noise", "drift", "ceiling-amp"):
                    sub.add_argument("--" + key, type=float)
    return p


def scene_for(args):
    data = json.loads(args.scene.read_text()) if args.scene else {}
    if not isinstance(data, dict):
        raise ValueError("Expected a JSON object")
    if "scene" in data:
        data = data["scene"]
    for key in ("ceiling", "ceiling_amp", "noise", "leakage", "drift"):
        if getattr(args, key, None) is not None:
            data[key] = getattr(args, key)
    return Scene.parse(data)


def owner_text(args) -> str:
    when = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return f"PRISM-R {args.mode} pid {os.getpid()} {when}"


def board_runner(args, config):
    return bt.SshRunner(host=config["BOARD_A_IP"], known_hosts=config["BOARD_A_KNOWN_HOSTS"],
                        askpass=str(args.askpass) if args.askpass else None)


def board_hil(args, waves, status) -> tuple[dict, dict]:
    missing = [flag for flag, on in (("--enable-hil", args.enable_hil),
                                     ("--confirm-wiring", args.confirm_wiring),
                                     ("--allow-board-code", args.allow_board_code)) if not on]
    if missing:
        raise RuntimeError("real HIL needs " + ", ".join(missing))
    if args.vmax is None or not 0 < args.vmax <= MAX_OUTPUT_PEAK_V:
        raise RuntimeError(f"real HIL needs --vmax in (0, {MAX_OUTPUT_PEAK_V}] V, the owner's approval")
    config = bt.load_board()
    runner = board_runner(args, config)
    transport = bt.RedPitayaTransport(runner, wiring_confirmed=True, allow_board_code=True,
                                      approved_vmax=args.vmax, board=bt.board_identity(config))
    with bt.board_session(bt.CHECK_COMMAND, bt.MAC_LOCK, owner_text(args)):
        status["device_access_attempted"] = True
        try:
            report = transport.verify_capabilities()
            status["capability_check"] = report
            if not report["ok"]:
                raise RuntimeError(f"Board A capability check failed: {report.get('error')}")
            arrays, acquisition = run_hil(**waves, enable=True, wiring_confirmed=True, transport=transport)
        finally:
            status["board_log"] = transport.log
    acquisition.update(agent_sha256=runner.agent_sha256, approved_vmax=args.vmax)
    return arrays, acquisition


MAX_COIL_FRAMES = 50


def save_coil_frames(out, template, results, status) -> None:
    """Stack the raw records of every completed frame; summarise what repeated (measured on Board A)."""
    records = [r.pop("records") for r in results]
    np.savez(out / "coil_frame.npz", template=template, amplitude_v=results[0]["amplitude_v"],
             guard=ba.GUARD, frame=ba.FRAME,
             in1_codes=np.stack([r["in1_codes"] for r in records]),
             in2_codes=np.stack([r["in2_codes"] for r in records]))
    gains = [r["reference_volts_per_setting_volt"] for r in results]
    status.update(coil_frames=results, coil_frame=results[0], repeatability={
        "frames": len(results),
        "kind": "lags and pointers measured on Board A; gains computed from the measured records",
        "ch2_origin_lags": [r["evidence"]["ch2"]["origin_lag"] for r in results],
        "ch1_origin_lags": [r["evidence"]["ch1"]["origin_lag"] for r in results],
        "trigger_pointer": [r["evidence"]["trigger_pointer"] for r in results],
        "written_after_trigger": [r["evidence"]["written_after_trigger"] for r in results],
        "same_trigger_all": all(r["evidence"]["same_trigger"] for r in results),
        "finite_burst_all": all(r["finite_burst_complete"] for r in results),
        "ref_gain_mean": float(np.mean(gains)), "ref_gain_std": float(np.std(gains)),
    })


def board_frame(args, status, out) -> dict:
    if not args.coil_wiring:
        raise RuntimeError("a frame into the PRISM coil needs --coil-wiring, the owner's statement of the wiring")
    high = bool(getattr(args, "high_level", False))
    if high and not getattr(args, "track", False):
        raise RuntimeError("--high-level applies to --track only")
    cap = HIGH_OUTPUT_PEAK_V if high else MAX_OUTPUT_PEAK_V
    if args.vmax is None or not 0 < args.vmax <= cap:
        raise RuntimeError(f"a frame needs --vmax in (0, {cap}] V, the owner's approval")
    chosen = getattr(args, "decimation", None)
    decimation = chosen if chosen is not None else (1 if args.rf else ba.DECIMATION)
    if decimation not in ba.DECIMATIONS:
        raise RuntimeError(f"--decimation must be one of {ba.DECIMATIONS}, got {decimation}")
    if (decimation != ba.DECIMATION) != bool(args.rf):
        raise RuntimeError("--rf is the owner's approval to radiate: required for decimation 32, 8 and 1, "
                           "refused at 256")
    track = getattr(args, "track", False)
    period = getattr(args, "period", None)
    if track:
        period = 0.125 if period is None else period
        try:
            check_plan(decimation, args.repeat, period)
        except ValueError as exc:
            raise RuntimeError(f"--track: {exc}") from None
    elif period is not None:
        raise RuntimeError("--period applies to --track only")
    elif not 1 <= args.repeat <= MAX_COIL_FRAMES:
        raise RuntimeError(f"--repeat must be 1..{MAX_COIL_FRAMES}, got {args.repeat}")
    template = np.asarray(synthesize(scene_for(args))["out1"], dtype=float).reshape(-1)
    config = bt.load_board()
    runner = board_runner(args, config)
    transport = bt.RedPitayaTransport(runner, wiring_confirmed=True, allow_board_code=True,
                                      approved_vmax=args.vmax, board=bt.board_identity(config), high_level=high)
    scale = ba.DECIMATION / decimation
    status.update(approved_vmax=args.vmax, high_level=high, repeat=args.repeat, decimation=decimation,
                  radiates=decimation != ba.DECIMATION,
                  band_hz=[19531.25 * scale, 175781.25 * scale],
                  wiring="PRISM coil, round C/D: OUT1 -> Y -> TX coil and IN2, IN1 = RX Donut, OUT2 open, no pad")
    results: list[dict] = []
    try:
        if track:
            status.update(track_mode=True, period_s=period)
            track_frames(transport, template, decimation, args.repeat, period, owner_text(args), status, results)
        else:
            coil_frames(transport, template, [decimation] * args.repeat, owner_text(args), status, results)
    finally:
        if track and results:
            status["frame_times_s"] = [round(r["elapsed_s"], 6) for r in results]
        if results:
            save_coil_frames(out, template, results, status)
        status["agent_sha256"] = runner.agent_sha256
    if transport.outputs_enabled:
        raise RuntimeError("STOP_UNCONFIRMED: Board A outputs could not be confirmed off")
    return {"status": "OK"}


def board_step(args, status, out=None) -> dict:
    if not args.allow_board_code:
        raise RuntimeError("running the PRISM-R agent on Board A needs --allow-board-code")
    if args.step == "frame":
        return board_frame(args, status, out)
    job: dict = {"mode": "check"}
    arrays: dict = {}
    if args.step == "dry":
        waves = synthesize(scene_for(args))
        job = dict(mode="dry", label="dry", amplitude_v=MAX_OUTPUT_PEAK_V, approved_vmax=None,
                   wiring_confirmed=False, timeout_s=CAPTURE_TIMEOUT_S, deadline_s=bt.BOARD_DEADLINE_S)
        arrays = {k: np.asarray(waves[k], dtype=float).reshape(-1).astype(np.float32)
                  for k in ("out1", "out2")}
    config = bt.load_board()
    job["board"] = bt.board_identity(config)
    runner = board_runner(args, config)
    with bt.board_session(bt.CHECK_COMMAND, bt.MAC_LOCK, owner_text(args)):
        status["device_access_attempted"] = True
        code, data = runner(ba.pack(job, arrays))
    try:
        meta, _ = ba.unpack(data)
    except Exception:
        meta = {"status": "NO_REPLY", "exit": code}
    status.update(board=meta, agent_sha256=runner.agent_sha256)
    return meta


def run(args, status=None) -> tuple[dict, dict, dict]:
    status = {} if status is None else status
    if getattr(args, "file", None):
        return replay(args.file)
    scene = scene_for(args)
    source = "SIMULATION"
    acquisition = {}
    if args.mode == "hil":
        if args.mock and (args.enable_hil or args.confirm_wiring or args.board):
            raise ValueError("Use --mock alone for an offline exercise")
        waves = synthesize(scene)
        if args.board:
            arrays, acquisition = board_hil(args, waves, status)
        else:
            arrays, acquisition = run_hil(
                **waves,
                enable=args.mock or args.enable_hil,
                wiring_confirmed=args.mock or args.confirm_wiring,
                transport=MockTransport() if args.mock else None,
            )
        arrays.update(waves)
        acquisition["model"] = (
            "Measured IN1/IN2 from Board A; nominal LV scale, uncalibrated."
            if args.board
            else "Mock gain and timing only. Simulation noise, seed and drift are inactive."
        )
        source = "MOCK" if args.mock else "WIRED LOOPBACK WITH SYNTHETIC ECHO"
    else:
        arrays = simulate(scene)
    drops = acquisition.get("dropped_samples")
    meta = dict(
        source=source,
        scene=asdict(scene),
        grid=GRID,
        dropped_samples=drops,
        background_reference="independent IN1",
        acquisition=acquisition,
    )
    return arrays, analyze(arrays, scene, source, drops), meta


def main(argv=None):
    args = parser().parse_args(argv or (sys.argv[1:] or ["simulate"]))
    out = None
    status = {"mode": args.mode, "device_access_attempted": False}
    try:
        if args.mode == "dashboard":
            from .dashboard import serve

            serve(run(args)[1], args.port)
            return 0
        out = folder(args.out, f"board-{args.step}" if args.mode == "board" else args.mode)
        if args.mode == "preflight":
            status.update(preflight(), status="BLOCKED")
            print(json_text(status))
            return 2
        if args.mode == "board":
            good = board_step(args, status, out).get("status") == "OK"
            status["status"] = "COMPLETE" if good else "BLOCKED"
            print(json_text(status))
            return 0 if good else 2
        arrays, data, meta = run(args, status)
        report = save(out, arrays, data, meta)
        status.update(status="COMPLETE", mode=data["label"])
        print(json_text(report))
        return 0
    except KeyboardInterrupt:
        status.update(status="INTERRUPTED")
        return 130
    except (
        ValueError,
        TypeError,
        RuntimeError,
        OSError,
        BadZipFile,
        KeyError,
        OverflowError,
    ) as exc:
        status.update(
            status="BLOCKED" if args.mode in ("hil", "board") else "FAILED", error=str(exc)
        )
        print(json_text(status), file=sys.stderr)
        return 2
    finally:
        if out:
            (out / "status.json").write_text(json_text(status))
            print(out, file=sys.stderr)


if __name__ == "__main__":
    raise SystemExit(main())
