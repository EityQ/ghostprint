"""Loopback-only HTTP server that serves the probe page and receives
the fingerprint payload.

Security posture: binds 127.0.0.1 only (never a routable interface),
serves one inline page with no external resources, accepts one JSON
payload at POST /collect with a size cap, and sends restrictive
headers (CSP default-src 'self' with inline script/style allowed only
because the page is a single self-contained document; no framing, no
referrer, no caching).
"""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .page import PAGE_HTML
from .signals import analyze

MAX_BODY_BYTES = 256 * 1024
HOST = "127.0.0.1"

_SECURITY_HEADERS = [
    ("Content-Security-Policy",
     "default-src 'none'; script-src 'unsafe-inline'; "
     "style-src 'unsafe-inline'; connect-src 'self'; "
     "base-uri 'none'; form-action 'none'; frame-ancestors 'none'"),
    ("X-Content-Type-Options", "nosniff"),
    ("X-Frame-Options", "DENY"),
    ("Referrer-Policy", "no-referrer"),
    ("Cache-Control", "no-store"),
]


class GhostprintServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, port=8765):
        self.payload = None
        self.payload_received = threading.Event()
        ThreadingHTTPServer.__init__(self, (HOST, port), _Handler)

    @property
    def url(self):
        return "http://%s:%d/" % (HOST, self.server_address[1])

    def wait_for_payload(self, timeout=None):
        """Serve until a valid payload arrives or timeout expires.

        Returns the payload dict, or None on timeout. The server is
        shut down before returning either way.
        """
        thread = threading.Thread(target=self.serve_forever,
                                  kwargs={"poll_interval": 0.05})
        thread.daemon = True
        thread.start()
        try:
            self.payload_received.wait(timeout)
        finally:
            self.shutdown()
            self.server_close()
            thread.join(timeout=2)
        return self.payload


class _Handler(BaseHTTPRequestHandler):
    server_version = "ghostprint"
    sys_version = ""

    def log_message(self, fmt, *args):
        pass  # keep the terminal clean

    def _send(self, status, body, content_type):
        data = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        for name, value in _SECURITY_HEADERS:
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(data)

    def _json(self, status, obj):
        self._send(status, json.dumps(obj), "application/json")

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            self._send(200, PAGE_HTML, "text/html; charset=utf-8")
        elif self.path == "/health":
            self._json(200, {"ok": True})
        else:
            self._json(404, {"error": "not found"})

    def do_POST(self):
        if self.path != "/collect":
            self._json(404, {"error": "not found"})
            return
        length = self.headers.get("Content-Length")
        try:
            length = int(length) if length is not None else -1
        except ValueError:
            length = -1
        if length < 0:
            self._json(411, {"error": "content-length required"})
            return
        if length > MAX_BODY_BYTES:
            self._json(413, {"error": "payload too large"})
            return
        raw = self.rfile.read(length)
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            self._json(400, {"error": "body must be valid JSON"})
            return
        try:
            analyze(payload)  # validate: object with real signals
        except ValueError as exc:
            self._json(400, {"error": str(exc)})
            return
        self.server.payload = payload
        self._json(200, {"ok": True})
        self.server.payload_received.set()

    def do_PUT(self):
        self._json(405, {"error": "method not allowed"})

    do_DELETE = do_PUT
    do_PATCH = do_PUT
