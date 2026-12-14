"""
Configuration for the standalone Surely MCP server.

Self-contained (no Aetherion deps) so the server can run anywhere the reports-api
is reachable. ``SURELY_PLATFORM`` picks the GraphQL root query:

  - ``keystone`` (client / IQSE) -> reports
  - ``tenant``   (internal)       -> internalReports
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from enum import Enum

from dotenv import load_dotenv

load_dotenv()


class Platform(str, Enum):
    KEYSTONE = "keystone"
    TENANT = "tenant"


_ROOT_QUERY = {Platform.KEYSTONE: "reports", Platform.TENANT: "internalReports"}


@dataclass(frozen=True)
class Settings:
    platform: Platform
    reports_api_url: str
    bearer_token: str | None      # fallback when a request carries no Authorization header
    http_timeout_seconds: float
    host: str
    port: int

    @property
    def root_query(self) -> str:
        return _ROOT_QUERY[self.platform]


def _platform() -> Platform:
    raw = (os.getenv("SURELY_PLATFORM") or "keystone").strip().lower()
    try:
        return Platform(raw)
    except ValueError:
        return Platform.KEYSTONE


def _reports_api_url(platform: Platform) -> str:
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
        host=os.getenv("MCP_HTTP_HOST", "127.0.0.1"),
        port=int(os.getenv("MCP_HTTP_PORT", "8900")),
    )


settings = load_settings()
