"""Tiny reverse proxy used only by the UI race test.

It forwards everything to the app under test and can add a fixed delay to
selected requests, so that a stale response can be made to arrive after a
newer one. Nothing in the app under test is modified or monkeypatched.
"""

import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class _ProxyHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):  # keep test output quiet
        return

    def _forward(self):
        server = self.server
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else None
        if server.delay_predicate(self.path):
            time.sleep(server.delay_seconds)
        target = server.target.rstrip("/") + self.path
        headers = {
            key: value
            for key, value in self.headers.items()
            if key.lower()
            not in {"host", "content-length", "connection", "accept-encoding"}
        }
        request = Request(target, data=body, headers=headers, method=self.command)
        try:
            with urlopen(request, timeout=20) as response:
                payload = response.read()
                self._send(response.status, response.getheaders(), payload)
        except HTTPError as exc:
            payload = exc.read()
            self._send(exc.code, exc.headers.items(), payload)
        except (URLError, OSError):
            payload = b'{"detail":"proxy upstream error"}'
            self._send(502, [("Content-Type", "application/json")], payload)

    def _send(self, status, headers, payload):
        self.send_response(status)
        for key, value in headers:
            if key.lower() in {
                "content-length",
                "transfer-encoding",
                "connection",
                "content-encoding",
            }:
                continue
            self.send_header(key, value)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        if payload:
            self.wfile.write(payload)

    do_GET = _forward
    do_POST = _forward
    do_PATCH = _forward
    do_PUT = _forward
    do_DELETE = _forward


class DelayProxy(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, target, delay_predicate, delay_seconds=0.9):
        super().__init__(("127.0.0.1", 0), _ProxyHandler)
        self.target = target
        self.delay_predicate = delay_predicate
        self.delay_seconds = delay_seconds
