"""PRISM-R board agent: finite AWG-triggered loopback or PRISM coil stream on Board A.

This file runs ON the Red Pitaya.  The Mac sends it over ssh stdin and the board runs
it from memory, so nothing is written to the board's disk.  It uses only the
standard library and numpy and never imports ``radar_phase2``.

Order of a frame, each step failing closed:
identity (hostname + eth0 MAC named by the job) -> no other owner (SCPI, systemd jobs, PRISM or
Jupyter processes, port 5000) -> the stock FPGA image (loader name and osc UIO devices; an app's own
bitstream stays loaded after the app stops) -> request limits (amplitude, approval, waveforms)
-> rp API names present -> board locks -> deadline armed -> ``rp_Init`` (resets the
generator and acquisition) -> both channels: 16384-point ARB, BURST, 1 period,
1 repetition, init and last value 0, offset 0, read back with outputs still off ->
AXI acquisition at decimation 256 armed on the AWG trigger, read back -> outputs on
-> one trigger for both channels -> wait for the frame -> outputs off -> read a
guarded record around the trigger pointer.  ``finally``: both outputs off and read
back, generator reset, read back again, acquisition stopped, API released.

A frame ends after one table period (33.55 ms), a stream after at most 210. The FPGA holds the last
value 0, so a dead host or LAN cannot keep the outputs transmitting.  The deadline
(SIGALRM) interrupts a stuck Python call; a stuck C call needs the ``timeout -s
KILL`` wrapper the Mac puts around this program, and a hung Linux needs the
board's hardware watchdog (RuntimeWatchdogUSec=30s on Board A, read 2026-12-18).

Modes: ``check`` (no rp call at all, only names), ``off`` (outputs off + read back),
``dry`` (configure and read back, outputs stay off, no trigger) and ``frame``.
stream uses one finite multi-period OUT1 burst. RF tracking uses individually triggered single-period bursts at decimation 1,
with OUT1 disabled between frames. Hardware validation pending.
"""

from __future__ import annotations

import fcntl
import io
import json
import os
import re
import signal
import struct
import subprocess
import sys
import time
from typing import Any, Callable

import numpy as np

AGENT_VERSION = "2026-12-21.1"
# The board identity is not stored here: every job names the board it expects (board: host, mac),
# taken on the Mac from the untracked board_a.env.
MAC_RE = re.compile(r"([0-9a-f]{2}:){5}[0-9a-f]{2}")
FRAME = 16384
DECIMATION = 256
GUARD = 256
TABLE_RATE_HZ = 125e6 / DECIMATION / FRAME
MAX_PEAK_V = 0.050
# Owner exception of 2026-12-19, track mode only: a generator setting up to 0.30 V (as the PRISM tools
# use), with allow_high_level. The load mode cannot be read back, so the DAC may be at twice the setting;
# instead of halving, every frame stops before it leaves the board if IN1 or IN2 exceeds HEADROOM_CODES.
HIGH_PEAK_V = 0.30
HEADROOM_CODES = 6554  # 0.8 V on the nominal 1 V / 8192 codes input range
MAX_TIMEOUT_S = 0.25
MAX_DEADLINE_S = 10.0
SETTLE_S = 0.02
GEN_SETTLE_S = 0.05  # longer than one table period: an auto-fired burst ends before outputs go on
DRY_WAIT_S = 0.1
POLL_S = 0.002
STABLE_POLLS = 3
SAMPLE_RATE_HZ = 125e6 / DECIMATION
# The same chirp table at four rates: 19.5-175.8 kHz (256), 0.156-1.406 MHz (32), 0.625-5.625 MHz (8)
# and 5-45 MHz (1). Every rate below 256 radiates and needs the owner's RF approval (allow_rf).
DECIMATIONS = (DECIMATION, 32, 8, 1)

EXIT_OK, EXIT_REFUSED, EXIT_TIMEOUT, EXIT_ERROR = 0, 2, 3, 4
EXIT_STOP_UNCONFIRMED, EXIT_INTERRUPTED = 5, 6
STATUS = {
    EXIT_OK: "OK",
    EXIT_REFUSED: "REFUSED",
    EXIT_TIMEOUT: "TIMEOUT",
    EXIT_ERROR: "ERROR",
    EXIT_STOP_UNCONFIRMED: "STOP_UNCONFIRMED",
    EXIT_INTERRUPTED: "INTERRUPTED",
}

REQUIRED = (
    "RP_CH_1", "RP_CH_2", "RP_WAVEFORM_ARBITRARY", "RP_GEN_MODE_BURST",
    "RP_GEN_TRIG_SRC_INTERNAL", "RP_TRIG_SRC_AWG_PE",
    "rp_Init", "rp_Release", "rp_GenReset", "rp_GenOutEnable", "rp_GenOutDisable",
    "rp_GenOutIsEnabled", "rp_GenWaveform", "rp_GenGetWaveform", "rp_GenArbWaveformNP",
    "rp_GenMode", "rp_GenGetMode", "rp_GenBurstCount", "rp_GenGetBurstCount",
    "rp_GenBurstRepetitions", "rp_GenGetBurstRepetitions", "rp_GenSetInitGenValue",
    "rp_GenGetInitGenValue", "rp_GenBurstLastValue", "rp_GenGetBurstLastValue",
    "rp_GenFreqDirect", "rp_GenGetFreq", "rp_GenAmp", "rp_GenGetAmp", "rp_GenOffset",
    "rp_GenGetOffset", "rp_GenTriggerSource", "rp_GenGetTriggerSource",
    "rp_AcqReset", "rp_AcqStart", "rp_AcqStop", "rp_AcqSetTriggerSrc", "rp_AcqGetTriggerSrc",
    "rp_AcqAxiGetMemoryRegion", "rp_AcqAxiSetDecimationFactor", "rp_AcqAxiSetBufferBytes",
    "rp_AcqAxiSetTriggerDelay", "rp_AcqAxiEnable", "rp_AcqAxiGetWritePointer",
    "rp_AcqAxiGetWritePointerAtTrig", "rp_AcqAxiGetDataRawNP",
)
BOTH_TRIGGER = ("rp_GenTriggerOnlyBoth", "rp_GenSynchronise")
OPTIONAL = (
    "rp_GenGetUseLastSample", "rp_AcqSetAveraging", "rp_AcqGetAveraging",
    "rp_AcqAxiGetBufferFillState", "rp_AcqAxiGetDecimationFactor",
    "rp_GenSetLoadMode", "rp_GenGetLoadMode",
)
OWNER_SCRIPTS = {
    # PRISM's own refusal list (v1_capture.py OTHER_RP) and every PRISM board script
    "v1_capture.py", "mis_stream.py", "stream_probe.py", "dma_read_bench.py", "onboard_run.py",
    "fast_set.py", "fast_off.py", "prism_off.py", "v1_sine.py", "v1_set.py", "pa.py", "tk.py",
    "v1_run.sh", "mis_run.sh", "v1_sine_run.sh", "v1_sine_set.py",
}
# PRISM keeps adding board scripts (v1_sine_run.sh appeared on 2026-12-18): any v1_/mis_ script counts too.
OWNER_PREFIXES = ("v1_", "mis_")
OWNER_COMMS = {"scpi-server"}
OWNER_UNITS = ("redpitaya_scpi", "prism-onboard", "mis-t3")
OWNER_PORTS = {1001: "sdr_transceiver", 1002: "sdr_transceiver", 5000: "SCPI"}
OWNER_DIRS = ("prism-onboard.lock",)
# The bitstream this agent was verified on (Board A, OS 3.00-57, after a clean boot, read 2026-12-21).
STOCK_FPGA = "v0.94"
STOCK_UIO = ("osc@05000000", "osc_ch1@01000000", "osc_ch2@02000000")
BUSY_STATES = {"active", "activating", "reloading", "deactivating", "refreshing"}
LOCK_FILES = ("prism-r.lock", "prism-v1.lock")
GUARDED_SIGNALS = (signal.SIGALRM, signal.SIGTERM, signal.SIGINT, signal.SIGHUP)


