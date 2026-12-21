"""Phase 3E EN/TH coil scope. The default is an offline simulation."""
import argparse
import json
import os
import re
import secrets
import tempfile
import threading
import time
import webbrowser
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import numpy as np
from radar_phase2 import __main__ as cli
from radar_phase2 import board_transport as bt
from radar_phase2 import dma_stream as dma
from radar_phase2.coil_track import check_plan, track_frames
from radar_phase2.core import Scene, synthesize
from radar_phase2.output import json_text
from tools import coil_metrics
from tools import resonance as rf
from tools.nems_live import Detector, PERIOD, WARMUP, demo, nems

TEMPLATE = Path(__file__).with_name("prism_scope.html")
FS = 125_000_000 / 256
N = nems.FRAME // dma.M


def signals(pair, detector, i, elapsed):
    if pair.shape != (2, nems.FRAME):
        raise ValueError("Invalid frame geometry")
    state, motion, offset, mag, phase = detector.step(pair)
    # Same central chirp from both ADC streams, retaining their relative phase.
    rx, ref = pair[:, 16*N:17*N]
    level = None
    if i >= WARMUP:
        # A joint amplitude/phase change proxy from median transfer statistics.
        level = float(np.hypot(mag, np.median(abs(detector.h0))*np.radians(phase)))
    return dict(i=i, t=i*PERIOD, read=elapsed, state=state, motion=motion,
                offset=offset, mag=mag, phase=phase, level=level,
                rx=rx.tolist(), ref=ref.tolist())


def document():
    return dict(tx=np.round(dma.TEMPLATE[:N].astype(float), 6).tolist(),
                fs=FS, dt=PERIOD, warmup=WARMUP, frames=[], source="SIMULATION", status="Complete")


