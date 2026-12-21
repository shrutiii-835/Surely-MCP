"""
Configuration for the standalone Surely MCP server.

The server calls one reports-api (keystone), set by ``REPORTS_API_URL``.

``SURELY_PERSONA`` = CLIENT | INTERNAL_EMPLOYEE picks the GraphQL root query
(CLIENT -> ``reports`` (orgUnit-scoped), INTERNAL_EMPLOYEE -> ``internalReports``
(unrestricted)). These match reports-api's Persona enum; the persona must match
the token being used. CLIENT is the default.

Self-contained (no Aetherion deps) so the server can run anywhere reports-api is
reachable. No secrets logged.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from enum import Enum

from dotenv import load_dotenv

load_dotenv()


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


def _persona() -> Persona:
    raw = (os.getenv("SURELY_PERSONA") or "CLIENT").strip()
    alias = _PERSONA_ALIASES.get(raw.lower())
    if alias is not None:
        return alias
    try:
        return Persona(raw.upper())
    except ValueError:
        return Persona.CLIENT


def load_settings() -> Settings:
    return Settings(
        persona=_persona(),
        reports_api_url=(os.getenv("REPORTS_API_URL") or "").strip(),
        bearer_token=(os.getenv("REPORTS_BEARER_TOKEN") or None),
        http_timeout_seconds=float(os.getenv("HTTP_TIMEOUT_SECONDS", "30")),
        host=os.getenv("MCP_HTTP_HOST", "127.0.0.1"),
        port=int(os.getenv("MCP_HTTP_PORT", "8900")),
    )


settings = load_settings()
