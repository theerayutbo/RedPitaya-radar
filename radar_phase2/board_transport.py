"""Mac side of the real Board A transport for ``run_hil``.

``RedPitayaTransport`` sends one job per capture to ``board_agent`` on the board and
turns the returned raw records into the attestations ``run_hil`` requires.  Every
attestation is computed from measured data and board read-backs; nothing is assumed:

* frame origin: the burst onset sits at the trigger pointer (best lag within one
  sample, silence in the guard before, signal in the first 64 samples, shape match);
* common ADC/DAC trigger: AWG trigger source read back, both channels report the same
  trigger pointer, and the origin above holds on both;
* board timeout: the board deadline was armed and the burst settings read back as one
  period, one repetition, last value 0 (the FPGA ends the burst by itself);
* finite burst: the acquisition completed and the guard after the frame is silent;
* dropped samples: samples written after the trigger minus the programmed count;
* clipping: any raw code at or beyond 8100 of 8192.

Voltages use the nominal LV scale (1 V per 8192 codes) and are not calibrated.
Nothing in this module has run against a real board yet.
"""

from __future__ import annotations

import hashlib
import json
import os
import shlex
import shutil
import subprocess
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Iterator, Mapping

import numpy as np

from . import board_agent as ba
from .hardware import (BURST_COUNT, CAPTURE_TIMEOUT_S, DECIMATION, HIGH_OUTPUT_PEAK_V, MAX_OUTPUT_PEAK_V,
                       OUTPUT_OFFSET_V, TABLE_RATE_HZ)

PROJECT = Path(__file__).resolve().parents[1]
# Board A identity and access stay out of git: KEY=VALUE lines in board_a.env (see board_a.env.example).
BOARD_ENV = PROJECT / "board_a.env"
BOARD_KEYS = ("BOARD_A_IP", "BOARD_A_HOSTNAME", "BOARD_A_MAC", "BOARD_A_KNOWN_HOSTS")
BOARD_OPTIONAL = ("BOARD_A_IFACE", "BOARD_A_ASKPASS")
CHECK_COMMAND = (str(PROJECT / "Check-Board-A.command"),)
MAC_LOCK = Path.home() / "Projects" / ".rp-board-lock"
VOLTS_PER_CODE = 1.0 / 8192
QUIET_RATIO = 0.05
ONSET_RATIO = 0.25
ONSET_SAMPLES = 64
MAX_ORIGIN_LAG = 1
SEARCH_LAG = 8
MIN_SHAPE_CORR = 0.8
CLIP_CODES = 8100
BOARD_DEADLINE_S = 5.0
# OUT (Hi-Z load mode, 50 ohm source) into a 50 ohm terminated IN reads about 0.5 of the programmed level,
# a little less at the top of the chirp; an unterminated input or 50 ohm mode reads about 1.0.
LEVEL_WINDOW = (0.3, 0.7)
DISTINCT_BELOW = 0.99
OFF_WAIT_S = 40.0
COIL_LABEL = "PRISM COIL, OUT1 ONLY, ONE FINITE FRAME (not a loopback HIL result)"
OFF_RETRY_S = 2.0

BOOTSTRAP = (
    "import sys,json,types,hashlib;d=sys.stdin.buffer.read();i=d.index(b'\\n');h=json.loads(d[:i]);"
    "n=h['agent_len'];s=d[i+1:i+1+n];"
    "hashlib.sha256(s).hexdigest()==h['agent_sha256'] or sys.exit(7);"
    "m=types.ModuleType('prism_r_board_agent');"
    "exec(compile(s,'prism_r_board_agent','exec'),m.__dict__);"
    "sys.exit(m.entry(d[i+1+n:]))"
)

Runner = Callable[[bytes], tuple[int, bytes]]


