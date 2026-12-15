"""The user's own token must reach reports-api, ahead of the dev fallback."""

import fastmcp.server.dependencies as deps
from starlette.requests import Request

from mcp_server.server import _bearer_from_request


def _use_request(monkeypatch, headers):
    request = Request({"type": "http", "headers": headers})
    monkeypatch.setattr(deps, "get_http_request", lambda: request)


def test_reads_user_token_from_request(monkeypatch):
    _use_request(monkeypatch, [(b"authorization", b"Bearer user-token")])
    assert _bearer_from_request() == "user-token"


def test_no_token_when_header_is_missing(monkeypatch):
    _use_request(monkeypatch, [])
    assert _bearer_from_request() is None
