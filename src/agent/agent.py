"""
Surely Report Agent (AI-164 / AI-71 — Level 1).

Answers a plain-language request to find / filter / sort background-screening
reports, by reading reports-api and phrasing the result. Like OrderInsight, this
is a *deterministic orchestrator*: it performs no I/O itself. It
(1) parses the question into a typed filter, (2) runs the reports-api search,
(3) asks the explain tool to compose the answer. Every external side effect
(LLM calls, reports-api calls) lives in a @tool, so the Temporal history stays
replayable.

Access: the caller's Bearer token (``bearer_token`` in the payload) is forwarded
to reports-api, which scopes results to the user's persona. Filters only narrow.

The platform (keystone / tenant) and persona (client / internal employee) are set on
the MCP server, not here. See mcp_server/config.py.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from aetherion_sdk import agent, toolExecutor
from common_lib.utils.logger import setup_logger
from temporalio import workflow

logger = setup_logger(__name__)

_LLM_TIMEOUT = timedelta(minutes=2)
_HTTP_TIMEOUT = timedelta(seconds=45)


@agent(name="SurelyReportAgent")
async def SurelyReportAgent(payload: dict[str, Any]) -> list:
    """Find, filter and sort reports from one plain-language question.

    Payload:
        question (str, required):     the plain-language request.
        bearer_token (str, optional): the user's JWT to forward to reports-api
                                      (falls back to the configured dev token).
    """
    logger.info(f"Surely starting: workflow_id={workflow.info().workflow_id}")

    question = str(payload.get("question") or "").strip()
    bearer_token = payload.get("bearer_token") or None

    if not question:
        return [{"status": "error", "message": "'question' is required."}]

    # === Step 1: parse the question into a typed filter (NLP) ===
    parsed = await toolExecutor.execute(
        "sr_parse_query",
        question,
        start_to_close_timeout=_LLM_TIMEOUT,
    )
    search_filter: dict[str, Any] = parsed.get("filter", {})
    logger.info(f"Parsed filter ({parsed.get('source')}): {search_filter}")

    # === Step 2: run the search (persona-scoped by the token) ===
    results = await toolExecutor.execute(
        "sr_search_reports",
        search_filter,
        bearer_token,
        start_to_close_timeout=_HTTP_TIMEOUT,
    )

    # === Step 3: compose the plain-language answer ===
    explanation = await toolExecutor.execute(
        "sr_explain",
        question,
        results,
        start_to_close_timeout=_LLM_TIMEOUT,
    )
    answer = explanation.get("answer")

    status = "success"
    if results.get("error"):
        status = "completed_with_warnings"

    return [
        {
            "status": status,
            "question": question,
            "platform": results.get("platform"),
            "filter": search_filter,
            "answer": answer,
            "count": results.get("count", 0),
            "reports": results.get("reports", []),
            "search_error": results.get("error"),
        }
    ]