# ------------------------------------------------------------------ config
def load_board(path: Path | str = BOARD_ENV, environ: Mapping[str, str] | None = None) -> dict[str, str]:
    """Read board_a.env (KEY=VALUE, # comments); the environment wins. Fails before any contact."""
    path = Path(path)
    values: dict[str, str] = {}
    if path.is_file():
        for line in path.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                values[key.strip()] = value.strip().strip("'\"")
    env = os.environ if environ is None else environ
    for key in BOARD_KEYS + BOARD_OPTIONAL:
        if env.get(key):
            values[key] = env[key]
    missing = [key for key in BOARD_KEYS if not values.get(key)]
    if missing:
        raise RuntimeError(f"Board A is not configured: set {', '.join(missing)} in {path.name} "
                           "(copy board_a.env.example) or in the environment")
    values["BOARD_A_MAC"] = values["BOARD_A_MAC"].lower()
    if not ba.MAC_RE.fullmatch(values["BOARD_A_MAC"]):
        raise RuntimeError(f"BOARD_A_MAC {values['BOARD_A_MAC']!r} is not a MAC address")
    for key in ("BOARD_A_KNOWN_HOSTS", "BOARD_A_ASKPASS"):
        if values.get(key) and not os.path.isabs(values[key]):
            values[key] = str(path.parent / values[key])
    return values


def board_identity(config: Mapping[str, str]) -> dict[str, str]:
    return {"host": config["BOARD_A_HOSTNAME"], "mac": config["BOARD_A_MAC"]}


# ------------------------------------------------------------ attestations
def _corr(a: np.ndarray, b: np.ndarray) -> float:
    denom = float(np.linalg.norm(a)) * float(np.linalg.norm(b))
    return float(np.dot(a, b) / denom) if denom > 0 else 0.0


def evaluate_capture(meta: dict[str, Any], codes: tuple[Any, Any], templates: tuple[Any, Any], *,
                     amplitude_v: float | None = None) -> dict[str, Any]:
    G, F = ba.GUARD, ba.FRAME
    evidence: dict[str, Any] = {}
    volts: list[np.ndarray] = []
    bodies: list[np.ndarray] = []
    origin_ok: list[bool] = []
    finite_ok: list[bool] = []
    gains: list[float] = []
    clipped = False
    lengths = {np.asarray(c).size for c in codes}
    if len(lengths) != 1:
        raise ValueError(f"records differ in length: {sorted(lengths)}")
    post = lengths.pop() - G - F
    if not G <= post <= F:
        raise ValueError(f"record length {G + F + post} does not hold {G} + {F} + a post window of {G}..{F}")
    # The tail of a record is not always data: Board A sometimes writes one or two counts short, and
    # the final sample read straight after completion has held stale ring values even with a full
    # count (dec 32 and 8, 2026-12-19). Judge the post window over written samples, minus the last.
    written_counts = meta.get("written_after_trigger")
    valid_post = post
    if isinstance(written_counts, list) and len(written_counts) == 2:
        valid_post = min(post, min(int(w) for w in written_counts) - F)
    valid_post = max(G, valid_post - 1)
    for name, raw, template in zip(("ch1", "ch2"), codes, templates):
        raw = np.asarray(raw)
        clipped = clipped or bool(np.any(np.abs(raw.astype(np.int32)) >= CLIP_CODES))
        x = raw.astype(float)
        dc = float(np.median(x[:G]))
        x -= dc
        body, pre, after = x[G:G + F], x[:G], x[G + F:G + F + valid_post]
        s_body, s_pre, s_post = float(np.std(body)), float(np.std(pre)), float(np.std(after))
        s_onset = float(np.std(body[:ONSET_SAMPLES]))
        t = np.asarray(template, dtype=float)
        t_norm = float(np.linalg.norm(t))
        best_lag, best_corr = 0, -np.inf
        for lag in range(-SEARCH_LAG, SEARCH_LAG + 1):
            segment = x[G + lag:G + lag + F]
            denom = float(np.linalg.norm(segment)) * t_norm
            corr = float(np.dot(segment, t) / denom) if denom > 0 else 0.0
            if corr > best_corr:
                best_lag, best_corr = lag, corr
        has_signal = s_body > 0
        origin = bool(has_signal and abs(best_lag) <= MAX_ORIGIN_LAG and best_corr >= MIN_SHAPE_CORR
                      and s_pre <= QUIET_RATIO * s_body and s_onset >= ONSET_RATIO * s_body)
        finite = bool(has_signal and s_post <= QUIET_RATIO * s_body)
        origin_ok.append(origin)
        finite_ok.append(finite)
        gain = None
        if amplitude_v:
            expected = float(np.std(t)) * float(amplitude_v)
            gain = s_body * VOLTS_PER_CODE / expected if expected > 0 else None
            gains.append(gain if gain is not None else float("nan"))
        evidence[name] = {
            "dc_codes": dc, "body_std_codes": s_body, "pre_std_codes": s_pre,
            "post_std_codes": s_post, "onset_std_codes": s_onset, "origin_lag": best_lag,
            "shape_corr": best_corr, "peak_codes": int(np.max(np.abs(raw.astype(np.int32)))),
            "origin_ok": origin, "finite_ok": finite, "gain": gain,
        }
        volts.append(body * VOLTS_PER_CODE)
        bodies.append(body)

    t1, t2 = (np.asarray(t, dtype=float) for t in templates)
    similarity = _corr(t1, t2)
    channel_identity: bool | None = None
    if abs(similarity) < DISTINCT_BELOW:
        margin = 0.5 * (1.0 - similarity)
        own_minus_other = [_corr(bodies[0], t1) - _corr(bodies[0], t2), _corr(bodies[1], t2) - _corr(bodies[1], t1)]
        channel_identity = all(d >= margin for d in own_minus_other)
        evidence["channel_identity_margin"] = own_minus_other
    level_ok = None
    if amplitude_v:
        level_ok = bool(gains and all(LEVEL_WINDOW[0] <= g <= LEVEL_WINDOW[1] for g in gains))

    trig = meta.get("trigger_pointer") or []
    written = meta.get("written_after_trigger")
    same_trigger = len(trig) == 2 and trig[0] == trig[1]
    frame_origin = all(origin_ok)
    dropped = None
    if isinstance(written, list) and len(written) == 2:
        dropped = int(sum(abs(int(w) - (F + post)) for w in written))
    evidence.update(trigger_pointer=trig, written_after_trigger=written, same_trigger=same_trigger,
                    post_samples=post, template_similarity=similarity,
                    voltage_scale="nominal LV, 1 V per 8192 codes, uncalibrated",
                    dropped_samples_meaning="samples written after the trigger minus the programmed count")
    return {
        "ch1": volts[0],
        "ch2": volts[1],
        "dropped_samples": dropped,
        "clipped": clipped,
        "frame_origin_verified": frame_origin,
        "common_adc_dac_trigger": bool(meta.get("trigger_source_ok") is True and same_trigger and frame_origin),
        "board_timeout_armed": bool(meta.get("deadline_armed") is True and meta.get("readback_ok") is True),
        "finite_burst_complete": bool(meta.get("filled") is True and all(finite_ok)),
        "level_ok": level_ok,
        "channel_identity_ok": channel_identity,
        "evidence": evidence,
    }


