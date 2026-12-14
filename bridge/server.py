"""
Local bridge for the Surely chat widget — the "dummy chatbot on the client UI".

A tiny stdlib HTTP server (no extra deps) that serves a mock IQSE reports page
with a chat widget, and runs the SAME agent the platform would run. It lets you
demo end-to-end locally over VPN without standing up the real client UI.

  GET  /      -> the mock reports page + chat widget (static/index.html)
  POST /ask   -> {question} -> {answer, tool_calls}

The agent talks to the MCP server in-process, which calls reports-api with the
dev Bearer token from .env (a real user JWT grabbed over VPN). Read-only.

Run from the project root (VPN connected):
    uv run python bridge/server.py
Then open http://localhost:8808/
"""

from __future__ import annotations

import asyncio
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

# Put the project root on sys.path so `src....` imports resolve when run directly.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.agent.agent import ask  # noqa: E402
from src.config import settings  # noqa: E402

STATIC_DIR = Path(__file__).resolve().parent / "static"


class Handler(BaseHTTPRequestHandler):
    def _send(self, code: int, body: bytes, content_type: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        path = "index.html" if self.path in ("/", "") else self.path.lstrip("/")
        file_path = (STATIC_DIR / path).resolve()
        if not str(file_path).startswith(str(STATIC_DIR)) or not file_path.is_file():
            self._send(404, b"Not found", "text/plain")
            return
        ctype = "text/html" if file_path.suffix == ".html" else "application/octet-stream"
        self._send(200, file_path.read_bytes(), f"{ctype}; charset=utf-8")

    def do_POST(self) -> None:  # noqa: N802
        if self.path != "/ask":
            self._send(404, b"Not found", "text/plain")
            return
        length = int(self.headers.get("Content-Length", "0"))
        try:
            payload = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            self._send(400, b'{"answer":"Bad JSON"}', "application/json")
            return
        try:
            result = asyncio.run(ask(payload.get("question", "")))
        except Exception as exc:  # noqa: BLE001
            result = {"status": "error", "answer": f"Agent error: {exc}"}
        body = json.dumps(result, default=str).encode("utf-8")
        self._send(200, body, "application/json; charset=utf-8")

    def log_message(self, *args) -> None:  # keep the console quiet
        pass


def main() -> None:
    print(
        f"Surely bridge on http://localhost:{settings.bridge_port}/  "
        f"(platform={settings.platform.value}, Ctrl+C to stop)"
    )
    ThreadingHTTPServer(("127.0.0.1", settings.bridge_port), Handler).serve_forever()


if __name__ == "__main__":
    main()
