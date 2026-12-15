"""
Configuration for the standalone Surely MCP server.

Two independent axes (2x2):

  - ``SURELY_PLATFORM`` = keystone | tenant  -> picks the reports-api base URL
    (keystone and tenant are separate platforms, each with its own reports-api).
  - ``SURELY_PERSONA``  = CLIENT | INTERNAL_EMPLOYEE -> picks the GraphQL root
    query (CLIENT -> ``reports`` (orgUnit-scoped), INTERNAL_EMPLOYEE ->
    ``internalReports`` (unrestricted)). These match reports-api's Persona enum;
    the persona must match the token being used.

So all four combinations are supported: keystone-CLIENT, keystone-INTERNAL_EMPLOYEE,
tenant-CLIENT, tenant-INTERNAL_EMPLOYEE.

Self-contained (no Aetherion deps) so the server can run anywhere reports-api is
reachable. No secrets logged.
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


class Persona(str, Enum):
    CLIENT = "CLIENT"                      # -> reports (orgUnit-scoped)
    INTERNAL_EMPLOYEE = "INTERNAL_EMPLOYEE"  # -> internalReports (unrestricted)


_ROOT_QUERY = {Persona.CLIENT: "reports", Persona.INTERNAL_EMPLOYEE: "internalReports"}

# Accept a few friendly spellings for SURELY_PERSONA.
_PERSONA_ALIASES = {
    "client": Persona.CLIENT,
    "internal": Persona.INTERNAL_EMPLOYEE,
    "internal_employee": Persona.INTERNAL_EMPLOYEE,
    "employee": Persona.INTERNAL_EMPLOYEE,
}


@dataclass(frozen=True)
class Settings:
    platform: Platform
    persona: Persona
    reports_api_url: str
    bearer_token: str | None      # fallback when a request carries no Authorization header
    http_timeout_seconds: float
    host: str
    port: int

    @property
    def root_query(self) -> str:
        """Query field for this persona: reports (client) | internalReports (internal)."""
        return _ROOT_QUERY[self.persona]


def _platform() -> Platform:
    raw = (os.getenv("SURELY_PLATFORM") or "keystone").strip().lower()
    try:
        return Platform(raw)
    except ValueError:
        return Platform.KEYSTONE


def _persona() -> Persona:
    raw = (os.getenv("SURELY_PERSONA") or "CLIENT").strip()
    alias = _PERSONA_ALIASES.get(raw.lower())
    if alias is not None:
        return alias
    try:
        return Persona(raw.upper())
    except ValueError:
        return Persona.CLIENT


def _reports_api_url(platform: Platform) -> str:
    """Base URL is chosen by PLATFORM (keystone vs tenant reports-api)."""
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
        persona=_persona(),
        reports_api_url=_reports_api_url(platform),
        bearer_token=(os.getenv("REPORTS_BEARER_TOKEN") or None),
        http_timeout_seconds=float(os.getenv("HTTP_TIMEOUT_SECONDS", "30")),
        host=os.getenv("MCP_HTTP_HOST", "127.0.0.1"),
        port=int(os.getenv("MCP_HTTP_PORT", "8900")),
    )


settings = load_settings()
