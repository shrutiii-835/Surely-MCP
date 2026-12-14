"""
Runtime configuration for the Surely Report *agent* (Aetherion side).

The agent is an MCP client: it talks to the Surely MCP server over HTTP and
forwards the user's Bearer token. The platform / reports-api details live on the
MCP server (see mcp_server/config.py), not here.

Reads environment only (populated from ``.env`` in local dev). No secrets logged.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    mcp_url: str                  # Surely MCP server endpoint (streamable HTTP)
    bearer_token: str | None      # dev fallback user JWT to forward to the MCP server
    http_timeout_seconds: float
    bridge_port: int


def load_settings() -> Settings:
    return Settings(
        mcp_url=os.getenv("MCP_URL", "http://127.0.0.1:8900/mcp").strip(),
        bearer_token=(os.getenv("REPORTS_BEARER_TOKEN") or None),
        http_timeout_seconds=float(os.getenv("HTTP_TIMEOUT_SECONDS", "30")),
        bridge_port=int(os.getenv("BRIDGE_PORT", "8808")),
    )


settings = load_settings()
