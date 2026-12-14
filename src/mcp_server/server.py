"""
Surely MCP server.

A FastMCP server that exposes the Level-1 toolbox. Right now that is one tool,
``search_reports``; AI-128 (Criminal Monitoring) will add siblings here without
touching the core.

Transports:
  - ``stdio`` (default, local dev / in-process agent): run with no network.
  - ``http`` (service / production): Streamable HTTP so each request can carry
    the user's ``Authorization`` header, which the tool forwards to reports-api.

The server stays a passive toolbox: it validates input (Pydantic) and calls
reports-api. The thinking (NLP -> filters) lives in the agent, not here.
"""

from __future__ import annotations

from typing import Any

from fastmcp import FastMCP
from fastmcp.server.dependencies import get_http_headers

from src.config import settings
from src.tools.search_reports import (
    ReportsApiError,
    SearchReportsInput,
    search_reports,
)

mcp: FastMCP = FastMCP(name="SurelyReportMCP")


def _bearer_from_request() -> str | None:
    """In HTTP mode, pull the caller's Bearer token from the request headers.

    Returns None in stdio mode (no HTTP request), so the tool falls back to the
    configured dev token.
    """
    try:
        headers = get_http_headers()
    except Exception:  # noqa: BLE001 - not in an HTTP request context
        return None
    auth = headers.get("authorization") or headers.get("Authorization")
    if auth and auth.lower().startswith("bearer "):
        return auth[7:].strip()
    return None


@mcp.tool
def search_reports_tool(params: SearchReportsInput) -> dict[str, Any]:
    """Search background-screening reports with typed filters and sorting.

    Fill only the fields the question mentions. Returns a trimmed list of
    reports (report number, status, score, dates, candidate name/email) scoped
    to what the signed-in user is allowed to see.
    """
    token = _bearer_from_request()
    try:
        return search_reports(params, bearer_token=token)
    except ReportsApiError as exc:
        return {"error": str(exc), "reports": [], "count": 0}


def main() -> None:
    if settings.mcp_transport == "http":
        mcp.run(
            transport="streamable-http",
            host=settings.mcp_http_host,
            port=settings.mcp_http_port,
        )
    else:
        mcp.run()  # stdio


if __name__ == "__main__":
    main()
