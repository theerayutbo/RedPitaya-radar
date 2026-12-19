"""Phase 3E EN/TH coil scope. The default is an offline simulation."""
import argparse
import json
import re
import secrets
import tempfile
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import numpy as np
from radar_phase2 import dma_stream as dma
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
    detector = rf.Tracker() if radio else Detector()
    for i, pair in enumerate(seq):
        if radio:
            row = detector.step(pair, i, float(times[i]) if times is not None else i*rf.PERIOD)
        else:
            row = signals(pair, detector, i, (i+1)*PERIOD)
        data["frames"].append(row)
    return data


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
    token = "/" + secrets.token_urlsafe(18) + "/"
    body = html(dict(data, streaming=True)).encode()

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
            self.send_response(200)
            self.send_header("Content-Type", mime+"; charset=utf-8")
            self.send_header("Cache-Control","no-store")
            self.send_header("Referrer-Policy","no-referrer")
            self.send_header("X-Frame-Options","DENY")
            self.send_header("Content-Length",str(len(content)))
            self.end_headers()
            self.wfile.write(content)

    raw, detector = [], rf.Tracker() if radio else Detector()

    def accept(i, elapsed, pair):
        if radio and ((not i and elapsed != 0) or (i and elapsed <= data["frames"][-1]["t"])):
            raise ValueError("RF trigger timing discontinuity")
        frame = detector.step(pair, i, elapsed) if radio else signals(pair, detector, i, elapsed)
        raw.append(pair)
        data["frames"].append(frame)
        data["status"] = "Receiving"

    with ThreadingHTTPServer(("127.0.0.1", 0), Viewer) as server:
        server.expected_host = "127.0.0.1:"+str(server.server_port)
        url = "http://"+server.expected_host+token
        threading.Thread(target=server.serve_forever, daemon=True).start()
        print("Read-only scope", url, flush=True)
        if not args.no_open:
            webbrowser.open(url)
        try:
            if args.stream_demo:
                input("กด Enter เพื่อเริ่มสตรีมจำลอง " if thai else "Press Enter to stream simulated frames. ")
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
            snapshot = dict(data, source="REPLAY / " + source, status="Complete")
            (folder / "scope.html").write_text(html(snapshot), encoding="utf-8")
            data["status"] = "Complete"
            print("บันทึกแล้ว" if thai else "Saved", folder)
            input("กด Enter เพื่อปิดหน้าดูข้อมูล " if thai else "Press Enter to close the viewer. ")
        except BaseException:
            data["status"] = "Stopped · check terminal"
            time.sleep(.25)
            raise
        finally:
            server.shutdown()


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
    p.add_argument("--rf", action="store_true", help="RF tracker. With --live transmits 5–45 MHz on OUT1")
    p.add_argument("--frames", type=int, help="RF 24–56, low band 100–210")
    p.add_argument("--out", type=Path, default=Path("runs"))
    p.add_argument("--vmax", type=float)
    p.add_argument("--askpass")
    for key in ("--enable-stream", "--coil-wiring", "--allow-board-code", "--no-open"):
        p.add_argument(key, action="store_true")
    args = p.parse_args()
    if args.frames is None:
        args.frames = dma.ba.RF_MAX if args.rf else 180
    try:
        check_count(args.frames, args.rf)
    except ValueError as exc:
        p.error(str(exc))
    args.out.mkdir(exist_ok=True, parents=True)
    folder = Path(tempfile.mkdtemp(dir=args.out, prefix="scope-"))
    if args.live or args.stream_demo:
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
