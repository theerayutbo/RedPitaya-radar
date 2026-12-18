"""What the radar range pipeline makes of measured Board A coil frames (no echo was transmitted).

Usage: python3 tools/range_from_coil_frames.py runs/<ts>-board-frame-<id>

The records come from ``board frame`` on the PRISM coil wiring (OUT1 -> Y -> TX coil and IN2,
IN1 = RX coil). No ceiling echo exists in them, so nothing here measures a ceiling. Two numbers are
computed from the measured records with radar_phase2.core's own dechirp and range transform:

A. software reference: dechirp(sent template, measured IN2). The peak is the delay of the Board A
   chain (trigger to ADC) read as a range: what the radar would report if it trusted the trigger.
B. hardware reference: dechirp(measured IN2, measured IN1). Both inputs share the ADC clock and
   trigger, so jitter common to both should cancel. Here IN1 is the RX coil (not a loopback), so its
   peak is a poor delay measure and the spread found (2026-12-18: no better than A) does not settle
   the question; wired loopback on both channels is needed for that.

Range scale: one sample at 488.28 kS/s is 8 ns of real time (stretch 256), i.e. 1.199 m of range.
Writes ``range_from_frames.json`` and ``range_from_frames.png`` into the run folder.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from radar_phase2 import core  # noqa: E402

G, F = 256, core.M * core.N
M_PER_SAMPLE = core.C / (2 * core.FS * core.D)  # one sample = 8 ns real time = 1.199 m


def frames(run: Path) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    data = np.load(run / "coil_frame.npz")
    out = []
    for key in ("in1_codes", "in2_codes"):
        x = np.atleast_2d(data[key]).astype(float)
        x -= np.median(x[:, :G], axis=1, keepdims=True)
        body = x[:, G:G + F]
        out.append(body / np.max(np.abs(body)) * 0.9)  # scale only; dechirp is scale-free
    return out[0], out[1], np.asarray(data["template"], dtype=float).reshape(core.M, core.N)


def peak_range(ref: np.ndarray, echo: np.ndarray) -> tuple[float, np.ndarray]:
    """Range of the strongest return, refined by a parabola over the 16x padded range bins."""
    a = core.transform(core.dechirp(ref, echo))
    profile = a.max(axis=0)
    j = int(np.argmax(profile))
    y0, y1, y2 = (profile[(j + k) % profile.size] for k in (-1, 0, 1))
    shift = 0.5 * (y0 - y2) / (y0 - 2 * y1 + y2) if (y0 - 2 * y1 + y2) != 0 else 0.0
    step = float(core.R[1] - core.R[0])
    return float(core.R[j] + shift * step), profile


def main(run: Path) -> int:
    in1, in2, template = frames(run)
    n = in2.shape[0]
    a_m, b_m, profiles_a, profiles_b = [], [], [], []
    for i in range(n):
        ra, pa = peak_range(template, in2[i].reshape(core.M, core.N))
        rb, pb = peak_range(in2[i].reshape(core.M, core.N), in1[i].reshape(core.M, core.N))
        a_m.append(ra)
        b_m.append(rb)
        profiles_a.append(pa)
        profiles_b.append(pb)
    sim_m, sim_profile = peak_range(template, template)
    status = json.loads((run / "status.json").read_text())
    dec = int(status.get("decimation", core.D))
    avg: dict = {}
    if dec == 1:
        # timing is deterministic at decimation 1 (IN2 delay std 0.0007 samples on 2026-12-18), so the
        # frames may be averaged coherently; at 256 the sub-sample jitter would smear them
        a1, a2 = in1.mean(axis=0), in2.mean(axis=0)
        avg["B_m"], avg["B_profile"] = peak_range((a2 / np.abs(a2).max() * 0.9).reshape(core.M, core.N),
                                               (a1 / np.abs(a1).max() * 0.9).reshape(core.M, core.N))
        data = np.load(run / "coil_frame.npz")
        post = np.atleast_2d(data["in1_codes"]).astype(float)[:, G + F:]
        post -= post.mean(axis=1, keepdims=True)
        seg = post[:, :(post.shape[1] // 4096) * 4096].reshape(-1, 4096)
        avg["noise_f"] = np.fft.rfftfreq(4096, 1 / 125e6)
        avg["noise_db"] = 20 * np.log10(np.abs(np.fft.rfft(seg * np.hanning(4096), axis=1)).mean(axis=0) / 8192 + 1e-12)
    a, b = np.asarray(a_m), np.asarray(b_m)
    result = {
        "run": run.name, "frames": n,
        "kind": "computed from measured Board A records with radar_phase2.core dechirp/transform; no echo sent",
        "metres_per_sample": M_PER_SAMPLE, "range_resolution_m": core.DR,
        "ceiling_search_window_m": [2.0, 2.5],
        "simulated_template_vs_itself_m": sim_m,
        "A_software_reference_m": {"values": a_m, "mean": float(a.mean()), "std": float(a.std()),
                                   "min": float(a.min()), "max": float(a.max())},
        "B_hardware_reference_m": {"values": b_m, "mean": float(b.mean()), "std": float(b.std()),
                                   "min": float(b.min()), "max": float(b.max())},
    }
    if avg:
        result["B_coherent_average_m"] = avg["B_m"]
    (run / "range_from_frames.json").write_text(json.dumps(result, indent=2))

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({"font.family": ["Sukhumvit Set", "DejaVu Sans"], "font.size": 10,
                         "axes.spines.top": False, "axes.spines.right": False, "axes.unicode_minus": False})
    ink, c2, c1, simc = "#1d2430", "#0f6e8c", "#c2571a", "#7a7a7a"
    ncol = 3 if avg else 2
    fig, axes = plt.subplots(1, ncol, figsize=(7.5 * ncol, 5.2), gridspec_kw={"wspace": 0.25})
    fig.suptitle("Board A coil frames through the radar range pipeline: NO ECHO SENT, NOT A CEILING MEASUREMENT",
                 x=0.06, ha="left", fontsize=13, weight="bold", color=ink, y=1.10)
    fig.text(0.06, 1.02, f"{run.name} · {n} เฟรม · 1 sample = {M_PER_SAMPLE:.3f} m · ความละเอียดระยะ {core.DR:.2f} m · "
             "ใช้ dechirp/transform ของ radar_phase2.core · คำนวณจาก record ที่วัดจริง", fontsize=9.5, color=ink)

    ax = axes[0]
    crop = (core.R >= -6) & (core.R <= max(8.0, float(a.max()) + 8))
    ax.axvspan(2.0, 2.5, color="#f4e6dc", label="ช่วงค้นหาเพดาน 2–2.5 m")
    ax.plot(core.R[crop], 20 * np.log10(sim_profile[crop] / sim_profile.max()), color=simc, ls="--", lw=1.2,
            label="จำลอง: template เทียบตัวเอง (0 m)")
    for i, p in enumerate(profiles_a):
        ax.plot(core.R[crop], 20 * np.log10(p[crop] / p.max()), color=c2, lw=0.6, alpha=0.5,
                label="A: template เทียบ IN2 วัดจริง (20 เฟรม)" if i == 0 else None)
    if avg:
        p = avg["B_profile"]
        ax.plot(core.R[crop], 20 * np.log10(p[crop] / p.max()), color=c1, lw=1.6,
                label=f"B: IN2 เทียบ IN1 เฉลี่ย {n} เฟรม (ยอด {avg['B_m']:.2f} m)")
    ax.set_ylim(-40, 3)
    ax.set_xlabel("ระยะที่ pipeline อ่านได้ (m)")
    ax.set_ylabel("dB")
    ax.set_title(f"A · ใช้ waveform ในซอฟต์แวร์เป็น reference: ยอดอยู่ที่ {a.mean():.2f} ± {a.std():.2f} m "
                 f"(ช่วง {a.min():.2f}–{a.max():.2f})", loc="left", weight="bold", color=ink, fontsize=10.5)
    ax.legend(frameon=False, fontsize=8.5, loc="lower left")

    ax = axes[1]
    idx = np.arange(1, n + 1)
    ax.plot(idx, a, "o-", ms=4, lw=1, color=c2, label=f"A ใช้ trigger เป็นจุดศูนย์: std {a.std() * 100:.0f} cm")
    ax.plot(idx, b, "o-", ms=4, lw=1, color=c1, label=f"B เทียบ IN1 กับ IN2 วัดจริง: std {b.std() * 100:.1f} cm")
    ax.axhspan(2.0, 2.5, color="#f4e6dc")
    ax.set_xlabel("เฟรมที่")
    ax.set_ylabel("ระยะของยอด (m)")
    note = ("B ต่อเฟรมจมในสัญญาณรบกวน, ค่าเฉลี่ย 20 เฟรมแบนราบ ไม่มียอดระยะที่ชัด" if avg else
            "IN1 เป็นขดลวด จึงยังตัดสินไม่ได้ว่า jitter หักล้างกันได้")
    ax.set_title(f"ความนิ่งต่อเฟรม: A std {a.std() * 100:.1f} cm · B std {b.std() * 100:.0f} cm\n({note})", loc="left",
                 weight="bold", color=ink, fontsize=10.5)
    ax.legend(frameon=False, fontsize=8.5, loc="center right")
    if avg:
        ax = axes[2]
        f = avg["noise_f"] / 1e6
        ax.plot(f, avg["noise_db"], color=c1, lw=0.8)
        ax.axvspan(5, 45, color="#eef1f4", label="ย่าน chirp 5–45 MHz")
        ax.set_xlim(0, 62.5)
        ax.set_xlabel("ความถี่ (MHz)")
        ax.set_ylabel("dB (เทียบ full scale, ไม่สอบเทียบ)")
        ax.set_title("สิ่งที่ IN1 (Donut) ได้ยินหลังเฟรมจบ: คลื่นวิทยุรอบห้อง", loc="left", weight="bold",
                     color=ink, fontsize=10.5)
        ax.legend(frameon=False, fontsize=8.5, loc="upper right")
    out = run / "range_from_frames.png"
    fig.savefig(out, dpi=130, bbox_inches="tight")
    print(out)
    print(json.dumps({k: v for k, v in result.items() if k not in ("A_software_reference_m", "B_hardware_reference_m")}
                     | {k: {kk: vv for kk, vv in result[k].items() if kk != "values"}
                        for k in ("A_software_reference_m", "B_hardware_reference_m")}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1])))