# --------------------------------------------------------------- transport
def coil_frame_result(meta: dict[str, Any], codes: tuple[np.ndarray, np.ndarray], template: np.ndarray, *,
                      amplitude: float, approved_vmax: float, decimation: int,
                      board: dict[str, Any]) -> dict[str, Any]:
    """One PRISM coil frame as recorded on Board A: attestations from IN2 only, IN1 recorded.

    Shared by the one-job-per-frame path and the on-board loop (agent mode ``track``).
    """
    full = evaluate_capture(meta, codes, (template, template), amplitude_v=amplitude)
    evidence = full["evidence"]
    ref = evidence["ch2"]
    evidence.pop("template_similarity", None)
    evidence["board"] = board
    return {
        "label": COIL_LABEL,
        "reference": "IN2",
        "decimation": decimation,
        "sample_rate_hz": 125e6 / decimation,
        "amplitude_v": amplitude,
        "approved_vmax": approved_vmax,
        "worst_case_dac_peak_v": meta.get("worst_case_dac_peak_v"),
        "frame_origin_verified": bool(ref["origin_ok"]),
        "common_adc_dac_trigger": bool(meta.get("trigger_source_ok") is True and evidence["same_trigger"]
                                      and ref["origin_ok"]),
        "board_timeout_armed": full["board_timeout_armed"],
        "finite_burst_complete": bool(meta.get("filled") is True and ref["finite_ok"]),
        "dropped_samples": full["dropped_samples"],
        "clipped": full["clipped"],
        "reference_volts_per_setting_volt": ref["gain"],
        "evidence": evidence,
        "records": {"in1_codes": codes[0], "in2_codes": codes[1]},
    }