class Refused(RuntimeError):
    """A precondition failed before or instead of transmitting."""


class AgentEnv:
    """Everything the agent touches outside the rp module, injectable for tests."""

    def __init__(
        self,
        *,
        load_rp: Callable[[], Any],
        sys_root: str = "/",
        run_cmd: Callable[[list[str]], tuple[int, str]] | None = None,
        lock_dir: str = "/run",
        arm_deadline: Callable[[float], bool] | None = None,
        disarm_deadline: Callable[[], None] | None = None,
        sleep: Callable[[float], None] = time.sleep,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        self.stream_sink: Callable | None = None
        self.record_sink: Callable | None = None
        self.load_rp = load_rp
        self.sys_root = sys_root
        self.run_cmd = run_cmd or _run_cmd
        self.lock_dir = lock_dir
        self.arm_deadline = arm_deadline or arm_alarm
        self.disarm_deadline = disarm_deadline or disarm_alarm
        self.sleep = sleep
        self.monotonic = monotonic


# ----------------------------------------------------------------- helpers
def ok(result: Any, what: str) -> tuple:
    status = result[0] if isinstance(result, (list, tuple)) else result
    if status != 0:
        raise RuntimeError(f"{what}: status {status}")
    return tuple(result[1:]) if isinstance(result, (list, tuple)) else ()


def not_supported(rp: Any, status: Any) -> bool:
    """librp answers RP_NOTS (24) for a call this board model does not support."""
    return status == getattr(rp, "RP_NOTS", 24)


def error_text(rp: Any, status: int) -> str | None:
    try:
        return str(rp.rp_GetError(status)) if hasattr(rp, "rp_GetError") else None
    except Exception:
        return None


def get(rp: Any, name: str, *args: Any) -> Any:
    values = ok(getattr(rp, name)(*args), name)
    if not values:
        raise RuntimeError(f"{name}: no value returned")
    return values[0]


def _run_cmd(cmd: list[str]) -> tuple[int, str]:
    exe = os.environ.get("PRISM_R_SYSTEMCTL", "systemctl") if cmd[0] == "systemctl" else cmd[0]
    done = subprocess.run([exe, *cmd[1:]], capture_output=True, text=True, timeout=5)
    return done.returncode, done.stdout


def _timeout(signum: int, frame: Any) -> None:
    raise TimeoutError("board-side deadline expired")


def arm_alarm(seconds: float) -> bool:
    signal.signal(signal.SIGALRM, _timeout)
    signal.setitimer(signal.ITIMER_REAL, float(seconds))
    return True


def disarm_alarm() -> None:
    signal.setitimer(signal.ITIMER_REAL, 0.0)


def _read(root: str, path: str) -> str:
    with open(os.path.join(root, path.lstrip("/")), encoding="utf-8", errors="replace") as handle:
        return handle.read()


def _mac(text: str) -> str:
    parts = text.strip().lower().split(":")
    return ":".join(p.zfill(2) for p in parts)


# --------------------------------------------------------------- pre-checks
def identity(root: str) -> dict[str, str]:
    return {
        "host": _read(root, "/proc/sys/kernel/hostname").strip(),
        "mac": _mac(_read(root, "/sys/class/net/eth0/address")),
    }


def occupants(env: AgentEnv) -> list[str]:
    reasons: list[str] = []
    try:
        _, out = env.run_cmd(["systemctl", "is-active", *OWNER_UNITS])
        states = [line.strip() for line in out.strip().splitlines()]
        if len(states) != len(OWNER_UNITS):
            reasons.append(f"unit states unreadable: {states}")
        for unit, state in zip(OWNER_UNITS, states):
            if not state or state in BUSY_STATES:
                reasons.append(f"{unit} is {state or 'unreadable'}")
        _, jobs = env.run_cmd(["systemctl", "list-jobs", "--no-legend", "--no-pager"])
        if jobs.strip():
            reasons.append("systemd jobs pending: " + " | ".join(jobs.strip().splitlines()))
    except Exception as exc:  # the state must be readable, otherwise refuse
        reasons.append(f"systemctl unavailable: {exc!r}")

    proc = os.path.join(env.sys_root, "proc")
    own = os.getpid()
    for entry in sorted(os.listdir(proc)):
        if not entry.isdigit() or int(entry) == own:
            continue
        try:
            comm = _read(env.sys_root, f"/proc/{entry}/comm").strip()
            with open(os.path.join(proc, entry, "cmdline"), "rb") as handle:
                args = [a.decode(errors="replace") for a in handle.read().split(b"\0") if a]
        except OSError:
            continue
        names = {os.path.basename(a) for a in args}
        names |= {a + ".py" for prev, a in zip(args, args[1:]) if prev == "-m"}
        if (comm in OWNER_COMMS or names & OWNER_SCRIPTS or any("ipykernel" in a for a in args)
                or any(n.startswith("rp_test_") for n in names)
                or any(n.startswith(OWNER_PREFIXES) and n.endswith((".py", ".sh")) for n in names)):
            reasons.append(f"process {entry} {comm}: {' '.join(args)[:120]}")

    try:
        listening = _listening_ports(env.sys_root)
    except OSError as exc:
        reasons.append(f"socket table unreadable: {exc!r}")
    else:
        for port in sorted(listening & set(OWNER_PORTS)):
            reasons.append(f"a program listens on port {port} ({OWNER_PORTS[port]})")
    for name in OWNER_DIRS:
        if os.path.exists(os.path.join(env.lock_dir, name)):
            reasons.append(f"PRISM lock {name} exists")
    return reasons


def fpga_state(root: str) -> str:
    try:
        return _read(root, "/sys/class/fpga_manager/fpga0/state").strip()
    except OSError:
        return "unreadable"


def fpga_image(root: str) -> dict[str, Any]:
    """Which bitstream is loaded: the name the loader wrote and the UIO devices of its overlay.

    "operating" above is true for any bitstream. An app that loads its own image (an SDR server, for one)
    leaves it in place when it stops, and the rp API then writes the stock register map into another design.
    """
    try:
        loaded: str | None = _read(root, "/tmp/loaded_fpga.inf").strip()
    except OSError:
        loaded = None
    try:
        uio: list[str] | None = sorted(os.listdir(os.path.join(root, "dev/uio")))
    except OSError:
        uio = None
    return {"loaded": loaded, "uio": uio}


def image_problems(image: dict[str, Any]) -> list[str]:
    problems = []
    if image["loaded"] != STOCK_FPGA:
        problems.append(f"/tmp/loaded_fpga.inf reads {image['loaded']!r}")
    if image["uio"] is None:
        problems.append("/dev/uio is unreadable")
    elif missing := [name for name in STOCK_UIO if name not in image["uio"]]:
        problems.append("UIO devices missing: " + ", ".join(missing))
    return problems


def _listening_ports(root: str) -> set[int]:
    ports: set[int] = set()
    for name, required in (("tcp", True), ("tcp6", False)):
        try:
            text = _read(root, f"/proc/net/{name}")
        except OSError:
            if required:
                raise
            continue
        for line in text.splitlines()[1:]:
            fields = line.split()
            if len(fields) > 3 and fields[3] == "0A":
                ports.add(int(fields[1].rsplit(":", 1)[1], 16))
    return ports


def capabilities(rp: Any) -> dict[str, Any]:
    missing = [name for name in REQUIRED if not hasattr(rp, name)]
    both = next((name for name in BOTH_TRIGGER if hasattr(rp, name)), None)
    if both is None:
        missing.append("|".join(BOTH_TRIGGER))
    return {
        "missing": missing,
        "both_trigger": both,
        "optional_present": [name for name in OPTIONAL if hasattr(rp, name)],
    }


def validate(job: dict[str, Any], arrays: dict[str, Any], mode: str, cap: float = MAX_PEAK_V) -> tuple:
    amplitude = job.get("amplitude_v")
    if not isinstance(amplitude, (int, float)) or not 0 < amplitude <= cap:
        raise Refused(f"amplitude {amplitude!r} V is outside (0, {cap}] V")
    if mode == "frame":
        if job.get("wiring_confirmed") is not True:
            raise Refused("loopback wiring has not been confirmed by the operator")
        approved = job.get("approved_vmax")
        if not isinstance(approved, (int, float)) or not 0 < approved <= cap:
            raise Refused(f"no valid output approval (approved_vmax {approved!r})")
        if amplitude > approved:
            raise Refused(f"amplitude {amplitude} V exceeds the approval {approved} V")
    timeout_s = job.get("timeout_s")
    if not isinstance(timeout_s, (int, float)) or not 0 < timeout_s <= MAX_TIMEOUT_S:
        raise Refused(f"capture timeout {timeout_s!r} s is outside (0, {MAX_TIMEOUT_S}] s")
    post = job.get("post_samples", GUARD)
    if type(post) is not int or not GUARD <= post <= FRAME:
        raise Refused(f"post_samples {post!r} is outside [{GUARD}, {FRAME}]")
    outputs = job.get("outputs", [1, 2])
    if (not isinstance(outputs, list) or not outputs or len(set(outputs)) != len(outputs)
            or any(type(n) is not int or n not in (1, 2) for n in outputs)):
        raise Refused(f"outputs {outputs!r} must list distinct channel numbers 1 and/or 2")
    decimation = job.get("decimation", DECIMATION)
    if type(decimation) is not int or decimation not in DECIMATIONS:
        # 256 plays the time-stretched chirp (19.5-175.8 kHz); 32, 8 and 1 play it faster and radiate
        raise Refused(f"decimation {decimation!r} must be one of {DECIMATIONS}")
    waves = []
    for name in ("out1", "out2"):
        if name not in arrays:
            raise Refused(f"{name} is missing")
        wave = np.asarray(arrays[name], dtype=float)
        if wave.shape != (FRAME,) or not np.all(np.isfinite(wave)) or np.max(np.abs(wave)) > 1.0:
            raise Refused(f"{name} must be {FRAME} finite samples within -1..1")
        waves.append(wave.astype(np.float32))
    return waves[0], waves[1], float(amplitude), float(timeout_s), post, tuple(outputs), decimation


def take_locks(lock_dir: str) -> list[int]:
    fds: list[int] = []
    name = ""
    try:
        for name in LOCK_FILES:
            fd = os.open(os.path.join(lock_dir, name), os.O_CREAT | os.O_RDWR, 0o644)
            fds.append(fd)
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as exc:
        for fd in fds:
            os.close(fd)
        raise Refused(f"board lock {name} is held elsewhere: {exc!r}") from None
    return fds


# ------------------------------------------------------------- board steps
def setup_generator(rp: Any, waves: tuple[np.ndarray, np.ndarray], amplitude: float,
                    table_rate: float = TABLE_RATE_HZ) -> dict[str, Any]:
    """Program both channels; return what the Hi-Z load-mode request answered per channel."""
    load_set: dict[str, Any] = {}
    ok(rp.rp_GenReset(), "GenReset")
    for ch in (rp.RP_CH_1, rp.RP_CH_2):
        ok(rp.rp_GenOutDisable(ch), "GenOutDisable")
    for label, ch, wave in zip(("ch1", "ch2"), (rp.RP_CH_1, rp.RP_CH_2), waves):
        ok(rp.rp_GenWaveform(ch, rp.RP_WAVEFORM_ARBITRARY), "GenWaveform")
        ok(rp.rp_GenArbWaveformNP(ch, np.ascontiguousarray(wave, dtype=np.float32)), "GenArbWaveformNP")
        ok(rp.rp_GenMode(ch, rp.RP_GEN_MODE_BURST), "GenMode")
        ok(rp.rp_GenBurstCount(ch, 1), "GenBurstCount")
        ok(rp.rp_GenBurstRepetitions(ch, 1), "GenBurstRepetitions")
        ok(rp.rp_GenSetInitGenValue(ch, 0.0), "GenSetInitGenValue")
        ok(rp.rp_GenBurstLastValue(ch, 0.0), "GenBurstLastValue")
        ok(rp.rp_GenFreqDirect(ch, table_rate), "GenFreqDirect")
        ok(rp.rp_GenAmp(ch, amplitude), "GenAmp")
        ok(rp.rp_GenOffset(ch, 0.0), "GenOffset")
        if hasattr(rp, "rp_GenSetLoadMode") and hasattr(rp, "RP_GEN_HI_Z"):
            status = rp.rp_GenSetLoadMode(ch, rp.RP_GEN_HI_Z)
            if not_supported(rp, status):
                # The readback below decides; an unknown mode blocks a frame (DAC level could be x2).
                load_set[label] = {"result": "not supported", "status": int(status),
                                   "text": error_text(rp, int(status))}
            else:
                ok(status, "GenSetLoadMode")
                load_set[label] = {"result": "hi-z", "status": 0}
        else:
            load_set[label] = {"result": "unavailable"}
        ok(rp.rp_GenTriggerSource(ch, rp.RP_GEN_TRIG_SRC_INTERNAL), "GenTriggerSource")
    return load_set


def generator_readback(rp: Any, amplitude: float, table_rate: float = TABLE_RATE_HZ, count: int = 1,
                       cap: float = MAX_PEAK_V) -> tuple[dict[str, Any], list[str]]:
    readback: dict[str, Any] = {}
    problems: list[str] = []
    for label, ch in (("ch1", rp.RP_CH_1), ("ch2", rp.RP_CH_2)):
        rb = {
            "enabled": bool(get(rp, "rp_GenOutIsEnabled", ch)),
            "waveform": int(get(rp, "rp_GenGetWaveform", ch)),
            "mode": int(get(rp, "rp_GenGetMode", ch)),
            "burst_count": int(get(rp, "rp_GenGetBurstCount", ch)),
            "repetitions": int(get(rp, "rp_GenGetBurstRepetitions", ch)),
            "init_v": float(get(rp, "rp_GenGetInitGenValue", ch)),
            "last_v": float(get(rp, "rp_GenGetBurstLastValue", ch)),
            "freq_hz": float(get(rp, "rp_GenGetFreq", ch)),
            "amp_v": float(get(rp, "rp_GenGetAmp", ch)),
            "offset_v": float(get(rp, "rp_GenGetOffset", ch)),
            "trigger_source": int(get(rp, "rp_GenGetTriggerSource", ch)),
        }
        if hasattr(rp, "rp_GenGetUseLastSample"):
            rb["use_last_sample"] = bool(get(rp, "rp_GenGetUseLastSample", ch))
        if hasattr(rp, "rp_GenGetLoadMode") and hasattr(rp, "RP_GEN_HI_Z"):
            answer = rp.rp_GenGetLoadMode(ch)
            status = answer[0] if isinstance(answer, (list, tuple)) else answer
            rb["load_mode"] = ("not supported" if not_supported(rp, status)
                               else int(get(rp, "rp_GenGetLoadMode", ch)))
        else:
            rb["load_mode"] = "unavailable"
        readback[label] = rb
        want = [
            (not rb["enabled"], "output enabled before the trigger"),
            (rb["waveform"] == int(rp.RP_WAVEFORM_ARBITRARY), f"waveform {rb['waveform']}"),
            (rb["mode"] == int(rp.RP_GEN_MODE_BURST), f"mode {rb['mode']}"),
            (rb["burst_count"] == (count if label == "ch1" else 1), f"burst count {rb['burst_count']}"),
            (rb["repetitions"] == 1, f"repetitions {rb['repetitions']}"),
            (abs(rb["init_v"]) <= 1e-6, f"init value {rb['init_v']}"),
            (abs(rb["last_v"]) <= 1e-6, f"last value {rb['last_v']}"),
            (rb.get("use_last_sample") is not True, "use-last-sample is on"),
            (rb["load_mode"] in ("unavailable", "not supported") or rb["load_mode"] == int(rp.RP_GEN_HI_Z),
             f"load mode {rb['load_mode']} (want Hi-Z)"),
            (abs(rb["freq_hz"] / table_rate - 1) <= 2e-6, f"frequency {rb['freq_hz']}"),
            (abs(rb["amp_v"] - amplitude) <= 1e-6 and rb["amp_v"] <= cap + 1e-6,
             f"amplitude {rb['amp_v']}"),
            (abs(rb["offset_v"]) <= 1e-6, f"offset {rb['offset_v']}"),
            (rb["trigger_source"] == int(rp.RP_GEN_TRIG_SRC_INTERNAL),
             f"trigger source {rb['trigger_source']}"),
        ]
        problems += [f"{label}: {text}" for good, text in want if not good]
    return readback, problems


def setup_acquisition(rp: Any, env: AgentEnv, meta: dict[str, Any], post: int,
                      decimation: int = DECIMATION) -> int:
    ok(rp.rp_AcqReset(), "AcqReset")
    if hasattr(rp, "rp_AcqSetAveraging"):
        ok(rp.rp_AcqSetAveraging(True), "AcqSetAveraging")
        if hasattr(rp, "rp_AcqGetAveraging"):
            meta["averaging"] = bool(get(rp, "rp_AcqGetAveraging"))
    start, size = (int(v) for v in ok(rp.rp_AcqAxiGetMemoryRegion(), "AcqAxiGetMemoryRegion")[:2])
    half = (size // 2) // 4096 * 4096
    ring = half // 2
    if ring < GUARD + FRAME + post + 2 * GUARD:
        raise Refused(f"AXI region of {size} bytes is too small")
    ok(rp.rp_AcqAxiSetDecimationFactor(decimation), "AcqAxiSetDecimationFactor")
    if hasattr(rp, "rp_AcqAxiGetDecimationFactor"):
        meta["decimation_readback"] = int(get(rp, "rp_AcqAxiGetDecimationFactor"))
        if meta["decimation_readback"] != decimation:
            raise Refused(f"decimation reads back {meta['decimation_readback']}")
    ok(rp.rp_AcqAxiSetBufferBytes(rp.RP_CH_1, start, half), "AcqAxiSetBufferBytes 1")
    ok(rp.rp_AcqAxiSetBufferBytes(rp.RP_CH_2, start + half, half), "AcqAxiSetBufferBytes 2")
    for ch in (rp.RP_CH_1, rp.RP_CH_2):
        ok(rp.rp_AcqAxiSetTriggerDelay(ch, FRAME + post), "AcqAxiSetTriggerDelay")
        ok(rp.rp_AcqAxiEnable(ch, True), "AcqAxiEnable")
    ok(rp.rp_AcqStart(), "AcqStart")
    env.sleep(SETTLE_S)
    ok(rp.rp_AcqSetTriggerSrc(rp.RP_TRIG_SRC_AWG_PE), "AcqSetTriggerSrc")
    source = int(get(rp, "rp_AcqGetTriggerSrc"))
    meta["trigger_source_ok"] = source == int(rp.RP_TRIG_SRC_AWG_PE)
    if not meta["trigger_source_ok"]:
        raise Refused(f"acquisition trigger source reads back {source}")
    meta["ring_samples"] = ring
    return ring


def pointers(rp: Any) -> tuple[int, int]:
    return (int(get(rp, "rp_AcqAxiGetWritePointer", rp.RP_CH_1)),
            int(get(rp, "rp_AcqAxiGetWritePointer", rp.RP_CH_2)))


def frame_complete(rp: Any, history: list[Any]) -> bool:
    """Fill state when the API has it; otherwise pointers unchanged over STABLE_POLLS reads."""
    if hasattr(rp, "rp_AcqAxiGetBufferFillState"):
        return all(bool(get(rp, "rp_AcqAxiGetBufferFillState", ch)) for ch in (rp.RP_CH_1, rp.RP_CH_2))
    history.append(pointers(rp))
    return len(history) >= STABLE_POLLS and len(set(history[-STABLE_POLLS:])) == 1


def read_record(rp: Any, ch: Any, start: int, ring: int, post: int) -> np.ndarray:
    total = GUARD + FRAME + post
    first = min(total, ring - start)
    head = np.zeros(first, dtype=np.int16)
    ok(rp.rp_AcqAxiGetDataRawNP(ch, start, head), "AcqAxiGetDataRawNP")
    if first == total:
        return head
    tail = np.zeros(total - first, dtype=np.int16)
    ok(rp.rp_AcqAxiGetDataRawNP(ch, 0, tail), "AcqAxiGetDataRawNP wrap")
    return np.concatenate([head, tail])


def outputs_off(rp: Any, warnings: list[str]) -> tuple[bool, list[Any]]:
    """Disable both outputs, read back, reset, disable again, read back.

    Confirmed only when the final read-back shows both outputs off; a first
    read-back that still shows an output on is kept as a warning.
    """
    channels = (rp.RP_CH_1, rp.RP_CH_2)

    def disable() -> None:
        for ch in channels:
            try:
                ok(rp.rp_GenOutDisable(ch), "GenOutDisable")
            except Exception as exc:
                warnings.append(f"disable failed: {exc!r}")

    def read() -> list[Any]:
        states: list[Any] = []
        for ch in channels:
            try:
                states.append(bool(get(rp, "rp_GenOutIsEnabled", ch)))
            except Exception:
                states.append(None)
        return states

    disable()
    first = read()
    if first != [False, False]:
        warnings.append(f"outputs still read {first} after disable")
    try:
        ok(rp.rp_GenReset(), "GenReset")
    except Exception as exc:
        warnings.append(f"reset failed: {exc!r}")
    disable()
    final = read()
    return final == [False, False], first + final


_DEFERRED: list[int] = []


def _defer(signum: int, frame: Any) -> None:
    _DEFERRED.append(int(signum))


def _block_signals() -> Any:
    """Hold SIGALRM/TERM/INT/HUP while outputs are switched off.

    The mask blocks them in this thread only. A process-directed signal can still land on another
    thread that does not block it (numpy and BLAS start such threads), and Python then runs the handler
    here anyway, mid-cleanup. So the handlers are also replaced by a recorder until cleanup is done.
    """
    _DEFERRED.clear()
    try:  # the mask first, in one call, as before: this thread is covered at once
        mask = signal.pthread_sigmask(signal.SIG_BLOCK, GUARDED_SIGNALS)
    except (AttributeError, ValueError, OSError):
        mask = None
    handlers: dict[int, Any] = {}
    for sig in GUARDED_SIGNALS:
        try:
            handlers[int(sig)] = signal.signal(sig, _defer)
        except (ValueError, OSError):  # not the main thread: the mask is all there is
            pass
    return mask, handlers


def _drop_pending_and_unblock(state: Any) -> list[int]:
    """Discard signals that arrived during cleanup (it is complete), restore the mask and handlers."""
    mask, handlers = state
    pending: list[int] = []
    if mask is not None:
        pending = [int(s) for s in signal.sigpending() if s in GUARDED_SIGNALS]
        for sig in pending:
            try:
                signal.signal(sig, signal.SIG_IGN)
            except (ValueError, OSError):
                pass
        signal.pthread_sigmask(signal.SIG_SETMASK, mask)
    for sig, handler in handlers.items():
        signal.signal(sig, handler)
    return sorted(set(pending) | set(_DEFERRED))


# ------------------------------------------------------------------ the job
def run_job(job: dict[str, Any], arrays: dict[str, Any], env: AgentEnv) -> tuple[int, dict[str, Any], dict[str, np.ndarray]]:
    mode = job.get("mode")
    meta: dict[str, Any] = {
        "agent_version": AGENT_VERSION, "mode": mode, "label": job.get("label"),
        "reasons": [], "outputs_ever_enabled": False, "outputs_off_confirmed": None,
        "deadline_armed": False, "filled": False, "warnings": [],
    }
    out: dict[str, np.ndarray] = {}
    state: dict[str, Any] = {"rp": None, "touched": False, "fds": []}
    code = EXIT_ERROR
    try:
        code = _body(job, arrays, env, meta, out, state)
    except Refused as exc:
        code, meta["error"] = EXIT_REFUSED, str(exc)
    except TimeoutError as exc:
        code, meta["error"] = EXIT_TIMEOUT, str(exc)
    except (KeyboardInterrupt, SystemExit) as exc:
        code, meta["error"] = EXIT_INTERRUPTED, repr(exc)
    except Exception as exc:
        code, meta["error"] = EXIT_ERROR, repr(exc)
    finally:
        old_mask = _block_signals()
        try:
            try:
                disarm_alarm()
                env.disarm_deadline()
            except BaseException:
                pass
            rp = state["rp"]
            if state["touched"] and rp is not None:
                confirmed, states = outputs_off(rp, meta["warnings"])
                meta["outputs_off_confirmed"], meta["outputs_readback"] = confirmed, states
                for call, args in (("rp_AcqStop", ()), ("rp_AcqAxiEnable", (rp.RP_CH_1, False)),
                                   ("rp_AcqAxiEnable", (rp.RP_CH_2, False)), ("rp_Release", ())):
                    try:
                        getattr(rp, call)(*args)
                    except Exception:
                        pass
                if not confirmed:
                    code = EXIT_STOP_UNCONFIRMED
            for fd in state["fds"]:
                os.close(fd)
        finally:
            meta["signals_during_cleanup"] = _drop_pending_and_unblock(old_mask)
    meta["exit"], meta["status"] = code, STATUS[code]
    return code, meta, out


# The full acquisition fits inside each AXI ring. Only the read index wraps.
# An independent hardware period count limits OUT1 even if SSH disappears.
STREAM_MAX = 210
RF_MAX = 56
RF_PERIOD = .125
STREAM_HEADER = struct.Struct("<4sId")


def send_dma_frame(index, elapsed, pair):
    out = sys.stdout.buffer
    out.write(STREAM_HEADER.pack(b"DMA1", index, elapsed))
    out.write(pair.astype("<i2", copy=False).tobytes())
    out.flush()


def read_codes(rp, ch, pos, ring, count):
    data = np.empty(count, dtype=np.int16)
    first = min(count, ring - pos)
    ok(rp.rp_AcqAxiGetDataRawNP(ch, pos, data[:first]), "DMA read")
    if first < count:
        ok(rp.rp_AcqAxiGetDataRawNP(ch, 0, data[first:]), "DMA wrap")
    return data


def stream_frames(rp, env, meta, ring, count):
    channels = (rp.RP_CH_1, rp.RP_CH_2)
    expected = count * FRAME + GUARD
    if not hasattr(rp, "rp_AcqAxiGetBufferFillState"):
        raise Refused("stream needs AXI fill-state readback")
    if any(get(rp, "rp_AcqAxiGetBufferFillState", ch) for ch in channels):
        raise Refused("DMA completed before trigger")
    if any(get(rp, "rp_GenOutIsEnabled", ch) for ch in channels):
        raise Refused("output enabled during setup")
    meta.update(outputs_requested=[1], outputs_ever_enabled=True, streamed=0)
    ok(rp.rp_GenOutEnable(channels[0]), "OUT1 enable")
    if not get(rp, "rp_GenOutIsEnabled", channels[0]) or get(rp, "rp_GenOutIsEnabled", channels[1]):
        raise Refused("unexpected output state")
    trigger = meta["capabilities"]["both_trigger"]
    start = env.monotonic()
    ok(getattr(rp, trigger)(), trigger)
    env.sleep(0.005)

    def origin():
        return tuple(int(get(rp, "rp_AcqAxiGetWritePointerAtTrig", ch)) for ch in channels)

    trig = origin()
    if trig[0] != trig[1] or not 0 <= trig[0] < ring:
        raise RuntimeError("DMA channel origins differ or are outside buffer")
    meta["trigger_pointer"] = list(trig)
    last = (0, 0)
    while True:
        elapsed = env.monotonic() - start
        if elapsed > count / TABLE_RATE_HZ + 0.65:
            raise TimeoutError("DMA completion timeout")
        if origin() != trig:
            raise RuntimeError("DMA origin moved")
        done = frame_complete(rp, [])
        now = pointers(rp)
        n = tuple((p - trig[0]) % ring for p in now)
        if any(not 0 <= p < ring for p in now) or any(a < b or a > expected + 16 for a, b in zip(n, last)):
            raise RuntimeError("DMA pointer discontinuity")
        last = n
        # Board A reports up to one missing count at the tail of a completed
        # burst. Only trim the guard, never the raw frame or its index.
        if done and min(n) < expected - 1:
            raise RuntimeError("short DMA capture")
        # Leave a guard behind both write pointers, including the final frame.
        if min(n) >= (meta["streamed"] + 1) * FRAME + GUARD - 1:
            index = meta["streamed"]
            pos = (trig[0] + index * FRAME) % ring
            pair = np.stack([read_codes(rp, ch, pos, ring, FRAME) for ch in channels])
            if np.any(np.abs(pair.astype(np.int32)) >= 8100):
                raise RuntimeError("clipped stream")
            if np.std(pair[1]) < 3:
                raise RuntimeError("reference too weak")
            env.stream_sink(index, env.monotonic() - start, pair)
            meta["streamed"] += 1
        elif done:
            break
        else:
            env.sleep(POLL_S)
    if meta["streamed"] != count:
        raise RuntimeError("DMA frame count mismatch")
    post = read_codes(rp, channels[1], (trig[0] + count * FRAME) % ring, ring, GUARD - 1)
    if np.std(post[32:]) > max(3., 0.1 * np.std(pair[1])):
        raise RuntimeError("reference did not return to quiet after burst")
    meta.update(filled=True, written_after_trigger=list(last), capture_s=elapsed)
    return EXIT_OK


def rf_snapshots(rp, env, meta, count, timeout):
    """One 131 us hardware burst per update. Never stream at the raw ADC rate."""
    channels = (rp.RP_CH_1, rp.RP_CH_2)
    trigger = meta["capabilities"]["both_trigger"]
    if not hasattr(rp, "rp_AcqAxiGetBufferFillState"):
        raise Refused("RF tracking requires AXI fill-state readback")
    meta.update(outputs_requested=[1], streamed=0)
    first = previous = None
    for index in range(count):
        # Re-arm the DMA, keeping the same generator table and a single
        # unextended board deadline for the entire sequence.
        ring = setup_acquisition(rp, env, meta, FRAME, 1)
        if previous is not None:
            env.sleep(max(0., previous + RF_PERIOD - env.monotonic()))
        if any(get(rp, "rp_AcqAxiGetBufferFillState", ch) for ch in channels):
            raise Refused("stale RF acquisition before trigger")
        if any(get(rp, "rp_GenOutIsEnabled", ch) for ch in channels):
            raise Refused("output already enabled before RF snapshot")
        meta["outputs_ever_enabled"] = True
        ok(rp.rp_GenOutEnable(channels[0]), "OUT1 enable")
        if not get(rp, "rp_GenOutIsEnabled", channels[0]) or get(rp, "rp_GenOutIsEnabled", channels[1]):
            raise RuntimeError("unexpected RF output state")
        previous = env.monotonic()
        if first is None:
            first = previous
        ok(getattr(rp, trigger)(), trigger)
        while not frame_complete(rp, []):
            if env.monotonic() - previous >= timeout:
                raise TimeoutError("RF DMA completion timeout")
            env.sleep(POLL_S)
        ok(rp.rp_GenOutDisable(channels[0]), "OUT1 disable")
        if any(get(rp, "rp_GenOutIsEnabled", ch) for ch in channels):
            raise RuntimeError("output not off between RF snapshots")
        trig = [int(get(rp, "rp_AcqAxiGetWritePointerAtTrig", ch)) for ch in channels]
        now = pointers(rp)
        if trig[0] != trig[1] or not all(0 <= p < ring for p in (*trig, *now)):
            raise RuntimeError("invalid RF trigger alignment")
        written = [(p - trig[0]) % ring for p in now]
        if any(not 2*FRAME - 1 <= n <= 2*FRAME + 16 for n in written):
            raise RuntimeError("unexpected RF DMA length")
        data = np.stack([read_record(rp, ch, (trig[0]-GUARD) % ring, ring, FRAME) for ch in channels])
        ok(rp.rp_AcqStop(), "RF stop")
        for ch in channels:
            ok(rp.rp_AcqAxiEnable(ch, False), "RF AXI disable")
        pair = data[:, GUARD:GUARD+FRAME]
        if np.any(np.abs(data.astype(np.int32)) >= 8100):
            raise RuntimeError("clipped RF snapshot")
        ref = np.std(pair[1])
        # Allow for the RF chain delay at both ends of the burst.
        if ref < 3 or np.std(data[1, GUARD+FRAME+GUARD:-1]) > max(3., .1*ref):
            raise RuntimeError("missing RF reference or non-quiet tail")
        env.stream_sink(index, previous - first, pair)
        meta.update(streamed=index+1, written_after_trigger=written)
    meta.update(filled=True, capture_s=env.monotonic()-first)
    return EXIT_OK


TRACK_MAX = 240
TRACK_MAX_S = 30.0
TRACK_MIN_PERIOD_S = 0.125
TRACK_MAX_PERIOD_S = 2.0
TRACK_SLACK_S = 5.0
RECORD = GUARD + 2 * FRAME
RECORD_HEADER = struct.Struct("<4sId4I")


def send_record(index, elapsed, trig, written, data):
    out = sys.stdout.buffer
    out.write(RECORD_HEADER.pack(b"FRM1", index, elapsed, trig[0], trig[1], written[0], written[1]))
    out.write(data.astype("<i2", copy=False).tobytes())
    out.flush()


def headroom_report(data):
    """Where a record passed the headroom: channel, peak codes and the part of the record."""
    parts = []
    for name, row in (("IN1", data[0]), ("IN2", data[1])):
        mag = np.abs(row.astype(np.int32))
        k = int(np.argmax(mag))
        if mag[k] > HEADROOM_CODES:
            part = "guard" if k < GUARD else ("frame" if k < GUARD + FRAME else "TX-off window")
            parts.append(f"{name} {int(mag[k])} codes in the {part} at sample {k}")
    return "; ".join(parts)


def track_frames(rp, env, meta, count, timeout, decimation, period, deadline):
    """Finite coil frames looped on the board, each sent as a full record (guard, frame, TX-off window).

    Every frame is its own single-period burst; OUT1 is disabled and both outputs read back off
    before the record leaves the board. The deadline is re-armed only at the top of a frame, while
    both outputs read back off, so it never extends with an output enabled. A run budget bounds the
    whole loop. Not yet run on a real board.
    """
    channels = (rp.RP_CH_1, rp.RP_CH_2)
    trigger = meta["capabilities"]["both_trigger"]
    if not hasattr(rp, "rp_AcqAxiGetBufferFillState"):
        raise Refused("track requires AXI fill-state readback")
    meta.update(outputs_requested=[1], streamed=0)
    first = previous = None
    began = env.monotonic()
    for index in range(count):
        if any(get(rp, "rp_GenOutIsEnabled", ch) for ch in channels):
            raise Refused("an output is enabled between track frames")
        if env.monotonic() - began > count * period + TRACK_SLACK_S:
            raise TimeoutError("track run exceeded its time budget")
        if not env.arm_deadline(float(deadline)):
            raise Refused("the board-side deadline could not be re-armed")
        ring = setup_acquisition(rp, env, meta, FRAME, decimation)
        if previous is not None:
            env.sleep(max(0., previous + period - env.monotonic()))
        if any(get(rp, "rp_AcqAxiGetBufferFillState", ch) for ch in channels):
            raise Refused("stale acquisition before the trigger")
        meta["outputs_ever_enabled"] = True
        ok(rp.rp_GenOutEnable(channels[0]), "OUT1 enable")
        if not get(rp, "rp_GenOutIsEnabled", channels[0]) or get(rp, "rp_GenOutIsEnabled", channels[1]):
            raise RuntimeError("unexpected output state before a track frame")
        previous = env.monotonic()
        if first is None:
            first = previous
        ok(getattr(rp, trigger)(), trigger)
        while not frame_complete(rp, []):
            if env.monotonic() - previous >= timeout:
                raise TimeoutError("track frame completion timeout")
            env.sleep(POLL_S)
        ok(rp.rp_GenOutDisable(channels[0]), "OUT1 disable")
        if any(get(rp, "rp_GenOutIsEnabled", ch) for ch in channels):
            raise RuntimeError("an output is not off after a track frame")
        trig = [int(get(rp, "rp_AcqAxiGetWritePointerAtTrig", ch)) for ch in channels]
        now = pointers(rp)
        if trig[0] != trig[1] or not all(0 <= p < ring for p in (*trig, *now)):
            raise RuntimeError("invalid track trigger alignment")
        written = [(p - trig[0]) % ring for p in now]
        if any(not 2 * FRAME - 2 <= n <= 2 * FRAME + 16 for n in written):
            raise RuntimeError(f"unexpected track record length {written}")
        data = np.stack([read_record(rp, ch, (trig[0] - GUARD) % ring, ring, FRAME) for ch in channels])
        ok(rp.rp_AcqStop(), "track stop")
        for ch in channels:
            ok(rp.rp_AcqAxiEnable(ch, False), "track AXI disable")
        # the final sample is not data: it has held stale ring values (2026-12-19), so it is not judged
        judged = data[:, :-1]
        if meta.get("high_level") and np.any(np.abs(judged.astype(np.int32)) > HEADROOM_CODES):
            raise RuntimeError("headroom stop (0.8 V) at high level: " + headroom_report(judged))
        if np.any(np.abs(judged.astype(np.int32)) >= 8100):
            raise RuntimeError("clipped track frame")
        reference = float(np.std(data[1, GUARD:GUARD + FRAME]))
        if reference < 3 or float(np.std(data[1, GUARD + FRAME + GUARD:-1])) > max(3., .1 * reference):
            raise RuntimeError("missing reference or non-quiet TX-off window")
        env.record_sink(index, previous - first, trig, written, data)
        meta.update(streamed=index + 1, written_after_trigger=written, trigger_pointer=trig)
    meta.update(filled=True, capture_s=env.monotonic() - first)
    return EXIT_OK


def _body(job, arrays, env, meta, out, state) -> int:
    mode = job.get("mode")
    if mode not in ("check", "off", "dry", "frame", "stream", "rf_track", "track"):
        raise Refused(f"unknown mode {mode!r}")
    want = job.get("board")
    if (not isinstance(want, dict) or set(want) != {"host", "mac"}
            or not all(isinstance(v, str) and v for v in want.values())
            or not MAC_RE.fullmatch(want["mac"])):
        raise Refused("the job does not name the board it expects (board: host and lowercase mac)")
    meta["identity"] = identity(env.sys_root)
    if meta["identity"] != want:
        raise Refused(f"this is not the board the job names: {meta['identity']}")
    meta["reasons"] = occupants(env)
    meta["fpga_state"] = fpga_state(env.sys_root)
    if meta["fpga_state"] != "operating":
        meta["reasons"].append(f"FPGA manager state is {meta['fpga_state']}")
    if meta["reasons"]:
        raise Refused("another program may own the board, or the FPGA is not loaded")
    # after the owner check: a power cycle is the remedy only when nobody is using the board
    meta["fpga_image"] = fpga_image(env.sys_root)
    meta["reasons"] = image_problems(meta["fpga_image"])
    if meta["reasons"]:
        raise Refused(f"the loaded FPGA image is not the stock {STOCK_FPGA} image this agent was verified on "
                      f"({'; '.join(meta['reasons'])}); power-cycle the board to reload it")
    wave1 = wave2 = np.zeros(FRAME, dtype=np.float32)
    amplitude = timeout_s = 0.0
    post = GUARD
    outputs: tuple[int, ...] = (1, 2)
    decimation = DECIMATION
    count = 1
    period = 0.0
    if mode == "track":
        count, period = job.get("frames"), job.get("period_s")
        if (job.get("allow_track") is not True or env.record_sink is None
                or type(count) is not int or not 1 <= count <= TRACK_MAX
                or type(period) not in (int, float) or not TRACK_MIN_PERIOD_S <= period <= TRACK_MAX_PERIOD_S
                or count * period > TRACK_MAX_S):
            raise Refused("explicit finite track approval, frame count and period required")
        high = job.get("allow_high_level") is True
        cap = HIGH_PEAK_V if high else MAX_PEAK_V
        wave1, wave2, amplitude, timeout_s, post, outputs, decimation = validate(job, arrays, "frame", cap)
        # without the exception the setting is half the approval (load mode unknown); with it, the setting is
        # at most the approval and the per-frame headroom stop protects the inputs
        limit = job["approved_vmax"] if high else job["approved_vmax"] / 2
        if (outputs != (1,) or np.any(wave2) or amplitude > limit + 1e-12 or post != FRAME
                or (decimation != DECIMATION and job.get("allow_rf") is not True)):
            raise Refused("track requires OUT1 only, the level within the approval, the full post window, "
                          "and RF approval below decimation 256")
        meta["high_level"] = high
        meta["decimation"] = decimation
    if mode == "rf_track":
        count = job.get("frames")
        if (job.get("allow_rf") is not True or job.get("allow_stream") is not True
                or env.stream_sink is None or type(count) is not int or not 1 <= count <= RF_MAX):
            raise Refused("explicit finite RF tracking approval required")
        wave1, wave2, amplitude, timeout_s, post, outputs, decimation = validate(job, arrays, "frame")
        if (decimation != 1 or outputs != (1,) or np.any(wave2)
                or 2*amplitude > job["approved_vmax"] or post != FRAME):
            raise Refused("RF tracking requires OUT1 only, half approved peak and full post window")
        meta["decimation"] = decimation
    if mode == "stream":
        count = job.get("frames")
        if (job.get("allow_stream") is not True or env.stream_sink is None
                or type(count) is not int or not 1 <= count <= STREAM_MAX):
            raise Refused("explicit finite stream approval and frame count required")
        wave1, wave2, amplitude, timeout_s, post, outputs, decimation = validate(job, arrays, "frame")
        if (decimation != DECIMATION or outputs != (1,) or np.any(wave2)
                or 2 * amplitude > job["approved_vmax"] or post != GUARD):
            raise Refused("stream requires low band, OUT1 only, half approved peak and standard guard")
        meta["decimation"] = decimation
        post += (count - 1) * FRAME
    if mode in ("dry", "frame"):
        wave1, wave2, amplitude, timeout_s, post, outputs, decimation = validate(job, arrays, mode)
        meta["decimation"] = decimation
    table_rate = 125e6 / decimation / FRAME
    deadline = job.get("deadline_s", 5.0)
    if not isinstance(deadline, (int, float)) or not 0 < deadline <= MAX_DEADLINE_S:
        raise Refused(f"deadline {deadline!r} s is outside (0, {MAX_DEADLINE_S}] s")

    rp = env.load_rp()
    meta["capabilities"] = capabilities(rp)
    if meta["capabilities"]["missing"]:
        raise Refused("rp API lacks " + ", ".join(meta["capabilities"]["missing"]))
    if mode == "check":
        return EXIT_OK

    state["fds"] = take_locks(env.lock_dir)
    meta["deadline_armed"] = bool(env.arm_deadline(float(deadline)))
    if not meta["deadline_armed"]:
        raise Refused("the board-side deadline could not be armed")
    state["rp"], state["touched"] = rp, True
    ok(rp.rp_Init(), "rp_Init")
    if mode == "off":
        return EXIT_OK

    meta["load_mode_set"] = setup_generator(rp, (wave1, wave2), amplitude, table_rate)
    if mode == "stream":
        ok(rp.rp_GenBurstCount(rp.RP_CH_1, count), "set finite stream count")
    meta["readback"], problems = generator_readback(rp, amplitude, table_rate, count if mode == "stream" else 1,
                                                    HIGH_PEAK_V if meta.get("high_level") else MAX_PEAK_V)
    meta["readback_ok"] = not problems
    if problems:
        raise Refused("generator readback: " + "; ".join(problems))
    # librp doubles the DAC level in 50 ohm load mode; when the mode cannot be read, assume it does.
    unknown = any(rb["load_mode"] == "not supported" for rb in meta["readback"].values())
    meta["worst_case_dac_peak_v"] = amplitude * (2.0 if unknown else 1.0)
    if mode == "frame" and meta["worst_case_dac_peak_v"] > float(job["approved_vmax"]) + 1e-12:
        raise Refused(f"the generator load mode cannot be read back, so the DAC level could be twice "
                      f"the requested {amplitude} V, above the approval {job['approved_vmax']} V")
    if mode == "stream":
        # Even an unintended burst on configuration must finish with outputs
        # disabled. Re-arm the short deadline separately for data collection.
        env.sleep(count / table_rate)
        if not env.arm_deadline(float(deadline)):
            raise Refused("could not arm DMA deadline")
    env.sleep(GEN_SETTLE_S)
    if mode == "rf_track":
        return rf_snapshots(rp, env, meta, count, timeout_s)
    if mode == "track":
        return track_frames(rp, env, meta, count, timeout_s, decimation, float(period), float(deadline))
    ring = setup_acquisition(rp, env, meta, post, decimation)
    channels = (rp.RP_CH_1, rp.RP_CH_2)

    if mode == "stream":
        return stream_frames(rp, env, meta, ring, count)
    if mode == "dry":
        before = pointers(rp)
        env.sleep(DRY_WAIT_S)
        if hasattr(rp, "rp_AcqAxiGetBufferFillState"):
            meta["filled"] = frame_complete(rp, [])
        meta["ring_running_without_trigger"] = pointers(rp) != before
        if meta["filled"] or not meta["ring_running_without_trigger"]:
            raise RuntimeError("the acquisition stopped although the generator was never triggered")
        return EXIT_OK

    meta["outputs_requested"] = list(outputs)
    meta["outputs_ever_enabled"] = True
    for n in outputs:
        ok(rp.rp_GenOutEnable(channels[n - 1]), "GenOutEnable")
    both = meta["capabilities"]["both_trigger"]
    t0 = env.monotonic()
    ok(getattr(rp, both)(), both)
    history: list[Any] = []
    minimum = 0.0 if hasattr(rp, "rp_AcqAxiGetBufferFillState") else (FRAME + post) / (125e6 / decimation)
    while env.monotonic() - t0 < minimum or not frame_complete(rp, history):
        if env.monotonic() - t0 > timeout_s:
            raise TimeoutError(f"no complete frame {timeout_s} s after the trigger")
        env.sleep(POLL_S)
    meta["filled"] = True
    meta["capture_s"] = env.monotonic() - t0
    for ch in channels:
        ok(rp.rp_GenOutDisable(ch), "GenOutDisable")

    trig = [int(get(rp, "rp_AcqAxiGetWritePointerAtTrig", ch)) for ch in channels]
    now = list(pointers(rp))
    meta["trigger_pointer"] = trig
    meta["written_after_trigger"] = [(n - t) % ring for n, t in zip(now, trig)]
    meta["post_samples"] = post
    for name, ch, t in (("ch1_codes", channels[0], trig[0]), ("ch2_codes", channels[1], trig[1])):
        out[name] = read_record(rp, ch, (t - GUARD) % ring, ring, post)
    return EXIT_OK


# ------------------------------------------------------------------ payload
def pack(meta: dict[str, Any], arrays: dict[str, Any]) -> bytes:
    buffer = io.BytesIO()
    np.savez(buffer, __meta__=np.array(json.dumps(meta)), **arrays)
    return buffer.getvalue()


def unpack(data: bytes) -> tuple[dict[str, Any], dict[str, np.ndarray]]:
    with np.load(io.BytesIO(data), allow_pickle=False) as bundle:
        meta = json.loads(str(bundle["__meta__"]))
        arrays = {key: bundle[key] for key in bundle.files if key != "__meta__"}
    return meta, arrays


def execute(payload: bytes, env: AgentEnv) -> tuple[int, bytes]:
    try:
        job, arrays = unpack(payload)
    except Exception as exc:
        meta = {"agent_version": AGENT_VERSION, "exit": EXIT_REFUSED,
                "status": STATUS[EXIT_REFUSED], "error": f"unreadable job: {exc!r}"}
        return EXIT_REFUSED, pack(meta, {})
    code, meta, out = run_job(job, arrays, env)
    return code, pack(meta, out)


def _interrupt(signum: int, frame: Any) -> None:
    raise SystemExit(128 + signum)


def entry(payload: bytes) -> int:
    """Board entry point: real /proc, /run, systemctl and rp module."""
    for sig in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, _interrupt)

    def load_rp() -> Any:
        sys.path.insert(0, os.environ.get("PRISM_R_RP_PATH", "/opt/redpitaya/lib/python"))
        import rp  # type: ignore[import-not-found]
        return rp

    env = AgentEnv(
        load_rp=load_rp,
        sys_root=os.environ.get("PRISM_R_SYS_ROOT", "/"),
        lock_dir=os.environ.get("PRISM_R_LOCK_DIR", "/run"),
    )
    env.stream_sink = send_dma_frame
    env.record_sink = send_record
    code, data = execute(payload, env)
    try:
        sys.stdout.buffer.write(data)
        sys.stdout.buffer.flush()
    except OSError:
        pass
    return code


if __name__ == "__main__":
    sys.exit(entry(sys.stdin.buffer.read()))
