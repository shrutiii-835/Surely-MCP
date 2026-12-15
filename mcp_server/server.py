"""
Surely MCP server.

A FastMCP server exposing the Level-1 toolbox over MCP. Today that is one tool,
``search_reports``; AI-128 (Criminal Monitoring) and AI-33 (WISMO) add siblings
here without touching the core.

The Aetherion agent connects to this over HTTP (streamable) via
``agent_lib.mcp_lib`` and forwards the user's Bearer token in the request
headers; the tool passes that token to reports-api, which applies the user's
persona scope.

Run (streamable HTTP):
    uv run python -m mcp_server.server     # serves on MCP_HTTP_HOST:MCP_HTTP_PORT
"""

from __future__ import annotations

from typing import Any

from fastmcp import FastMCP
from fastmcp.server.dependencies import get_http_headers

from mcp_server.config import settings
from mcp_server.reports_api import ReportsApiError, SearchFilter, run_search

mcp: FastMCP = FastMCP(name="SurelyReportMCP")


def _bearer_from_request() -> str | None:
    """Pull the caller's Bearer token from the request headers (None if absent)."""
    try:
        # FastMCP strips credential headers unless they are asked for by name.
        headers = get_http_headers(include={"authorization"})
    except Exception:  # noqa: BLE001 - not in an HTTP request context
        return None
    auth = headers.get("authorization")
    if auth and auth.lower().startswith("bearer "):
        return auth[7:].strip()
    return None


@mcp.tool
def search_reports(params: SearchFilter) -> dict[str, Any]:
    """Search background-screening reports with typed filters and sorting.

    Fill only the fields the question mentions. Returns a trimmed list of reports
    (report number, status, score, dates, candidate name/email) scoped to what
    the signed-in user is allowed to see.
    """
    token = _bearer_from_request()
    try:
        return run_search(params, token)
    except ReportsApiError as exc:
        return {"error": str(exc), "reports": [], "count": 0}


def main() -> None:
    mcp.run(transport="streamable-http", host=settings.host, port=settings.port)


if __name__ == "__main__":
    main()
