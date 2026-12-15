"""
MCP client wrapper — the bridge from the Aetherion agent to the Surely MCP server.

Uses ``agent_lib.mcp_lib`` (the SDK's MCP support) to connect to the MCP server
over streamable HTTP, call ``search_reports``, and return its result. The user's
Bearer token is passed in the connect headers so the MCP server can forward it to
reports-api (persona scoping).

This is the one integration point that is new to this codebase (no existing
agent uses mcp_lib), so it is deliberately small and defensive: it normalises
whatever shape ``call_tool`` returns into a plain dict, and never leaks the token.
"""

from __future__ import annotations

import json
from datetime import timedelta
from typing import Any

from agent_lib.mcp_lib.clients.mcp_http import HTTPClient
from common_lib.utils.logger import setup_logger

from config import settings

logger = setup_logger(__name__)

_TOOL_NAME = "search_reports"


def _normalise(result: Any) -> dict[str, Any]:
    """Turn an MCP call_tool result into a plain dict, whatever shape it has."""
    if isinstance(result, dict):
        return result
    for attr in ("structuredContent", "structured_content", "data"):
        value = getattr(result, attr, None)
        if isinstance(value, dict):
            return value
    # The SDK's HTTPClient returns a plain list of text blocks (JSON strings).
    content = result if isinstance(result, list) else getattr(result, "content", None) or []
    for block in content:
        text = block if isinstance(block, str) else getattr(block, "text", None)
        if text:
            try:
                parsed = json.loads(text)
                if isinstance(parsed, dict):
                    return parsed
            except (json.JSONDecodeError, TypeError):
                continue
    return {"error": "unrecognised MCP result", "reports": [], "count": 0}


async def call_search_reports(
    filter_params: dict[str, Any],
    bearer_token: str | None,
) -> dict[str, Any]:
    """Connect to the MCP server, call search_reports, return its dict result."""
    token = bearer_token or settings.bearer_token
    headers = {"Authorization": f"Bearer {token}"} if token else None

    client = HTTPClient(name="surely", server_url=settings.mcp_url)
    await client.connect(headers=headers, timeout=timedelta(seconds=settings.http_timeout_seconds))
    try:
        result = await client.call_tool(_TOOL_NAME, {"params": filter_params})
        return _normalise(result)
    finally:
        await client.disconnect()
