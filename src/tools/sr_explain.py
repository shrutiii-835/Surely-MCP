"""
Explain tool.

Turns the search results into a short plain-language answer to the user's
question. The model receives ONLY the trimmed results and is told to answer from
them and never invent reports. Returns an ``error`` key instead of raising; if
the LLM is unavailable it falls back to a simple deterministic summary.
"""

from __future__ import annotations

import json
from typing import Any

from aetherion_sdk import tool
from common_lib.utils.logger import setup_logger

from utils.llm import generate, llm_available

logger = setup_logger(__name__)

_SYSTEM_PROMPT = """You are Surely, an assistant that reports search results in \
plain, simple words. Answer the user's question using ONLY the RESULTS provided. \
Rules:
- Lead with the direct answer (e.g. how many matched), then list the reports \
briefly: report number, candidate, status, and the key date.
- Never invent reports or fields not in the results.
- If there are no results, say so plainly and suggest loosening the filter.
- Be concise. No fluff."""


def _fallback_summary(results: dict[str, Any]) -> str:
    reports = results.get("reports") or []
    if results.get("error"):
        return f"Couldn't complete the search: {results['error']}"
    if not reports:
        return "No reports matched. Try widening the dates or status."
    lines = [f"Found {len(reports)} report(s):"]
    for r in reports[:10]:
        lines.append(
            f"- {r.get('report_number')} · {r.get('candidate_name') or 'n/a'} · "
            f"{r.get('status')} · {r.get('received_on') or ''}"
        )
    return "\n".join(lines)


@tool()
async def sr_explain(question: str, results: dict[str, Any]) -> dict[str, Any]:
    """Compose a plain-language answer from the search results."""
    question = (question or "").strip()

    if not llm_available():
        return {"answer": _fallback_summary(results), "source": "fallback_no_key"}

    user_content = json.dumps({"question": question, "results": results}, default=str, indent=2)
    try:
        answer = generate(_SYSTEM_PROMPT, user_content, temperature=0.2)
        return {"answer": answer or _fallback_summary(results), "source": "llm"}
    except Exception as e:  # noqa: BLE001
        logger.error(f"explain failed, using fallback: {e}")
        return {"answer": _fallback_summary(results), "source": "fallback_error", "error": str(e)}
