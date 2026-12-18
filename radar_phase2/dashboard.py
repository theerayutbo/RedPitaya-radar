"""Loopback-only UI. The only POST operation is in-memory simulation."""

from http.server import BaseHTTPRequestHandler, HTTPServer
import json

from .core import Scene, analyze, simulate
from .output import html


def serve(data, port):
    page = html(data).encode()

    class Dashboard(BaseHTTPRequestHandler):
        def send(self, status, body, mime="application/json"):
            self.send_response(status)
            self.send_header("Content-Type", mime + "; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Frame-Options", "DENY")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path == "/":
                self.send(200, page, "text/html")
            else:
                self.send_error(404)

        def do_POST(self):
            if self.path != "/simulate":
                self.send_error(404)
                return
            if self.headers.get_content_type() != "application/json":
                self.send_error(415)
                return
            try:
                n = int(self.headers.get("Content-Length", "0"))
                if not 0 < n <= 8192:
                    raise ValueError("Expected a small scene description")
                scene = Scene.parse(json.loads(self.rfile.read(n)))
                payload = analyze(simulate(scene), scene)
                self.send(200, json.dumps(payload, allow_nan=False).encode())
            except (TypeError, ValueError, OverflowError) as exc:
                self.send(400, json.dumps({"error": str(exc)}).encode())

    with HTTPServer(("127.0.0.1", port), Dashboard) as server:
        print(
            f"PRISM-R   http://127.0.0.1:{server.server_port}/   Ctrl-C to stop",
            flush=True,
        )
        server.serve_forever()
