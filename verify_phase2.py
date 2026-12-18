"""Build a repeatable offline acceptance report and a self-contained scene viewer."""

import json
from pathlib import Path
import subprocess
import sys

import numpy as np

from radar_phase2.__main__ import parser, run
from radar_phase2.core import DF, DR
from radar_phase2.hardware import preflight
from radar_phase2.output import folder, html, json_text, save


def verify():
    dest = folder("runs", "verification")
    starter = Path("reference/results")
    baseline = dest / "baseline"
    subprocess.run(
        [sys.executable, "reference/rp_phase2.py", "--out", str(baseline)],
        check=True,
        stdout=subprocess.DEVNULL,
    )

    def summary(path):
        return json.loads((path / "summary.json").read_text())

    if summary(starter) != summary(baseline):
        raise ValueError("Starter summary changed")
    with (
        np.load(starter / "synthetic_frame.npz") as expected,
        np.load(baseline / "synthetic_frame.npz") as actual,
    ):
        delta = {k: float(np.max(abs(actual[k] - expected[k]))) for k in expected}
        if max(delta.values()) > 1e-12:
            raise ValueError("Starter array mismatch")
    report = {
        "starter_max_abs_delta": delta,
        "preflight": preflight(),
        "simulations": {},
    }

    def case(name, *args):
        arrays, data, meta = run(parser().parse_args(list(args)))
        out = dest / name
        out.mkdir()
        save(out, arrays, data, meta)
        (out / "status.json").write_text(
            json_text(
                dict(
                    status="COMPLETE", mode=data["label"], device_access_attempted=False
                )
            )
        )
        return data

    choices: dict = {"Ceiling 2.25 m": None}
    primary = case("ceiling-225", "simulate")
    for c in (2.25, 2.0, 2.5):
        d = (
            primary
            if c == 2.25
            else case(f"ceiling-{round(c * 100)}", "simulate", "--ceiling", str(c))
        )
        if c != 2.25:
            choices[f"Ceiling {c:.2f} m"] = d
        for name in ("raw", "corrected"):
            errs = d[name]["errors"]
            for key in (
                "target_1",
                "target_2",
                "ceiling" if name == "corrected" else "leakage",
            ):
                e = errs[key]
                if not e or abs(e["error_m"]) >= DR / 2 or abs(e["error_hz"]) >= DF / 2:
                    raise ValueError(f"{name} {key} failed for {c}")
        if d["raw"]["errors"]["ceiling"] is not None:
            raise ValueError("Unexpected independent raw ceiling peak")
        i = d["corrected"]["errors"]["ceiling"]["peak_index"]
        report["simulations"][str(c)] = {
            "observed_m": d["corrected"]["peaks"][i]["range_m"],
            "error_m": d["corrected"]["errors"]["ceiling"]["error_m"],
        }
    choices["Background gain +1%"] = case("mismatch", "simulate", "--drift", ".01")
    choices["Mock loopback"] = case("mock", "hil", "--mock")
    recorded = case("replay", "replay", str(dest / "ceiling-225/frame.npz"))
    case("starter-replay", "replay", str(starter / "synthetic_frame.npz"))
    for k in ("raw", "corrected"):
        if primary[k] != recorded[k]:
            raise ValueError("Replay mismatch")
    report.update(
        status="OFFLINE PASS", replay_maps_identical=True, device_access_attempted=False
    )
    (dest / "verification.json").write_text(json_text(report))
    (dest / "PRISM-R.html").write_text(html(primary, choices))
    print(dest)


if __name__ == "__main__":
    verify()
