"""
Local bridge for the Surely agent.

A tiny stdlib HTTP endpoint (no extra deps) that runs the SAME pipeline the
deployed agent runs (parse -> search -> explain) by calling the tools directly
(they are plain awaitables), without the Temporal runtime. This is the local
endpoint the real UI chatbot (in the `ui` repo) POSTs to during development.

  POST /ask  -> {question, bearer_token?} -> {answer, count, reports, filter}

CORS is open for local dev so the UI dev server can call it. It reads the
project .env for reports-api + LLM config, so the worker's VPN access applies
here too. Read-only.

Run from the project root (VPN connected):
    uv run python bridge/server.py
"""

from __future__ import annotations

import asyncio
import inspect
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

# Put `src` on sys.path so tools import as `tools.X` / `utils.X` — the SAME
# layout the Aetherion runtime uses on the platform (src is the package root).
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from config import settings  # noqa: E402
from tools.sr_explain import sr_explain  # noqa: E402
from tools.sr_parse_query import sr_parse_query  # noqa: E402
from tools.sr_search_reports import sr_search_reports  # noqa: E402


async def _call(fn, *args):
    """Call a tool whether the @tool wrapper returns a value or an awaitable."""
    result = fn(*args)
    return await result if inspect.isawaitable(result) else result


async def _orchestrate(question: str, bearer_token: str | None) -> dict:
    """Same flow as the agent: parse -> search -> explain."""
    question = (question or "").strip()
    if not question:
        return {"status": "error", "answer": "Please ask a question."}

    parsed = await _call(sr_parse_query, question)
    search_filter = parsed.get("filter", {})

    results = await _call(sr_search_reports, search_filter, bearer_token)
    explanation = await _call(sr_explain, question, results)

    return {
        "status": "completed_with_warnings" if results.get("error") else "success",
        "answer": explanation.get("answer"),
        "filter": search_filter,
        "count": results.get("count", 0),
        "reports": results.get("reports", []),
        "search_error": results.get("error"),
    }


class Handler(BaseHTTPRequestHandler):
    def _cors(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")

    def _send(self, code: int, body: bytes, content_type: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self._cors()
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self) -> None:  # noqa: N802 - CORS preflight
        self.send_response(204)
        self._cors()
        self.end_headers()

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
        # Token: explicit body field, else the Authorization header the UI sends.
        token = payload.get("bearer_token")
        if not token:
            auth = self.headers.get("Authorization", "")
            if auth.lower().startswith("bearer "):
                token = auth[7:].strip()
        try:
            result = asyncio.run(_orchestrate(payload.get("question", ""), token))
        except Exception as e:  # noqa: BLE001
            result = {"status": "error", "answer": f"Agent error: {e}"}
        body = json.dumps(result, default=str).encode("utf-8")
        self._send(200, body, "application/json; charset=utf-8")

    def log_message(self, *args) -> None:  # keep the console quiet
        pass


def main() -> None:
    print(
        f"Surely bridge on http://localhost:{settings.bridge_port}/ask  "
        f"(platform={settings.platform.value}, Ctrl+C to stop)"
    )
    ThreadingHTTPServer(("127.0.0.1", settings.bridge_port), Handler).serve_forever()


if __name__ == "__main__":
    main()
