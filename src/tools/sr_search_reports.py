"""
Report search tool.

Calls the Surely MCP server's ``search_reports`` tool (which calls reports-api)
and returns its result. This is the agent -> MCP -> GraphQL hop: the typed filter
from sr_parse_query goes over MCP, and the caller's Bearer token is forwarded so
reports-api scopes results to the user's persona. Returns an ``error`` key
instead of raising.
"""

from __future__ import annotations

from typing import Any

from aetherion_sdk import tool
from common_lib.utils.logger import setup_logger

from utils.mcp_client import call_search_reports

logger = setup_logger(__name__)


@tool()
async def sr_search_reports(
    filter_params: dict[str, Any],
    bearer_token: str | None = None,
) -> dict[str, Any]:
    """Search reports via the MCP server. ``filter_params`` is sr_parse_query's output."""
    try:
        return await call_search_reports(filter_params or {}, bearer_token)
    except Exception as e:  # noqa: BLE001
        logger.error(f"MCP search failed: {e}")
        return {"error": f"MCP call failed: {e}", "reports": [], "count": 0}
