"""Phase 3A round on Board A: air -> test -> air in one or both bands, then tools.nems.

Control mode (default) keeps the hand away in all three stages: it measures how far the
response moves on its own, the noise floor any hand result has to beat. Hand mode waits for
the operator's Enter before every stage. Each stage runs `board frame` once per band, so both
bands see the same stage timing; the board CLI takes the lock, checks the MAC and turns the
outputs off and reads them back on every run. The rf band radiates 5-45 MHz: use it only when
the owner has allowed that in the session.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from radar_phase2 import board_transport as bt
from tools import nems

MAX_VMAX = 0.05
MIN_FRAMES = (8, 3, 3)
MAX_REPEAT = 50
BANDS = ("low", "rf")
DECIMATION = {"low": 256, "rf": 1}
SECONDS_PER_FRAME = 7.0
PROMPTS = {
    "air before": "ช่วงที่ 1/3 ไม่มีมือ: ยืนที่จุดประจำ ไม่มีมือเหนือขดลวด",
    "test": "ช่วงที่ 2/3 วางมือ: วางมือบนตัวเว้นระยะแล้วค้างนิ่ง",
    "air after": "ช่วงที่ 3/3 เอามือออก: ถอยกลับจุดประจำ",
}


class RoundStop(RuntimeError):
    """The round stopped before contacting the board."""


@dataclass(frozen=True)
class Step:
    stage: str
    band: str | None
    argv: tuple[str, ...]


@dataclass(frozen=True)
class Options:
    vmax: float
    bands: tuple[str, ...]
    frames: tuple[int, ...]
    hand: bool
    gap: float
    note: str


def plan(vmax, bands, frames) -> list[Step]:
    if vmax is None or not 0 < vmax <= MAX_VMAX:
        raise ValueError(f"--vmax must be in (0, {MAX_VMAX}] V, the owner's approval")
    if not bands or len(set(bands)) != len(bands) or not set(bands) <= set(BANDS):
        raise ValueError(f"bands must be distinct values from {BANDS}")
    if len(frames) != 3 or any(not lo <= n <= MAX_REPEAT for n, lo in zip(frames, MIN_FRAMES)):
        raise ValueError(f"frames need at least {MIN_FRAMES} per stage and at most {MAX_REPEAT}")
    steps = [Step("check", None, ("board", "check", "--allow-board-code")),
             Step("dry", None, ("board", "dry", "--allow-board-code"))]
    for stage, count in zip(nems.LABELS, frames):
        for band in BANDS:
            if band in bands:
                argv = ("board", "frame", "--allow-board-code", "--coil-wiring",
                        "--vmax", f"{vmax:g}", "--repeat", str(count))
                steps.append(Step(stage, band, argv + (("--rf",) if band == "rf" else ())))
    return steps


def band_result(runs, hand, out):
    captures = [nems.load_run(Path(path)) for path in runs]
    summary, data = nems.analyse(*captures)
    mode = "HAND" if hand else "CONTROL"
    report = nems.save_report(out, f"COIL {mode} dec {summary['decimation']}", summary, data)
    stage, h0 = data["stage"], abs(data["h0"])

    def relative(frames):
        return float(np.median(np.median(abs(data["delta"][frames]), axis=0) / h0))

    result = dict(summary, runs=[str(p) for p in runs], report=str(report),
                  air_relative_spread=relative(stage == "air before"),
                  test_relative_change=relative(stage == "test"),
                  after_relative_change=relative(stage == "air after"))
    if not hand:
        result["control_false_alarm"] = summary["verdict"] != "NO_SUSTAINED_CHANGE"
    return result


def run_round(options: Options, *, run_step, wait, sleep, lock: Path, busy, out: Path) -> int:
    steps = plan(options.vmax, options.bands, options.frames)
    if lock.exists():
        raise RoundStop(f"board lock is held: {lock}")
    if busy():
        raise RoundStop("an open connection to the board already exists")
    out.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc)
    log: list[dict] = []
    results: dict[str, dict] = {}
    record = dict(mode="hand" if options.hand else "control", started_utc=stamp.isoformat(),
                  vmax=options.vmax, bands=list(options.bands), frames=list(options.frames),
                  gap_s=None if options.hand else options.gap, note=options.note,
                  expected=None if options.hand else "NO_SUSTAINED_CHANGE",
                  steps=log, results=results, status="RUNNING")
    path = out / f"nems-round-{stamp:%Y%m%d-%H%M%S}.json"

    def save(status):
        record.update(status=status, finished_utc=datetime.now(timezone.utc).isoformat())
        path.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n")
        return path

    folders = {}
    seen = set()
    for step in steps:
        if step.stage in nems.LABELS and step.stage not in seen:
            seen.add(step.stage)
            n = options.frames[nems.LABELS.index(step.stage)]
            secs = round(n * len(options.bands) * SECONDS_PER_FRAME)
            if options.hand:
                answer = wait(f"{PROMPTS[step.stage]} (ราว {secs} s) กด Enter เพื่อเริ่ม หรือ q เพื่อยกเลิก: ")
                if answer.strip().lower() == "q":
                    save("ABORTED")
                    return 4
            else:
                if len(seen) > 1:
                    sleep(options.gap)
                print(f"ช่วง {len(seen)}/3 (รอบควบคุม ไม่มีมือ) ราว {secs} s", flush=True)
        rc, folder = run_step(step)
        log.append(dict(asdict(step), rc=rc, folder=str(folder) if folder else None,
                                    utc=datetime.now(timezone.utc).isoformat()))
        if rc != 0:
            save("STOPPED")
            return 3
        if step.band:
            folders[step.stage, step.band] = folder
    for band in options.bands:
        runs = [folders[stage, band] for stage in nems.LABELS]
        try:
            results[band] = band_result(runs, options.hand, out)
        except (ValueError, KeyError, OSError) as exc:
            # Always retain the raw run locations for scope replay, even if the
            # air reference is too weak to construct a trustworthy mask.
            record.update(failed_band=band, analysis_error=str(exc))
            save("ANALYSIS_FAILED")
            raise
    save("COMPLETE")
    return 0


def board_step(askpass):
    def run(step: Step):
        argv = [sys.executable, "-m", "radar_phase2", *step.argv]
        if askpass:
            argv += ["--askpass", str(askpass)]
        print(f"== {step.stage} {step.band or ''}: python3 -m radar_phase2 {' '.join(step.argv)}", flush=True)
        done = subprocess.run(argv, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        lines = done.stderr.strip().splitlines()
        folder = Path(lines[-1]) if lines and Path(lines[-1]).is_dir() else None
        print(f"   exit {done.returncode} -> {folder.name if folder else '-'}", flush=True)
        if done.returncode:
            print("\n".join(lines[-20:]), file=sys.stderr)
        return done.returncode, folder
    return run


def board_busy(ip):
    def busy():
        found = subprocess.run(["lsof", "-nP", "-iTCP"], capture_output=True, text=True)
        return ip in found.stdout
    return busy


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--vmax", type=float, required=True, help="approved output peak in V (at most 0.05)")
    p.add_argument("--band", required=True, choices=("low", "rf", "both"),
                   help="low = 19.5-176 kHz, rf = 5-45 MHz (radiates), both = low then rf in every stage")
    p.add_argument("--frames", type=int, nargs=3, default=[8, 6, 6], metavar=("AIR", "TEST", "AFTER"))
    p.add_argument("--hand", action="store_true", help="wait for the operator before every stage")
    p.add_argument("--gap", type=float, default=20.0, help="control: seconds between stages")
    p.add_argument("--note", default="", help="distance, spacer, hand pose, anything unusual")
    p.add_argument("--out", type=Path, default=Path("runs"))
    p.add_argument("--dry-run", action="store_true", help="print the plan, contact nothing")
    args = p.parse_args(argv)
    bands = BANDS if args.band == "both" else (args.band,)
    options = Options(args.vmax, bands, tuple(args.frames), args.hand, args.gap, args.note)
    try:
        steps = plan(options.vmax, options.bands, options.frames)
        if args.dry_run:
            for step in steps:
                print(f"{step.stage:10} {step.band or '':3}  python3 -m radar_phase2 {' '.join(step.argv)}")
            print(f"(dry-run: ไม่ได้ติดต่อบอร์ด ราว {round(sum(options.frames) * len(bands) * SECONDS_PER_FRAME)} s ของการวัด)")
            return 0
        config = bt.load_board()
        rc = run_round(options, run_step=board_step(config.get("BOARD_A_ASKPASS")), wait=input,
                       sleep=time.sleep, lock=bt.MAC_LOCK, busy=board_busy(config["BOARD_A_IP"]),
                       out=args.out)
    except (RoundStop, ValueError, OSError, KeyError) as exc:
        print(f"หยุด: {exc}", file=sys.stderr)
        return 2
    latest = max(args.out.glob("nems-round-*.json"), key=lambda q: q.stat().st_mtime)
    info = json.loads(latest.read_text())
    print(f"สถานะ {info['status']}  บันทึก {latest}")
    for band, result in info["results"].items():
        alarm = " <- รอบควบคุมแจ้งผิด" if result.get("control_false_alarm") else ""
        print(f"  {band:3} dec {result['decimation']:3}: {result['verdict']}{alarm}  "
              f"bins {result['retained_bins']}/{result['total_bins']}  "
              f"air spread {result['air_relative_spread']:.3%}  test {result['test_relative_change']:.3%}  "
              f"after {result['after_relative_change']:.3%}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