class RedPitayaTransport:
    """Real Board A transport; usable by ``run_hil`` only after ``verify_capabilities``."""

    real_board = True

    def __init__(self, runner: Runner, *, wiring_confirmed: bool, allow_board_code: bool,
                 approved_vmax: float | None, board: Mapping[str, str],
                 sleep: Callable[[float], None] = time.sleep, off_wait_s: float = OFF_WAIT_S,
                 high_level: bool = False) -> None:
        if allow_board_code is not True:
            raise RuntimeError("running the PRISM-R agent on the board needs explicit permission")
        if wiring_confirmed is not True:
            raise RuntimeError("loopback wiring has not been confirmed by the operator")
        cap = HIGH_OUTPUT_PEAK_V if high_level else MAX_OUTPUT_PEAK_V
        if not isinstance(approved_vmax, (int, float)) or not 0 < approved_vmax <= cap:
            raise ValueError(f"approved_vmax must be in (0, {cap}] V, got {approved_vmax!r}")
        self.high_level = bool(high_level)
        if (not isinstance(board, Mapping) or set(board) != {"host", "mac"}
                or not all(isinstance(v, str) and v for v in board.values())):
            raise ValueError("board must name host and mac (see load_board)")
        self.board = dict(board)
        self.runner = runner
        self.approved_vmax = float(approved_vmax)
        self.amplitude_v = self.approved_vmax
        self.sleep, self.off_wait_s = sleep, off_wait_s
        self.capabilities_verified = False
        self.capability_report: dict[str, Any] = {}
        self.outputs_enabled = False
        self.capture_labels: list[str] = []
        self.frames_sent = 0
        self.log: list[dict[str, Any]] = []

    def _run(self, job: dict[str, Any], arrays: dict[str, Any] | None = None) -> tuple[int, dict[str, Any], dict[str, np.ndarray]]:
        job = dict(job, board=self.board)  # the agent refuses any board other than the one named
        code, data = self.runner(ba.pack(job, arrays or {}))
        try:
            meta, out = ba.unpack(data)
        except Exception:
            stderr = getattr(self.runner, "last_stderr", b"") or b""
            text = stderr.decode(errors="replace").strip()[-300:] if isinstance(stderr, bytes) else str(stderr)
            meta, out = {"status": "NO_REPLY", "error": f"no readable reply (exit {code}) {text}".strip()}, {}
        entry = {k: meta.get(k) for k in ("mode", "label", "status", "error", "outputs_off_confirmed")}
        entry["mode"], entry["label"] = entry["mode"] or job.get("mode"), entry["label"] or job.get("label")
        self.log.append(entry)
        return code, meta, out

    def verify_capabilities(self) -> dict[str, Any]:
        code, meta, _ = self._run({"mode": "check"})
        ok = code == ba.EXIT_OK and meta.get("status") == "OK" and not meta.get("capabilities", {}).get("missing", ["?"])
        self.capabilities_verified = bool(ok)
        self.capability_report = dict(meta, ok=bool(ok))
        return self.capability_report

    def capture_finite_frame(self, out1_v: np.ndarray, out2_v: np.ndarray, *, label: str, decimation: int,
                             timeout_s: float, table_rate_hz: float, burst_count: int,
                             output_offset_v: float) -> dict[str, Any]:
        if (decimation != DECIMATION or not 0 < timeout_s <= CAPTURE_TIMEOUT_S
                or table_rate_hz != TABLE_RATE_HZ or burst_count != BURST_COUNT
                or output_offset_v != OUTPUT_OFFSET_V):
            raise ValueError("unsafe capture settings")
        if not self.capabilities_verified:
            raise RuntimeError("real HIL remains blocked: the capability check has not passed")
        # run_hil scales normalised waveforms to MAX_OUTPUT_PEAK_V; undo that and play them at the
        # approved amplitude, so the emitted peak is approved_vmax x |template| <= approved_vmax.
        templates = [np.asarray(v, dtype=float) / MAX_OUTPUT_PEAK_V for v in (out1_v, out2_v)]
        for t in templates:
            if t.shape != (ba.FRAME,) or not np.all(np.isfinite(t)) or np.max(np.abs(t)) > 1 + 1e-9:
                raise ValueError(f"waveform exceeds the {MAX_OUTPUT_PEAK_V} V full scale of run_hil")
        post = ba.FRAME if label == "calibration" else ba.GUARD
        job = dict(mode="frame", label=label, amplitude_v=self.amplitude_v, approved_vmax=self.approved_vmax,
                   wiring_confirmed=True, timeout_s=float(timeout_s), deadline_s=BOARD_DEADLINE_S,
                   post_samples=post)
        arrays = {"out1": np.clip(templates[0], -1, 1).astype(np.float32),
                  "out2": np.clip(templates[1], -1, 1).astype(np.float32)}
        self.outputs_enabled = True
        self.frames_sent += 1
        code, meta, out = self._run(job, arrays)
        if meta.get("outputs_off_confirmed") is True:
            self.outputs_enabled = False
        status = meta.get("status")
        if status == "TIMEOUT":
            raise TimeoutError(f"{label}: {meta.get('error')}")
        if status != "OK" or code != ba.EXIT_OK:
            raise RuntimeError(f"{label}: board run {status} (exit {code}): {meta.get('error')}")
        self.capture_labels.append(label)
        result = evaluate_capture(meta, (out["ch1_codes"], out["ch2_codes"]), (templates[0], templates[1]),
                                  amplitude_v=self.amplitude_v)
        result["evidence"]["board"] = {k: meta.get(k) for k in (
            "agent_version", "readback", "averaging", "decimation_readback", "ring_samples",
            "capture_s", "outputs_readback", "warnings", "fpga_state", "signals_during_cleanup")}
        gains = [result["evidence"][ch]["gain"] for ch in ("ch1", "ch2")]
        if result["level_ok"] is not True:
            raise RuntimeError(
                f"{label}: loopback gain {gains} outside {list(LEVEL_WINDOW)}; check the 50 ohm "
                "terminations, the LV input jumpers and the generator load mode before any further frame")
        if result["channel_identity_ok"] is False:
            raise RuntimeError(f"{label}: IN1/IN2 look swapped or duplicated "
                               f"({result['evidence'].get('channel_identity_margin')})")
        return result

    def capture_coil_frame(self, template: np.ndarray, *, label: str = "coil-frame",
                           decimation: int = DECIMATION) -> dict[str, Any]:
        """One finite frame on OUT1 only into the PRISM coil wiring of round C/D.

        OUT1 -> Y -> TX coil and IN2 (the reference), IN1 = RX coil, OUT2 open. The amplitude is half
        the approval so the DAC stays within it even if librp doubles the level (Board A cannot read
        its load mode). Attestations come from IN2 only; IN1 is recorded and described, not judged.
        """
        t = np.asarray(template, dtype=float)
        if t.shape != (ba.FRAME,) or not np.all(np.isfinite(t)) or np.max(np.abs(t)) > 1.0:
            raise ValueError(f"the coil template must be {ba.FRAME} finite samples within -1..1")
        if type(decimation) is not int or decimation not in ba.DECIMATIONS:
            raise ValueError(f"decimation must be one of {ba.DECIMATIONS} (256 stretched ... 1 real 5-45 MHz), "
                             f"got {decimation!r}")
        if not self.capabilities_verified:
            raise RuntimeError("coil frame blocked: the capability check has not passed")
        if self.high_level:
            raise RuntimeError("the high-level exception applies to track mode only")
        amplitude = self.approved_vmax / 2
        job = dict(mode="frame", label=label, amplitude_v=amplitude, approved_vmax=self.approved_vmax,
                   wiring_confirmed=True, timeout_s=float(CAPTURE_TIMEOUT_S), deadline_s=BOARD_DEADLINE_S,
                   post_samples=ba.FRAME, outputs=[1], decimation=decimation)
        arrays = {"out1": t.astype(np.float32), "out2": np.zeros(ba.FRAME, dtype=np.float32)}
        self.outputs_enabled = True
        self.frames_sent += 1
        code, meta, out = self._run(job, arrays)
        if meta.get("outputs_off_confirmed") is True:
            self.outputs_enabled = False
        status = meta.get("status")
        if status == "TIMEOUT":
            raise TimeoutError(f"{label}: {meta.get('error')}")
        if status != "OK" or code != ba.EXIT_OK:
            raise RuntimeError(f"{label}: board run {status} (exit {code}): {meta.get('error')}")
        self.capture_labels.append(label)
        codes = (np.asarray(out["ch1_codes"]), np.asarray(out["ch2_codes"]))
        board = {k: meta.get(k) for k in (
            "agent_version", "readback", "load_mode_set", "outputs_requested", "worst_case_dac_peak_v", "decimation",
            "trigger_source_ok", "averaging", "decimation_readback", "ring_samples", "capture_s",
            "outputs_readback", "warnings", "fpga_state", "signals_during_cleanup")}
        return coil_frame_result(meta, codes, t, amplitude=amplitude, approved_vmax=self.approved_vmax,
                                 decimation=decimation, board=board)

    def outputs_off(self) -> None:
        if self.frames_sent == 0:
            return
        waited = 0.0
        while True:
            code, meta, _ = self._run({"mode": "off", "deadline_s": BOARD_DEADLINE_S})
            held = meta.get("status") == "REFUSED" and "lock" in str(meta.get("error", ""))
            if not held or waited >= self.off_wait_s:
                break
            # an agent from an interrupted host session may still be finishing its own cleanup
            self.sleep(OFF_RETRY_S)
            waited += OFF_RETRY_S
        self.outputs_enabled = not (code == ba.EXIT_OK and meta.get("outputs_off_confirmed") is True)


