"""Local recording format, replay, dashboard snapshot and publication plots."""

import json
from pathlib import Path
from datetime import datetime
from tempfile import mkdtemp
from zipfile import ZipFile

import numpy as np

from .core import GRID, DF, DR, Scene, analyze, validate


def json_text(obj):
    return json.dumps(obj, allow_nan=False, indent=2)


def folder(root, mode):
    root = Path(root)
    root.mkdir(exist_ok=True, parents=True)
    return Path(
        mkdtemp(dir=root, prefix=datetime.now().strftime(f"%Y%m%d-%H%M%S-{mode}-"))
    )


def replay(path):
    """Accept our self-contained format and the exact starter array schema."""
    with ZipFile(path) as archive:
        if sum(entry.file_size for entry in archive.infolist()) > 8_000_000:
            raise ValueError("Recording exceeds one frame")
    with np.load(path, allow_pickle=False) as file:
        a = {k: file[k] for k in file.files}
    legacy = {"in1", "in2", "background", "out1", "out2", "leak_only"}
    meta: dict
    if set(a) == legacy:
        # The supplied starter has one shared IN1 and no embedded scene.
        meta = dict(
            grid=GRID,
            scene=None,
            source="SIMULATION",
            dropped_samples=None,
            background_reference="starter shared IN1",
        )
        a["background_in1"] = a["in1"].copy()
    else:
        if "metadata" not in a:
            raise ValueError("Expected PRISM-R metadata or a starter frame")
        meta = json.loads(a.pop("metadata").item())
        if not isinstance(meta, dict) or meta.get("grid") != GRID:
            raise ValueError("Incompatible sampling or processing grid")
        if meta.get("source") not in (
            "SIMULATION",
            "MOCK",
            "WIRED LOOPBACK WITH SYNTHETIC ECHO",
        ):
            raise ValueError("Unknown recording provenance")
        if meta.get("dropped_samples") not in (0, None):
            raise ValueError("Cannot replay a frame with sample loss")
    for name in ("in1", "in2", "background", "background_in1"):
        if name not in a:
            raise ValueError(f"Missing {name}")
        validate(a[name], name)
    scene = Scene.parse(meta["scene"]) if meta.get("scene") is not None else None
    data = analyze(a, scene, "REPLAY / " + meta["source"], meta.get("dropped_samples"))
    return a, data, meta


def html(data, presets=None):
    template = Path(__file__).with_name("dashboard.html").read_text()
    template = template.replace(
        "__PRESETS__", json.dumps(presets or {}, allow_nan=False).replace("<", r"<")
    )
    return template.replace(
        "__INITIAL_DATA__", json.dumps(data, allow_nan=False).replace("<", r"\u003c")
    )


def save(out, a, data, meta):
    np.savez_compressed(out / "frame.npz", **a, metadata=json_text(meta))
    (out / "config.json").write_text(json_text(meta))
    report = {
        "mode": data["label"],
        "metrics": data["metrics"],
        "truth": data["scene"],
        "normalization": "dB relative to raw map maximum",
    }
    for name in ("raw", "corrected"):
        report[name] = {k: data[name][k] for k in ("peaks", "errors")}
    (out / "summary.json").write_text(json_text(report))
    draw(out / "Range-Doppler.png", data)
    (out / "dashboard.html").write_text(html(data))
    return report


def draw(path, data):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    r = np.asarray(data["range_m"])
    f = data["doppler_hz"]
    ink, teal, amber = "#112c42", "#006b69", "#ad5318"
    fig = plt.figure(figsize=(12, 8), facecolor="#f2f6f8")
    fig.text(
        0.07,
        0.932,
        "PRISM-R   /   Range–Doppler",
        fontsize=21,
        weight="bold",
        color=ink,
    )
    fig.text(
        0.935, 0.938, data["label"], ha="right", fontsize=11, weight="bold", color=teal
    )
    fig.text(
        0.07,
        0.887,
        "32 × 512 samples     /     488.28125 kSa/s     /     256× time stretch     /     40 MHz virtual sweep",
        color=ink,
    )
    ext = (r[0] - DR / 32, r[-1] + DR / 32, f[0] - DF / 8, f[-1] + DF / 8)
    for i, (key, title) in enumerate(
        (("raw", "Raw"), ("corrected", "After coherent subtraction"))
    ):
        ax = fig.add_axes((0.075 + 0.42 * i, 0.488, 0.395, 0.325))
        ax.imshow(
            data[key]["heat"],
            extent=ext,
            origin="lower",
            aspect="auto",
            cmap="inferno",
            vmin=-55,
            vmax=0,
            interpolation="nearest",
        )
        ax.set_title(title, loc="left", fontsize=13, color=ink, weight="bold")
        ax.set_xlabel("Virtual range (m)")
        if not i:
            ax.set_ylabel("Injected Doppler (Hz)")
        else:
            ax.tick_params(labelleft=False)
        for p in data[key]["peaks"]:
            if r[0] <= p["range_m"] <= r[-1]:
                ax.scatter(
                    p["range_m"],
                    p["doppler_hz"],
                    s=105,
                    edgecolor="white",
                    facecolor="none",
                    lw=1,
                )
    bar = fig.colorbar(
        fig.axes[0].images[0], cax=fig.add_axes((0.902, 0.488, 0.014, 0.325))
    )
    bar.set_label("dB relative to raw maximum")
    ax = fig.add_axes((0.075, 0.145, 0.82, 0.226))
    ax.set_title(
        "Static returns at 0 Hz", loc="left", color=ink, weight="bold", fontsize=13
    )
    if data["scene"] and data["scene"]["ceiling_amp"]:
        c = data["scene"]["ceiling"]
        ax.axvspan(2, 2.5, color="#d6e9f4")
        ax.axvline(
            c, ls=":", lw=1.6, c="#125486", label=f"Input {c:.2f} m  (band 2–2.5 m)"
        )
    for key, col, lab in (
        ("raw", amber, "Raw"),
        ("corrected", teal, "After subtraction"),
    ):
        ax.plot(r, data[key]["profile"], lw=2.3, color=col, label=lab)
    ax.set(
        xlim=(-3, 13),
        ylim=(-55, 4),
        ylabel="Relative level (dB)",
        xlabel="Virtual range (m)",
    )
    ax.grid(axis="y", alpha=0.3)
    ax.legend(frameon=False, fontsize=9, loc="upper right")
    fig.text(
        0.075,
        0.037,
        "Circles mark detected maxima. Negative range is a signed delay offset.    |    Nominal bins  3.7474 m  ×  29.8023 Hz    |    Hann on both axes",
        fontsize=9,
        color=ink,
    )
    fig.savefig(path, dpi=180)
    plt.close(fig)