def html(model):
    s = json.dumps(model, separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
    template = TEMPLATE.read_text(encoding="utf-8")
    gap = TEMPLATE.with_name("rf_gap.js").read_text(encoding="utf-8")
    return template.replace("/*RF_GAP*/", gap).replace("/*PRISM_DATA*/null", s)


NOTE_LIMITS = {"name": 120, "note": 2000}


def utc_now():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def make_note(name, note):
    """A run name and note typed by the operator; ValueError when not plain text within limits."""
    fields = {"name": name or "", "note": note or ""}
    if not all(isinstance(v, str) and len(v) <= NOTE_LIMITS[k] for k, v in fields.items()):
        raise ValueError(f"name at most {NOTE_LIMITS['name']} and note at most {NOTE_LIMITS['note']} characters")
    return {k: v.strip() for k, v in fields.items()}


def write_note(folder, note):
    (Path(folder) / "note.json").write_text(json.dumps(note, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def read_note(folder):
    path = Path(folder) / "note.json"
    if not path.is_file():
        return None
    saved = json.loads(path.read_text(encoding="utf-8"))
    return dict(make_note(saved.get("name"), saved.get("note")), saved_utc=str(saved.get("saved_utc", "")))


def rf_document(warmup=rf.WARMUP):
    return dict(document(), rf=True, fs=rf.FS, dt=rf.PERIOD, warmup=warmup,
                mhz=rf.F.tolist())


def distance_demo():
    """Illustrative plateaus, not a physical relationship between hand and gap."""
    model = rf_document()
    tracker = rf.Tracker()
    schedule = [0.]*(rf.WARMUP + 3)
    anchors = []
    for cm, coupling in [(1, 1.), (2, .78), (3, .59), (5, .38), (10, .26)]:
        schedule.extend([coupling]*10)
        anchors.append([cm, len(schedule)-1])
    # Independent, unlabelled-in-the-fit segment for a check between 3 and 5 cm.
    schedule.extend([.485]*15)
    model.update(demoAnchors=anchors, checkFrame=len(schedule)-1)
    schedule.extend([0.]*8)
    for i, pair in enumerate(rf.demo(len(schedule), coupling=schedule, noise=2., drift=.025)):
        model["frames"].append(tracker.step(pair, i, i*rf.PERIOD))
    return model


def check_count(count, radio):
    low, high = (24, dma.ba.RF_MAX) if radio else (100, dma.ba.STREAM_MAX)
    if not low <= count <= high:
        raise ValueError(f"Use {low} to {high} frames for this band")


def rf_runs(paths):
    """Phase 3A stored frame groups have no trustworthy inter-frame clock."""
    if len({p.resolve() for p in paths}) != 3:
        raise ValueError("Select independent RF air, target and return runs")
    runs = [nems.load_run(p) for p in paths]
    for run, minimum in zip(runs, (8, 3, 3)):
        if (run.decimation != 1 or run.amplitude != runs[0].amplitude
                or not 0 < run.amplitude <= .05 or not minimum <= len(run.rx) <= 50
                or run.rx.shape != run.ref.shape or run.rx.shape[1] != nems.GUARD+2*nems.FRAME
                or not np.allclose(run.template, dma.TEMPLATE)
                or not all(np.isfinite(x).all() and np.max(abs(x)) < 8100 for x in (run.rx, run.ref))):
            raise ValueError("Require matched, complete 5–45 MHz coil recordings")
    model = rf_document(len(runs[0].rx))
    model.update(source="REPLAY / RF COIL", indexed=True)
    detector = rf.Tracker(model["warmup"])
    for stage, run in zip(nems.LABELS, runs):
        for rx, ref in zip(run.rx, run.ref):
            pair = np.stack((rx, ref))[:, nems.GUARD:nems.GUARD+nems.FRAME]
            row = detector.step(pair, len(model["frames"]), None)
            row["stage"] = stage
            model["frames"].append(row)
        if stage == "air before" and detector.base is None:
            # Never take a baseline from an unknown target during a staged replay.
            detector.locked = True
    return model


def offline(path=None, count=180, radio=False):
    origin = "SIMULATION"
    times = None
    if path is None:
        check_count(count, radio)
        seq = rf.demo(count) if radio else demo(count)
    else:
        with np.load(path, allow_pickle=False) as x:
            origin = str(x["source"])
            seq = x["pairs"]
            fs = x["sample_rate"].item()
            if (origin not in ("BOARD DMA", "SIMULATION") or fs not in (FS, rf.FS)
                    or seq.ndim != 3 or seq.shape[1:] != (2, nems.FRAME)
                    or seq.dtype != np.int16 or (radio and fs != rf.FS)):
                raise ValueError("Expected a compatible PRISM stream.npz")
            radio = fs == rf.FS
            check_count(len(seq), radio)
            if radio:
                times = x["trigger_s"]
                if (times.shape != (len(seq),) or not np.all(np.isfinite(times))
                        or times[0] != 0 or np.any(np.diff(times) <= 0)):
                    raise ValueError("Invalid RF trigger timestamps")
    data = rf_document() if radio else document()
    if path:
        data["source"] = "REPLAY / " + origin
        note = read_note(Path(path).parent)
        if note:
            data["note"] = note
    detector = rf.Tracker() if radio else Detector()
    for i, pair in enumerate(seq):
        if radio:
            row = detector.step(pair, i, float(times[i]) if times is not None else i*rf.PERIOD)
        else:
            row = signals(pair, detector, i, (i+1)*PERIOD)
        data["frames"].append(row)
    return data


@contextmanager
def viewer(data, no_open, on_note=None):
    """Serve ``data`` on loopback with a one-time token; frames are polled by index.

    The only write is the run name and note (``POST <token>note``, same origin, JSON), handed to
    ``on_note``. Without ``on_note`` the viewer is read-only. Nothing here reaches the board.
    """
    token = "/" + secrets.token_urlsafe(18) + "/"
    body = html(dict(data, streaming=True, note_writable=on_note is not None)).encode()

    class Viewer(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            if self.headers.get("Host") != self.server.expected_host:
                return self.send_error(403)
            if self.path == token:
                content, mime = body, "text/html"
            elif re.fullmatch(re.escape(token) + r"frames/[0-9]{1,3}", self.path):
                begin = int(self.path.split("/")[-1])
                packet = dict(status=data["status"], frames=data["frames"][begin:])
                content, mime = json.dumps(packet, allow_nan=False).encode(), "application/json"
            else:
                return self.send_error(404)
            self.reply(content, mime)

        def do_POST(self):
            host = self.server.expected_host
            if self.headers.get("Host") != host or self.headers.get("Origin") != "http://" + host:
                return self.send_error(403)
            if on_note is None or self.path != token + "note":
                return self.send_error(404)
            try:
                if self.headers.get("Content-Type", "").split(";")[0].strip() != "application/json":
                    raise ValueError("JSON only")
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 16384:
                    raise ValueError("size")
                sent = json.loads(self.rfile.read(size))
                if not isinstance(sent, dict) or set(sent) != set(NOTE_LIMITS):
                    raise ValueError("fields")
                note = dict(make_note(sent["name"], sent["note"]), saved_utc=utc_now())
            except ValueError:
                return self.send_error(400)
            data["note"] = note
            on_note(note)
            self.reply(json.dumps(note, ensure_ascii=False).encode(), "application/json")

        def reply(self, content, mime):
            self.send_response(200)
            self.send_header("Content-Type", mime+"; charset=utf-8")
            self.send_header("Cache-Control","no-store")
            self.send_header("Referrer-Policy","no-referrer")
            self.send_header("X-Frame-Options","DENY")
            self.send_header("Content-Length",str(len(content)))
            self.end_headers()
            self.wfile.write(content)

    with ThreadingHTTPServer(("127.0.0.1", 0), Viewer) as server:
        server.expected_host = "127.0.0.1:"+str(server.server_port)
        url = "http://"+server.expected_host+token
        threading.Thread(target=server.serve_forever, daemon=True).start()
        print("Read-only scope", url, flush=True)
        if not no_open:
            webbrowser.open(url)
        try:
            yield url
        finally:
            server.shutdown()


def run_note(args, data, folder):
    """Note handling of one served run: the command-line note, the handler and a start hook.

    The command-line note is shown at once but written beside the run only when the run starts.
    ``refresh`` holds the snapshot writer once the run has completed, so a later note updates it.
    """
    given = make_note(getattr(args, "name", None), getattr(args, "note", None))
    if any(given.values()):
        data["note"] = given
    refresh = {}

    def save(note):
        write_note(folder, note)
        if "snapshot" in refresh:
            refresh["snapshot"]()

    def started():
        if any(given.values()) and not (Path(folder) / "note.json").exists():
            write_note(folder, data.setdefault("note", given) | {"saved_utc": utc_now()})

    return save, started, refresh


def stream(args, folder):
    """Read-only HTTP viewer. Only the local terminal can initiate the run."""
    radio = getattr(args, "rf", False)
    check_count(args.frames, radio)
    if not (args.live ^ args.stream_demo):
        raise ValueError("Choose exactly one streaming mode")
    if args.live and not (args.enable_stream and args.allow_board_code and args.coil_wiring
                          and args.vmax is not None and 0 < args.vmax <= .05):
        raise ValueError("Live requires --enable-stream --allow-board-code --coil-wiring "
                         "--vmax in (0,0.05]")
    data = rf_document() if radio else document()
    source = "SIMULATION" if args.stream_demo else "BOARD DMA"
    data.update(source=source, status="Waiting for terminal", count=args.frames, language=args.lang)
    thai = args.lang == "th"
    raw, detector = [], rf.Tracker() if radio else Detector()
    save_note, started, refresh = run_note(args, data, folder)

    def accept(i, elapsed, pair):
        if radio and ((not i and elapsed != 0) or (i and elapsed <= data["frames"][-1]["t"])):
            raise ValueError("RF trigger timing discontinuity")
        frame = detector.step(pair, i, elapsed) if radio else signals(pair, detector, i, elapsed)
        raw.append(pair)
        data["frames"].append(frame)
        data["status"] = "Receiving"

    with viewer(data, args.no_open, save_note):
        try:
            if args.stream_demo:
                input("กด Enter เพื่อเริ่มสตรีมจำลอง " if thai else "Press Enter to stream simulated frames. ")
                started()
                start = time.monotonic()
                sequence = rf.demo(args.frames) if radio else demo(args.frames)
                for i, pair in enumerate(sequence):
                    if radio:
                        time.sleep(max(0., start + i*rf.PERIOD - time.monotonic()))
                        accept(i, i*rf.PERIOD, pair)
                        continue
                    time.sleep(max(0., start + (i + 1)*PERIOD - time.monotonic()))
                    accept(i, time.monotonic() - start, pair)
            else:
                prompt = ("ตรวจสาย PRISM และเว้นพื้นที่เหนือขดลวด พิมพ์ START เพื่อเปิด OUT1 หนึ่งรอบ "
                          if thai else "Check PRISM wiring and keep coil clear. Type START for one OUT1 burst: ")
                if radio:
                    print(f"RF 5–45 MHz · OUT1 · {args.frames} bursts · Vmax {args.vmax:g} V")
                    prompt = ("ตรวจสายและเว้นขดลวดให้ว่าง พิมพ์ START RF เพื่อส่งคลื่นจริง "
                              if thai else "Check wiring and clear the coil. Type START RF to radiate: ")
                if input(prompt) != ("START RF" if radio else "START"):
                    return
                started()
                data["status"] = "Checking board"
                details = dma.live(args, accept, rf=True) if radio else dma.live(args, accept)
                if len(raw) != args.frames or details.get("outputs_off_confirmed") is not True:
                    raise RuntimeError("Incomplete run or output shutdown unconfirmed")
                print("ยืนยันปิดเอาต์พุตแล้ว" if thai else "Outputs off confirmed.")
                (folder / "capture.json").write_text(
                    json.dumps(dict(details, approved_vmax=args.vmax), indent=2), encoding="utf-8")
            timing = dict(trigger_s=[row["t"] for row in data["frames"]]) if radio else {}
            np.savez(folder / "stream.npz", pairs=np.stack(raw), sample_rate=data["fs"],
                     source=source, **timing)
            refresh["snapshot"] = lambda: (folder / "scope.html").write_text(
                html(dict(data, source="REPLAY / " + source, status="Complete")), encoding="utf-8")
            refresh["snapshot"]()
            data["status"] = "Complete"
            print("บันทึกแล้ว" if thai else "Saved", folder)
            input("กด Enter เพื่อปิดหน้าดูข้อมูล " if thai else "Press Enter to close the viewer. ")
        except BaseException:
            data["status"] = "Stopped · check terminal"
            time.sleep(.25)
            raise


# ---------------------------------------------------------------- board frames (proven path)
BANDS = {"low": 256, "rf": 1}
BAND_TEXT = {256: dict(rate="488.281 kSa/s", sweep="19.53 → 175.78 kHz", period="1.049 ms"),
             1: dict(rate="125 MSa/s", sweep="5 → 45 MHz", period="4.096 µs")}
FRAME_GAP_S = 5.6  # one SSH job per frame (old runs), measured 2026-12-19 06:22 UTC (20 frames)
PERIOD_S = 0.125  # frames looped on the board (agent mode track): 7.98 frames/s measured 2026-12-19 07:29
WIRING = "PRISM coil, round C/D: OUT1 -> Y -> TX coil and IN2, IN1 = RX Donut, OUT2 open, no pad"
CSV_KEYS = ("i", "t", "state", "value", "change", "motion", "offset", "mag", "phase", "pickup", "peak", "txoff")


def coil_template():
    """The OUT1 frame `board frame` plays (default scene)."""
    return np.asarray(synthesize(Scene.parse({}))["out1"], dtype=float).reshape(-1)


def frame_view(i, t, rx, ref, tracker, decimation, template, amplitude, high_level=False):
    """Metrics row (for CSV) and viewer frame (row plus the middle chirp of IN1/IN2) of one frame."""
    out = tracker.step(coil_metrics.measure(rx, ref, decimation=decimation, template=template, amplitude=amplitude,
                                            high_level=high_level))
    row = dict(i=i, t=t, read=t, state=out["state"], value=out["value"], change=out["change"],
               motion=out["motion"], offset=out["offset"], mag=out["mag"], phase=out["phase"],
               level=out["level"], pickup=out["pickup"], peak=out["peak_hz"], txoff=out["txoff_rms"])
    middle = slice(nems.GUARD + 16 * N, nems.GUARD + 17 * N)  # chirp 17 of 32, as in the DMA view
    return row, dict(row, rx=np.asarray(rx[middle]).tolist(), ref=np.asarray(ref[middle]).tolist())


def frames_offline(folders, air_frames=3):
    """Replay recorded board-frame runs (scope or `board frame`) in order, as one viewer model.

    Runs without per-frame host times get nominal times of one frame per FRAME_GAP_S.
    """
    tracker, frames, decimation, template, nominal, offset = coil_metrics.Tracker(air_frames), [], None, None, False, 0.
    notes = []
    for path in folders:
        path = Path(path)
        if note := read_note(path):
            notes.append(note)
        capture = nems.load_run(path)  # completed, outputs confirmed off, IN2 reference, no clipping
        if decimation not in (None, capture.decimation):
            raise ValueError("Replay one band at a time")
        decimation, template = capture.decimation, capture.template
        status = json.loads((path / "status.json").read_text(encoding="utf-8"))
        times = status.get("frame_times_s")
        if not times or len(times) != len(capture.rx):
            nominal = True
            times = [k * FRAME_GAP_S for k in range(len(capture.rx))]
        if frames:
            offset = frames[-1]["t"] + FRAME_GAP_S - times[0]
        for rx, ref, t in zip(capture.rx, capture.ref, times):
            _, view = frame_view(len(frames), round(offset + t, 3), rx, ref, tracker, decimation, template,
                                 capture.amplitude, capture.high_level)
            frames.append(view)
    if not frames or decimation is None or template is None:
        raise ValueError("No recorded frames")
    gaps = np.diff([f["t"] for f in frames])
    note = None
    if notes:  # several runs: names joined, notes one per paragraph
        note = dict(name=" / ".join(n["name"] for n in notes if n["name"]),
                    note="\n\n".join(n["note"] for n in notes if n["note"]),
                    saved_utc=max(n["saved_utc"] for n in notes))
    return dict(tx=np.round(template[:N], 6).tolist(), fs=125e6 / decimation, note=note,
                dt=float(np.median(gaps)) if len(gaps) else FRAME_GAP_S, warmup=air_frames, frames=frames,
                source="REPLAY / BOARD FRAMES", status="Complete", count=len(frames), axis="frame",
                band=BAND_TEXT[decimation], nominal_time=nominal)


def board_frames(args, folder):
    """Finite coil frames looped on the board in one SSH job (agent mode ``track``), shown as they arrive.

    Each frame is its own finite OUT1 burst; OUT1 reads back off on the board before the record is
    sent, and the run ends with a separate "off" job, so freezing or closing the viewer never leaves
    an output on. The first ``--air-frames`` set the baseline.
    """
    if not (args.allow_board_code and args.coil_wiring):
        raise ValueError("Board frames need --allow-board-code and --coil-wiring")
    if args.vmax is None or not 0 < args.vmax <= .05:
        raise ValueError("--vmax must be in (0, 0.05]")
    if args.band not in BANDS:
        raise ValueError("--band must be low or rf")
    if type(args.air_frames) is not int or args.air_frames < 2:
        raise ValueError("--air-frames must be at least 2")
    if type(args.frames) is not int or args.frames <= args.air_frames:
        raise ValueError("--frames must exceed --air-frames")
    make_note(getattr(args, "name", None), getattr(args, "note", None))
    decimation = BANDS[args.band]
    period = getattr(args, "period", None) or PERIOD_S
    check_plan(decimation, args.frames, period)
    template = coil_template()
    thai = args.lang == "th"
    data = dict(tx=np.round(template[:N], 6).tolist(), fs=125e6 / decimation, dt=period,
                warmup=args.air_frames, frames=[], source="BOARD FRAMES", status="Waiting for terminal",
                count=args.frames, language=args.lang, axis="frame", band=BAND_TEXT[decimation])
    status: dict[str, Any] = dict(mode="scope", step="board-frames", status="STARTED", device_access_attempted=False,
                  started_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), approved_vmax=args.vmax,
                  repeat=args.frames, air_frames=args.air_frames, decimation=decimation, track_mode=True,
                  period_s=period,
                  radiates=decimation == 1, band_hz=[19531.25 * 256 / decimation, 175781.25 * 256 / decimation],
                  wiring=WIRING, metrics_kind="computed from measured records; thresholds experimental")
    tracker, rows, times = coil_metrics.Tracker(args.air_frames), [], []

    def on_frame(i, frame):
        rx, ref = frame["records"]["in1_codes"], frame["records"]["in2_codes"]
        t = round(frame["elapsed_s"], 3)  # board clock: time since the first trigger
        times.append(t)
        row, view = frame_view(i, t, rx, ref, tracker, decimation, template, frame["amplitude_v"])
        rows.append(row)
        data["frames"].append(view)
        data["status"] = "Receiving"

    save_note, started, refresh = run_note(args, data, folder)
    with viewer(data, args.no_open, save_note):
        try:
            band = "RF 5–45 MHz" if decimation == 1 else "19.5–176 kHz"
            prompt = (f"ตรวจสาย PRISM และเว้นพื้นที่เหนือขดลวด ({band}, {args.frames} เฟรม) "
                      "พิมพ์ START เพื่อเริ่ม " if thai else
                      f"Check PRISM wiring and keep coil clear ({band}, {args.frames} frames). Type START: ")
            if input(prompt) != "START":
                return None
            started()
            data["status"] = "Checking board"
            config = bt.load_board()
            runner = cli.board_runner(args, config)
            transport = bt.RedPitayaTransport(runner, wiring_confirmed=True, allow_board_code=True,
                                              approved_vmax=args.vmax, board=bt.board_identity(config))
            owner = f"PRISM-R scope pid {os.getpid()} {status['started_utc']}"
            results: list = []
            interval: dict[str, float] | None = None
            try:
                track_frames(transport, template, decimation, args.frames, period, owner, status, results, on_frame)
                status["status"] = "COMPLETE"
            except BaseException as exc:
                status.update(status="STOPPED", error=f"{type(exc).__name__}: {exc}")
                raise
            finally:
                if transport.outputs_enabled:
                    status["status"] = "STOP_UNCONFIRMED"
                if results:
                    cli.save_coil_frames(folder, template, results, status)
                gaps = np.diff(times)
                if len(gaps):
                    interval = dict(mean=float(gaps.mean()), min=float(gaps.min()), max=float(gaps.max()))
                status.update(agent_sha256=runner.agent_sha256, frame_times_s=times, frame_interval_s=interval,
                              finished_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
                (folder / "status.json").write_text(json_text(status), encoding="utf-8")
                if rows:
                    lines = [",".join(CSV_KEYS)] + [",".join("" if r[k] is None else str(r[k]) for k in CSV_KEYS)
                                                    for r in rows]
                    (folder / "metrics.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
            print("ยืนยันปิดเอาต์พุตแล้ว" if thai else "Outputs off confirmed.")
            dt = interval["mean"] if interval else period
            refresh["snapshot"] = lambda: (folder / "scope.html").write_text(
                html(dict(data, source="REPLAY / BOARD FRAMES", status="Complete", dt=dt)), encoding="utf-8")
            refresh["snapshot"]()
            data["status"] = "Complete"
            print("บันทึกแล้ว" if thai else "Saved", folder)
            input("กด Enter เพื่อปิดหน้าดูข้อมูล " if thai else "Press Enter to close the viewer. ")
        except BaseException:
            data["status"] = "Stopped · check terminal"
            time.sleep(.25)
            raise
    return folder


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    g = p.add_mutually_exclusive_group()
    g.add_argument("--live", action="store_true", help="One finite board run after terminal confirmation")
    g.add_argument("--stream-demo", action="store_true", help="Paced simulation through the local HTTP viewer")
    p.add_argument("--lang", choices=("en", "th"), help="Initial GUI language (otherwise browser preference)")
    g.add_argument("--replay", type=Path)
    g.add_argument("--demo", action="store_true")
    g.add_argument("--distance-demo", action="store_true", help="Offline RF calibration exercise with five simulated gaps")
    g.add_argument("--rf-runs", nargs=3, type=Path, metavar=("AIR", "TEST", "RETURN"),
                   help="Replay three Phase 3A RF runs, with a frame-index axis")
    g.add_argument("--board-frames", action="store_true",
                   help="Finite frames through the proven `board frame` session (needs --band)")
    g.add_argument("--replay-frames", type=Path, nargs="+", metavar="RUN",
                   help="Recorded board-frame run folders of one band, in time order")
    p.add_argument("--band", choices=tuple(BANDS), help="--board-frames: low (19.5-176 kHz) or rf (5-45 MHz)")
    p.add_argument("--air-frames", type=int,
                   help="baseline frames, coil clear (board frames: default 12; replay of older runs: 3)")
    p.add_argument("--period", type=float, help="--board-frames: seconds between frames (0.125..2, default 0.125)")
    p.add_argument("--rf", action="store_true", help="RF tracker. With --live transmits 5–45 MHz on OUT1")
    p.add_argument("--frames", type=int, help="RF 24–56, low band 100–210; board frames: default 120 (15 s)")
    p.add_argument("--name", help="Run name, kept in note.json beside the run (also editable with ✎)")
    p.add_argument("--note", help="Run note, kept in note.json beside the run (also editable with ✎)")
    p.add_argument("--out", type=Path, default=Path("runs"))
    p.add_argument("--vmax", type=float)
    p.add_argument("--askpass")
    for key in ("--enable-stream", "--coil-wiring", "--allow-board-code", "--no-open"):
        p.add_argument(key, action="store_true")
    args = p.parse_args()
    try:
        make_note(args.name, args.note)
        if args.board_frames:
            if args.band is None or args.rf:
                raise ValueError("--board-frames needs --band low or rf (not --rf)")
            args.frames = 120 if args.frames is None else args.frames
            args.air_frames = 12 if args.air_frames is None else args.air_frames
        else:
            if args.frames is None:
                args.frames = dma.ba.RF_MAX if args.rf else 180
            check_count(args.frames, args.rf)
    except ValueError as exc:
        p.error(str(exc))
    args.out.mkdir(exist_ok=True, parents=True)
    folder = Path(tempfile.mkdtemp(dir=args.out, prefix="scope-"))
    if args.board_frames:
        try:
            board_frames(args, folder)
        except ValueError as exc:
            p.error(str(exc))
    elif args.replay_frames:
        path = folder / "scope.html"
        air = 3 if args.air_frames is None else args.air_frames
        path.write_text(html(dict(frames_offline(args.replay_frames, air), language=args.lang)),
                        encoding="utf-8")
        print(path)
        if not args.no_open:
            webbrowser.open(path.resolve().as_uri())
    elif args.live or args.stream_demo:
        stream(args, folder)
    else:
        path = folder/"scope.html"
        if args.distance_demo:
            model = distance_demo()
        elif args.rf_runs:
            model = rf_runs(args.rf_runs)
        else:
            model = offline(args.replay, args.frames, args.rf)
        path.write_text(html(dict(model, language=args.lang)), encoding="utf-8")
        print(path)
        if not args.no_open:
            webbrowser.open(path.resolve().as_uri())


if __name__ == "__main__":
    main()