# ------------------------------------------------------------------ runners
class SshRunner:
    """Sends the agent and one job over ssh; the board runs it from memory."""

    def __init__(self, *, host: str, known_hosts: str,
                 askpass: str | None = None, kill_after_s: int = 30, ssh_timeout_s: float = 60.0) -> None:
        self.host, self.known_hosts, self.askpass = host, known_hosts, askpass
        self.kill_after_s, self.ssh_timeout_s = kill_after_s, ssh_timeout_s
        self.agent_source = Path(ba.__file__).read_bytes()
        self.last_stderr = b""
        self.agent_sha256 = hashlib.sha256(self.agent_source).hexdigest()

    def command(self) -> tuple[list[str], dict[str, str]]:
        options = [
            "StrictHostKeyChecking=yes", f"UserKnownHostsFile={self.known_hosts}",
            "GlobalKnownHostsFile=/dev/null", f"HostKeyAlias={self.host}", "ConnectTimeout=8",
            "PubkeyAuthentication=no", "PreferredAuthentications=password,keyboard-interactive",
            "NumberOfPasswordPrompts=1", "ServerAliveInterval=5", "ServerAliveCountMax=2",
            "LogLevel=ERROR",
        ]
        argv = ["ssh"]
        for option in options:
            argv += ["-o", option]
        remote = f"timeout -s KILL {int(self.kill_after_s)} python3 -I -c {shlex.quote(BOOTSTRAP)}"
        argv += [f"root@{self.host}", remote]
        env = {k: v for k, v in os.environ.items() if not k.startswith("SSH_ASKPASS")}
        if self.askpass:
            env.update(SSH_ASKPASS=self.askpass, SSH_ASKPASS_REQUIRE="force", DISPLAY=env.get("DISPLAY", ":0"))
        return argv, env

    def wire(self, payload: bytes) -> bytes:
        header = json.dumps({"agent_len": len(self.agent_source), "agent_sha256": self.agent_sha256})
        return header.encode() + b"\n" + self.agent_source + payload

    def __call__(self, payload: bytes) -> tuple[int, bytes]:
        argv, env = self.command()
        try:
            done = subprocess.run(argv, input=self.wire(payload), capture_output=True,
                                  timeout=self.ssh_timeout_s, env=env)
        except subprocess.TimeoutExpired:
            raise TimeoutError(f"ssh session exceeded {self.ssh_timeout_s} s") from None
        self.last_stderr = done.stderr
        return done.returncode, done.stdout


@contextmanager
def board_session(check_cmd: tuple[str, ...], lock_path: Path | str, owner: str,
                  run: Callable[..., Any] = subprocess.run) -> Iterator[None]:
    """Mac-side board lock first, then the network and MAC check; lock always released."""
    lock = Path(lock_path)
    try:
        lock.mkdir()
    except FileExistsError:
        raise RuntimeError(f"board lock {lock} is held by another session") from None
    try:
        (lock / "owner").write_text(owner)
        done = run(list(check_cmd), capture_output=True, text=True, timeout=60)
        if done.returncode != 0:
            raise RuntimeError(f"network/MAC check failed (exit {done.returncode}): {done.stdout[-300:]}")
        yield
    finally:
        shutil.rmtree(lock, ignore_errors=True)
