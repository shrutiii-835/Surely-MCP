"""
Runtime configuration for the Surely Report agent + MCP server.

One knob decides everything platform-specific: ``SURELY_PLATFORM``.

  - ``keystone`` (client platform, the IQSE requirement) -> calls the client
    ``reports`` GraphQL query. Results are scoped to the signed-in client by the
    reports-api persona rules.
  - ``tenant`` (internal platform) -> calls the ``internalReports`` query.

Both platforms hit the SAME reports-api with the SAME filters/sort; only the
root query field and the base URL differ. This keeps one codebase ready for
both, as required.

Nothing here reaches out; it only reads environment (populated from ``.env`` in
local dev). No secrets are logged.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from enum import Enum

from dotenv import load_dotenv

load_dotenv()


class Platform(str, Enum):
    KEYSTONE = "keystone"  # client persona -> reports()
    TENANT = "tenant"      # internal persona -> internalReports()


# Which GraphQL root query each platform uses. Same ReportsFilter / ReportSort.
_ROOT_QUERY = {
    Platform.KEYSTONE: "reports",
    Platform.TENANT: "internalReports",
}


@dataclass(frozen=True)
class Settings:
    platform: Platform
    reports_api_url: str          # full GraphQL endpoint, e.g. https://.../graphql
    bearer_token: str | None      # dev only: a real user JWT grabbed over VPN
    http_timeout_seconds: float
    openai_api_key: str | None
    openai_model_id: str
    mcp_transport: str            # "stdio" (local) | "http" (service)
    mcp_http_host: str
    mcp_http_port: int
    bridge_port: int

    @property
    def root_query(self) -> str:
        """The GraphQL query field for this platform: reports | internalReports."""
        return _ROOT_QUERY[self.platform]


def _platform() -> Platform:
    raw = (os.getenv("SURELY_PLATFORM") or "keystone").strip().lower()
    try:
        return Platform(raw)
    except ValueError:
        return Platform.KEYSTONE


def _reports_api_url(platform: Platform) -> str:
    """Per-platform endpoint, falling back to a single shared override."""
    explicit = (
        os.getenv("KEYSTONE_REPORTS_API_URL")
        if platform is Platform.KEYSTONE
        else os.getenv("TENANT_REPORTS_API_URL")
    )
    return (explicit or os.getenv("REPORTS_API_URL") or "").strip()


def load_settings() -> Settings:
    platform = _platform()
    return Settings(
        platform=platform,
        reports_api_url=_reports_api_url(platform),
        bearer_token=(os.getenv("REPORTS_BEARER_TOKEN") or None),
        http_timeout_seconds=float(os.getenv("HTTP_TIMEOUT_SECONDS", "30")),
        openai_api_key=(os.getenv("OPENAI_API_KEY") or None),
        openai_model_id=os.getenv("OPENAI_MODEL_ID", "gpt-4o"),
        mcp_transport=(os.getenv("MCP_TRANSPORT", "stdio").strip().lower()),
        mcp_http_host=os.getenv("MCP_HTTP_HOST", "127.0.0.1"),
        mcp_http_port=int(os.getenv("MCP_HTTP_PORT", "8900")),
        bridge_port=int(os.getenv("BRIDGE_PORT", "8808")),
    )


# A module-level singleton is convenient; call load_settings() in tests to refresh.
settings = load_settings()
