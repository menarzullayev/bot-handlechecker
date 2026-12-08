"""Liveness for the long-running monitors (watch commands) on 127.0.0.1 (0008.22).

Only /health: a monitor makes no readiness promise. The port comes from HC_WATCH_HEALTH_PORT.
"""

import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DEFAULT_PORT = 8085
HOST = "127.0.0.1"


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path != "/health":
            self.send_response(404)
            self.end_headers()
            return
        body = b'{"status": "ok"}'
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        return None


def port_from_env(env: dict[str, str]) -> int:
    raw = env.get("HC_WATCH_HEALTH_PORT", "").strip()
    return int(raw) if raw else DEFAULT_PORT


def start_health(port: int | None = None) -> ThreadingHTTPServer:
    """Start /health in a daemon thread; port 0 picks a free port (tests)."""
    server = ThreadingHTTPServer(
        (HOST, port_from_env(dict(os.environ)) if port is None else port), _Handler
    )
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def start_watch_health() -> None:
    """Called by the watch commands before their loop starts."""
    start_health()
