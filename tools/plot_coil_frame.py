"""Plot one Board A coil frame (measured) against the simulation.

Usage: python3 tools/plot_coil_frame.py runs/<ts>-board-frame-<id>

Reads ``coil_frame.npz`` and ``status.json`` written by ``python3 -m radar_phase2 board frame``.
Three things are drawn side by side and labelled by kind:

* measured: IN1/IN2 raw records from Board A (nominal LV scale, 1 V per 8192 codes, uncalibrated);
* simulated waveform: the OUT1 template that was sent, times the commanded setting, with no delay;
* simulated board: the same command run against ``tests/fake_rp.FakeBoard`` in the coil wiring
  (its gains 0.75/0.88 and librp's 50 ohm doubling are assumptions of the simulator, not facts).

Gains and delays fitted here are computed from the measured records. Writes
``coil_frame_vs_sim.png`` and ``coil_frame_analysis.json`` into the run folder.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from radar_phase2 import board_agent as ba  # noqa: E402
from radar_phase2 import board_transport as bt  # noqa: E402

FS = ba.SAMPLE_RATE_HZ
V = bt.VOLTS_PER_CODE
G, F = ba.GUARD, ba.FRAME
NOTS = {"rp_GenSetLoadMode": 24, "rp_GenGetLoadMode": 24}
BAND_HZ = (19_531.25, 175_781.25)  # the slowed chirp of radar_phase2.core


def simulated_board(template: np.ndarray, vmax: float, decimation: int = ba.DECIMATION) -> dict[str, Any]:
    """Run the coil frame against the fake board (simulator) with the same transport code."""
    from tests.fake_rp import FakeBoard
    from tests.test_board_agent import TEST_BOARD, Board

    board = Board(FakeBoard(source=(0, 0), gain=(0.75, 0.88), status=NOTS))
    try:
        env = board.env()
        transport = bt.RedPitayaTransport(lambda p: ba.execute(p, env), wiring_confirmed=True,
                                          allow_board_code=True, approved_vmax=vmax, board=dict(TEST_BOARD))
        transport.verify_capabilities()
        result = transport.capture_coil_frame(template, decimation=decimation)
        transport.outputs_off()
        result["outputs_off_confirmed"] = not transport.outputs_enabled
        return result
    finally:
        board.tmp.cleanup()


def centred(codes: np.ndarray) -> np.ndarray:
    x = codes.astype(float)
    return x - float(np.median(x[:G]))


def transfer(body: np.ndarray, template: np.ndarray, amplitude: float) -> dict[str, Any]:
    """H(f) = IN / (setting x template) on the bins the template excites; delay from the phase slope."""
    X, T = np.fft.rfft(body * V), np.fft.rfft(template * amplitude)
    f = np.fft.rfftfreq(F, 1 / FS)
    use = (np.abs(T) > 0.1 * np.abs(T).max()) & (f >= BAND_HZ[0]) & (f <= BAND_HZ[1])
    H = X[use] / T[use]
    phase = np.unwrap(np.angle(H))
    slope, intercept = np.polyfit(f[use], phase, 1)
    return {"f": f[use], "H": H, "phase": phase, "delay_samples": float(-slope * FS / (2 * np.pi)),
            "phase_intercept_rad": float(intercept), "band_hz": [float(f[use].min()), float(f[use].max())]}


def fit(body: np.ndarray, template: np.ndarray, amplitude: float, lag: int) -> tuple[float, float]:
    """Least-squares gain of IN against the setting-scaled template shifted by ``lag``; and correlation."""
    ref = np.zeros(F)
    if lag >= 0:
        ref[lag:] = template[:F - lag]
    else:
        ref[:lag] = template[-lag:]
    ref *= amplitude
    y = body * V
    g = float(np.dot(y, ref) / np.dot(ref, ref))
    corr = float(np.dot(y, ref) / (np.linalg.norm(y) * np.linalg.norm(ref)))
    return g, corr


def main(run: Path) -> int:
    global FS, BAND_HZ
    status = json.loads((run / "status.json").read_text())
    dec = int(status.get("decimation", ba.DECIMATION))
    FS = 125e6 / dec
    BAND_HZ = (19_531.25 * ba.DECIMATION / dec, 175_781.25 * ba.DECIMATION / dec)
    tk, tu = (1e6, "µs") if dec == 1 else (1e3, "ms")     # time axis unit
    fk, fu = (1e6, "MHz") if dec == 1 else (1e3, "kHz")   # frequency axis unit
    band_text = f"chirp {BAND_HZ[0] / fk:.4g}–{BAND_HZ[1] / fk:.4g} {fu} · decimation {dec}"
    if status.get("radiates"):
        band_text += " · RF จริง แพร่คลื่น (เจ้าของอนุญาต ห้องปิด)"
    data = np.load(run / "coil_frame.npz")
    template = np.asarray(data["template"], dtype=float)
    amplitude = float(data["amplitude_v"])
    vmax = float(status["approved_vmax"])
    frames = status.get("coil_frames") or [status["coil_frame"]]
    frame = frames[0]
    raw = {"IN1": np.atleast_2d(data["in1_codes"]), "IN2": np.atleast_2d(data["in2_codes"])}
    n_frames = raw["IN2"].shape[0]
    sim = simulated_board(template, vmax, dec)

    measured = {name: centred(r[0]) for name, r in raw.items()}
    analysis: dict[str, Any] = {"run": run.name, "kind": "computed from measured Board A records",
                                "amplitude_setting_v": amplitude, "approved_vmax": vmax, "channels": {}}
    tf: dict[str, dict[str, Any]] = {}
    for name, x in measured.items():
        body = x[G:G + F]
        lag = frame["evidence"]["ch1" if name == "IN1" else "ch2"]["origin_lag"]
        tf[name] = transfer(body, template, amplitude)
        shift = int(round(tf[name]["delay_samples"]))  # phase-slope delay; +-8 lag search misses 40 samples
        g, corr = fit(body, template, amplitude, shift)
        analysis["channels"][name] = {
            "integer_lag_samples": lag, "shift_used_samples": shift, "phase_delay_samples": tf[name]["delay_samples"],
            "phase_delay_us": tf[name]["delay_samples"] / FS * 1e6,
            "gain_v_per_setting_v": g, "corr_after_shift": corr,
            "body_rms_mv": float(np.std(body) * V * 1e3),
            "pre_rms_mv": float(np.std(x[:G]) * V * 1e3),
            "post_rms_mv": float(np.std(x[G + F:]) * V * 1e3),
            "transfer_mag_range": [float(np.abs(tf[name]["H"]).min()), float(np.abs(tf[name]["H"]).max())],
            "band_hz": tf[name]["band_hz"],
        }
    h21 = tf["IN1"]["H"] / tf["IN2"]["H"]
    analysis["in1_over_in2"] = {"mag_range": [float(np.abs(h21).min()), float(np.abs(h21).max())],
                                "mag_median": float(np.median(np.abs(h21)))}
    per: dict[str, dict[str, list[float]]] = {name: {"delay": [], "gain": [], "post_rms_mv": []} for name in raw}
    for i in range(n_frames):
        for name in raw:
            x = centred(raw[name][i])
            per[name]["delay"].append(transfer(x[G:G + F], template, amplitude)["delay_samples"])
            per[name]["gain"].append(float(frames[i]["evidence"]["ch1" if name == "IN1" else "ch2"]["gain"]))
            per[name]["post_rms_mv"].append(float(np.std(x[G + F:]) * V * 1e3))
    lags2 = [f["evidence"]["ch2"]["origin_lag"] for f in frames]
    written = [f["evidence"]["written_after_trigger"] for f in frames]
    analysis["repeat"] = {
        "frames": n_frames, "ch2_integer_lags": lags2, "written_after_trigger": written,
        "same_trigger_all": all(f["evidence"]["same_trigger"] for f in frames),
        "finite_burst_all": all(f["finite_burst_complete"] for f in frames),
        **{f"{name}_{k}": {"values": v, "mean": float(np.mean(v)), "std": float(np.std(v)),
                           "min": float(np.min(v)), "max": float(np.max(v))}
           for name in per for k, v in per[name].items()},
    }
    ev = frame["evidence"]
    analysis["board"] = {"trigger_pointer": ev["trigger_pointer"], "written_after_trigger": ev["written_after_trigger"],
                         "programmed_samples": F + ev["post_samples"]}
    (run / "coil_frame_analysis.json").write_text(json.dumps(analysis, indent=2))

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({"font.family": ["Sukhumvit Set", "DejaVu Sans"], "font.size": 10,
                         "axes.spines.top": False, "axes.spines.right": False, "axes.unicode_minus": False})
    ink, c2, c1, simc, grey = "#1d2430", "#0f6e8c", "#c2571a", "#7a7a7a", "#b9c0c8"
    rows_extra = 1 if n_frames > 1 else 0
    fig = plt.figure(figsize=(15, 13.5 + 3.4 * rows_extra))
    gs = fig.add_gridspec(4 + rows_extra, 2, height_ratios=[1.0, 1.0, 1.0] + [0.9] * rows_extra + [0.95],
                          hspace=0.62, wspace=0.22)
    when = status["board_log"] and run.name[:15]
    count = "ONE FINITE FRAME" if n_frames == 1 else f"{n_frames} FINITE FRAMES, ONE PER BOARD JOB"
    fig.suptitle(f"Board A · PRISM COIL · OUT1 ONLY · {count} (not a loopback HIL result)",
                 x=0.06, ha="left", fontsize=15, weight="bold", color=ink)
    fig.text(0.06, 0.925,
             f"วัดจริง {when} UTC · ตั้ง {amplitude * 1e3:.1f} mV (vmax {vmax * 1e3:.0f} mV, DAC แย่สุด "
             f"{frame['worst_case_dac_peak_v'] * 1e3:.0f} mV) · {band_text}\n"
             "สายแบบรอบ C/D: OUT1 → Y → ขดลวดส่ง + IN2, IN1 = Donut, OUT2 ไม่ได้ต่อ · "
             "แรงดันตามสเกล LV ปกติ (1 V ต่อ 8192 codes) ยังไม่สอบเทียบ",
             fontsize=10, color=ink)

    t_ms = (np.arange(G + 2 * F) - G) / FS * tk
    ax = fig.add_subplot(gs[0, :])
    ax.axvspan(t_ms[0], 0, color="#eef1f4")
    ax.axvspan(F / FS * tk, t_ms[-1], color="#eef1f4")
    ax.plot(t_ms, measured["IN2"] * V * 1e3, color=c2, lw=0.5, label="IN2 วัดจริง (reference ที่ Y)")
    ax.plot(t_ms, measured["IN1"] * V * 1e3, color=c1, lw=0.5, alpha=0.85, label="IN1 วัดจริง (ขดลวดรับ Donut)")
    ax.set_xlim(t_ms[0], t_ms[-1])
    ax.set_xlabel(f"เวลาหลัง trigger ({tu})")
    ax.set_ylabel("mV")
    ax.set_title(f"ทั้ง record: guard 256 samples · เฟรม {F / FS * tk:.4g} {tu} · หลังเฟรม {F / FS * tk:.4g} {tu} "
                 "(แรเงา = ช่วงที่ควรเงียบ)",
                 loc="left", weight="bold", color=ink)
    a2 = analysis["channels"]["IN2"]
    a1 = analysis["channels"]["IN1"]
    ax.text(0.995, 0.06, f"RMS หลังเฟรม: IN2 {a2['post_rms_mv'] * 1e3:.0f} µV, IN1 {a1['post_rms_mv'] * 1e3:.0f} µV "
            f"(ในเฟรม {a2['body_rms_mv']:.1f} / {a1['body_rms_mv']:.1f} mV) → burst จบเอง",
            transform=ax.transAxes, ha="right", fontsize=9, color=ink)
    for line in ax.legend(frameon=False, loc="upper right", fontsize=9, ncol=2).get_lines():
        line.set_linewidth(2.5)

    lag2 = analysis["channels"]["IN2"]["shift_used_samples"]
    n = np.arange(-24, max(72, lag2 + 60))
    ax = fig.add_subplot(gs[1, 0])
    g2 = a2["gain_v_per_setting_v"]
    sim0 = np.where(n >= 0, template[np.clip(n, 0, F - 1)], 0.0) * amplitude * g2 * 1e3
    simL = np.where(n >= lag2, template[np.clip(n - lag2, 0, F - 1)], 0.0) * amplitude * g2 * 1e3
    ax.axvline(0, color=grey, lw=1)
    ax.plot(n, sim0, color=simc, ls="--", lw=1.2, label="จำลอง: เริ่มที่ trigger (lag 0)")
    ax.plot(n, simL, color=simc, lw=1.2, label=f"จำลอง เลื่อน +{lag2} samples")
    ax.plot(n, measured["IN2"][G + n] * V * 1e3, "o", ms=3.2, color=c2, label="IN2 วัดจริง")
    ax.set_xlabel("sample หลัง trigger pointer")
    ax.set_ylabel("mV")
    ax.set_title(f"จุดเริ่มเฟรม: วัดได้ช้ากว่า trigger {a2['phase_delay_samples']:.2f} samples "
                 f"({a2['phase_delay_us']:.1f} µs)", loc="left", weight="bold", color=ink)
    ax.legend(frameon=False, fontsize=8.5, loc="lower left")

    ax = fig.add_subplot(gs[1, 1])
    k0 = 16 * 512
    m = np.arange(k0, k0 + 512)
    ref2 = np.roll(template, lag2)[m] * amplitude * g2 * 1e3
    lag1 = analysis["channels"]["IN1"]["shift_used_samples"]
    g1 = a1["gain_v_per_setting_v"]
    ref1 = np.roll(template, lag1)[m] * amplitude * g1 * 1e3
    tm = m / FS * tk
    ax.plot(tm, ref2, color=simc, lw=2.2, alpha=0.5, label="จำลอง (template × ตั้ง × gain ที่ fit)")
    ax.plot(tm, measured["IN2"][G + m] * V * 1e3, color=c2, lw=0.9, label="IN2 วัดจริง")
    ax.plot(tm, ref1, color=simc, lw=2.2, alpha=0.5)
    ax.plot(tm, measured["IN1"][G + m] * V * 1e3, color=c1, lw=0.9, label="IN1 วัดจริง")
    ax.set_xlabel(tu)
    ax.set_ylabel("mV")
    ax.set_title(f"chirp ที่ 17 จาก 32: ความเหมือนหลังเลื่อน IN2 {a2['corr_after_shift']:.3f}, "
                 f"IN1 {a1['corr_after_shift']:.3f}", loc="left", weight="bold", color=ink)
    ax.legend(frameon=True, framealpha=0.9, edgecolor="none", fontsize=8.5, loc="lower center",
              bbox_to_anchor=(0.5, -0.42), ncol=3)

    ax = fig.add_subplot(gs[2, 0])
    for name, color in (("IN2", c2), ("IN1", c1)):
        ax.plot(tf[name]["f"] / fk, np.abs(tf[name]["H"]), ".", ms=3, color=color, label=f"{name} วัดจริง")
    sim_g = {name: sim["evidence"]["ch1" if name == "IN1" else "ch2"]["gain"] for name in ("IN1", "IN2")}
    for name, color in (("IN2", c2), ("IN1", c1)):
        ax.axhline(sim_g[name], color=color, ls=":", lw=1.2)
        ax.text(BAND_HZ[1] * 1.22 / fk, sim_g[name] + 0.03, f"บอร์ดจำลอง {name} {sim_g[name]:.2f}", va="bottom", ha="right",
                fontsize=8, color=color, clip_on=True)
    ax.axhline(1.0, color=simc, ls="--", lw=1)
    ax.text(BAND_HZ[1] * 1.22 / fk, 1.03, "จำลองต่อตรง koff 1", va="bottom", ha="right", fontsize=8, color=simc, clip_on=True)
    ax.set_xlim(BAND_HZ[0] * 0.77 / fk, BAND_HZ[1] * 1.22 / fk)
    top = max(2.0, 1.1 * max(sim_g.values()), 1.1 * max(float(np.abs(tf[k]["H"]).max()) for k in tf))
    low = min(float(np.abs(tf[k]["H"]).min()) for k in tf)
    if top / max(low, 1e-6) > 30:
        ax.set_yscale("log")
        ax.set_ylim(max(low * 0.7, 1e-4), top)
    else:
        ax.set_ylim(0, top)
    ax.set_xlabel(f"ความถี่ ({fu})")
    ax.set_ylabel("|IN / แรงดันที่ตั้ง| (V/V)")
    ax.set_title("ขนาดการส่งผ่านต่อความถี่ (วัดจริง เทียบค่าที่บอร์ดจำลองสมมุติ)", loc="left", weight="bold",
                 color=ink)
    ax.legend(frameon=False, fontsize=8.5, loc="upper left")

    ax = fig.add_subplot(gs[2, 1])
    for name, color in (("IN2", c2), ("IN1", c1)):
        deg = np.degrees(tf[name]["phase"])
        ax.plot(tf[name]["f"] / fk, deg, ".", ms=3, color=color,
                label=f"{name} วัดจริง (ความชัน = {analysis['channels'][name]['phase_delay_samples']:.2f} samples)")
    ax.axhline(0, color=simc, ls="--", lw=1)
    ax.text(0.99, 0, "จำลอง: 0°", color=simc, fontsize=8, ha="right", va="bottom",
            transform=ax.get_yaxis_transform(), clip_on=True)
    ax.set_xlabel(f"ความถี่ ({fu})")
    ax.set_ylabel("เฟส (องศา)")
    ax.set_title("เฟสการส่งผ่าน: ความชันคือ delay จาก trigger ถึงสัญญาณ", loc="left", weight="bold", color=ink)
    ax.legend(frameon=False, fontsize=8.5, loc="lower left")

    if n_frames > 1:
        idx = np.arange(1, n_frames + 1)
        ax = fig.add_subplot(gs[3, 0])
        for name, color in (("IN2", c2), ("IN1", c1)):
            d = np.asarray(per[name]["delay"])
            ax.plot(idx, d, "o-", ms=4, lw=1, color=color,
                    label=f"{name}: {d.mean():.3f} ± {d.std():.3f} samples (min–max {d.min():.3f}–{d.max():.3f})")
        ax.axhline(0, color=simc, ls="--", lw=1)
        ax.text(0.99, 0, "จำลอง: 0", ha="right", va="bottom", color=simc, fontsize=8,
                transform=ax.get_yaxis_transform(), clip_on=True)
        ax.set_xlabel("เฟรมที่")
        ax.set_ylabel("delay จากความชันเฟส (samples)")
        ax.set_title(f"ทำซ้ำ {n_frames} เฟรม: delay จาก trigger ถึงสัญญาณ", loc="left", weight="bold", color=ink)
        ax.legend(frameon=True, framealpha=0.9, edgecolor="none", fontsize=8.5, loc="best")
        ax = fig.add_subplot(gs[3, 1])
        g = np.asarray(per["IN2"]["gain"])
        ax.plot(idx, g, "o-", ms=4, lw=1, color=c2, label=f"IN2 V/V: {g.mean():.4f} ± {g.std():.4f}")
        g1 = np.asarray(per["IN1"]["gain"])
        ax.plot(idx, g1, "o-", ms=4, lw=1, color=c1, label=f"IN1 V/V: {g1.mean():.4f} ± {g1.std():.4f}")
        ax.set_xlabel("เฟรมที่")
        ax.set_ylabel("V ต่อ V ที่ตั้ง (std ของเฟรม)")
        ax.set_ylim(0, 1.15 * max(1.0, float(g.max()), float(g1.max())))
        uniq_w = sorted({tuple(w) for w in written})
        ax.set_title(f"ระดับต่อเฟรม · written {[w[0] for w in uniq_w]}", loc="left",
                     weight="bold", color=ink, fontsize=10)
        ax.legend(frameon=False, fontsize=8.5, loc="lower right")

    ax = fig.add_subplot(gs[3 + rows_extra, :])
    ax.axis("off")
    sev, mev = sim["evidence"], frame["evidence"]
    corrs = [f["evidence"]["ch2"]["shape_corr"] for f in frames]
    ref_gains = [f["evidence"]["ch2"]["gain"] for f in frames]
    rows = [
        ("รายการ", "บอร์ดจำลอง (fake_rp)", "Board A วัดจริง", "ชนิด"),
        ("เอาต์พุตที่เปิด", str(sev["board"]["outputs_requested"]), str(mev["board"]["outputs_requested"]), "readback"),
        ("lag ของ IN2 จาก trigger pointer (ค้น ±8 samples)", str(sev["ch2"]["origin_lag"]),
         ", ".join(f"{v} ({lags2.count(v)}/{n_frames})" for v in sorted(set(lags2))), "วัด"),
        ("delay IN2 จากความชันเฟส (samples, ทุกเฟรม)", "0",
         f"{np.mean(per['IN2']['delay']):.3f} ± {np.std(per['IN2']['delay']):.3f}", "คำนวณจากที่วัด"),
        ("ความเหมือนรูปคลื่น IN2 (ที่ lag ดีสุด, ต่ำสุด–สูงสุด)", f"{sev['ch2']['shape_corr']:.3f}",
         f"{min(corrs):.3f}–{max(corrs):.3f}", "วัด"),
        ("samples ที่เขียนหลัง trigger / ที่ตั้งไว้", f"{sev['written_after_trigger'][0]} / {F + sev['post_samples']}",
         f"{min(w[0] for w in written)}–{max(w[0] for w in written)} / {F + mev['post_samples']}", "วัด"),
        ("trigger pointer สองช่องตรงกัน (ทุกเฟรม)", str(sev["same_trigger"]), str(analysis["repeat"]["same_trigger_all"]), "วัด"),
        ("หลังเฟรมเงียบ (finite burst, ทุกเฟรม)", str(sim["finite_burst_complete"]), str(analysis["repeat"]["finite_burst_all"]), "วัด"),
        ("IN2 ต่อแรงดันที่ตั้ง (V/V, เฉลี่ย ± std)", f"{sev['ch2']['gain']:.2f} (สมมุติ 0.88×2)",
         f"{np.mean(ref_gains):.2f} ± {np.std(ref_gains):.2f}",
         "คำนวณจากที่วัด"),
        ("frame origin ผ่านเกณฑ์ ±1 sample (จำนวนเฟรม)", "1/1" if sim["frame_origin_verified"] else "0/1",
         f"{sum(f['frame_origin_verified'] for f in frames)}/{n_frames}", "เกณฑ์"),
        ("ปิดเอาต์พุตแล้วอ่านกลับ", str(sim["outputs_off_confirmed"]), str(status["outputs_off_confirmed"]), "readback"),
    ]
    table = ax.table(cellText=rows[1:], colLabels=rows[0], loc="center", cellLoc="left",
                     colWidths=[0.36, 0.22, 0.22, 0.12])
    table.auto_set_font_size(False)
    table.set_fontsize(9.5)
    table.scale(1, 1.3)
    for (r, c), cell in table.get_celld().items():
        cell.set_edgecolor("#d5dbe1")
        if r == 0:
            cell.set_text_props(weight="bold", color=ink)
            cell.set_facecolor("#eef1f4")
        elif c == 2 and rows[r][1].split(" ")[0] != rows[r][2].split(" ")[0]:
            cell.set_text_props(weight="bold", color="#a33b10")
    ax.set_title("สิ่งที่บอร์ดจำลองสมมุติไว้ กับสิ่งที่บอร์ดจริงทำ (ตัวหนาสีส้ม = ต่างกัน)", loc="left",
                 weight="bold", color=ink, pad=28)

    out = run / "coil_frame_vs_sim.png"
    fig.savefig(out, dpi=130, bbox_inches="tight")
    print(out)
    print(json.dumps(analysis, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1])))
