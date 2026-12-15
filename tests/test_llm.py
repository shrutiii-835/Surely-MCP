"""LLM calls go through the AI gateway, and the reply is read correctly."""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from common_lib.utils import llm_audit

from tools.sr_parse_query import sr_parse_query
from utils import llm

REPLY = '{"statuses": ["COMPLETE"], "sort_field": "RECEIVED_ON"}'


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    for name in (
        "AI_GATEWAY_URL",
        "BIFROST_URL",
        "BIFROST_VIRTUAL_KEY",
        "AI_GATEWAY_KEY",
        "OPENAI_API_KEY",
        "OPENAI_MODEL_ID",
    ):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def gateway(monkeypatch):
    """A local stand-in for the AI gateway. Yields the requests it received."""
    received = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):  # noqa: N802
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            received.append({"auth": self.headers["Authorization"], "body": body})
            reply = {
                "id": "test",
                "object": "chat.completion",
                "created": 1,
                "model": body["model"],
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": REPLY},
                        "finish_reason": "stop",
                    }
                ],
                "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
            }
            data = json.dumps(reply).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("AI_GATEWAY_URL", f"http://127.0.0.1:{server.server_port}")
    # The SDK logs each call to the platform database; keep tests away from it.
    monkeypatch.setattr(llm_audit, "insert_llm_audit_record", lambda _token: None)
    yield received
    server.shutdown()
    server.server_close()


def test_provider_key_alone_does_not_enable_llm(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "provider-key")
    assert llm.llm_available() is False


@pytest.mark.parametrize("key_name", ["AI_GATEWAY_KEY", "BIFROST_VIRTUAL_KEY"])
def test_generate_returns_the_gateway_reply(monkeypatch, gateway, key_name):
    monkeypatch.setenv(key_name, "gateway-key")
    assert llm.llm_available() is True
    assert llm.generate("system", "user", temperature=0.2) == REPLY
    assert gateway[0]["auth"] == "Bearer gateway-key"
    assert gateway[0]["body"]["temperature"] == 0.2


async def test_question_is_parsed_by_the_llm(monkeypatch, gateway):
    monkeypatch.setenv("AI_GATEWAY_KEY", "gateway-key")
    parsed = await sr_parse_query("show completed reports")
    assert parsed["source"] == "llm"
    assert parsed["filter"] == {"statuses": ["COMPLETE"], "sort_field": "RECEIVED_ON"}
