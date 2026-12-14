"""
Query-parsing tool (the NLP step).

Turns a plain-language question into the typed ``SearchFilter`` the search tool
runs. The model does *slot-filling* only — it fills a fixed schema, it never
writes a query. Guards: closed enums, today's date injected (no date math by the
model), strict-JSON output, and a safe fallback (plain text search) if the LLM
is unavailable or returns junk.

Returns ``{"filter": {...}}`` plus a ``source`` tag. Never raises.
"""

from __future__ import annotations

import json
from datetime import date
from typing import Any

from aetherion_sdk import tool
from common_lib.utils.logger import setup_logger

from utils.enums import ReportSortField, ReportStatus, SortDirection
from utils.llm import generate, llm_available

logger = setup_logger(__name__)

# Keys the search tool understands; anything else the model emits is dropped.
_ALLOWED_KEYS = {
    "query_text",
    "statuses",
    "score_labels",
    "candidate_first_name",
    "candidate_last_name",
    "candidate_email",
    "client_ids",
    "org_unit_ids",
    "from_date",
    "to_date",
    "last_modified_start",
    "last_modified_end",
    "sort_field",
    "sort_direction",
    "limit",
}
_VALID_STATUSES = {s.value for s in ReportStatus}
_VALID_SORT_FIELDS = {f.value for f in ReportSortField}
_VALID_DIRECTIONS = {d.value for d in SortDirection}

_SYSTEM_PROMPT = """You convert a question about background-screening reports into a \
strict JSON filter. Today's date is {today}; resolve relative dates (e.g. "last \
month") yourself and output absolute dates as YYYY-MM-DD. Return ONLY JSON with \
any of these keys (omit the ones the question doesn't mention):

  query_text            : free text to match a report number or candidate name
  statuses              : list from {statuses}
  score_labels          : list of score label strings
  candidate_first_name  : string
  candidate_last_name   : string
  candidate_email       : string
  from_date             : YYYY-MM-DD (received on/after)
  to_date               : YYYY-MM-DD (received on/before)
  sort_field            : one of {sort_fields}
  sort_direction        : ASC or DESC
  limit                 : integer 1-100

Use ONLY the allowed enum values; never invent a status or sort field. If the \
question is unclear, return an empty object {{}}."""


def _parse_json(raw: str) -> dict[str, Any]:
    text = raw.strip()
    if text.startswith("```"):
        text = text.strip("`")
        text = text[text.find("{") : text.rfind("}") + 1]
    data = json.loads(text)
    return data if isinstance(data, dict) else {}


def _sanitize(data: dict[str, Any]) -> dict[str, Any]:
    """Keep only known keys and valid enum values; drop the rest silently."""
    out: dict[str, Any] = {}
    for key, value in data.items():
        if key not in _ALLOWED_KEYS or value in (None, "", [], {}):
            continue
        if key == "statuses" and isinstance(value, list):
            valid = [v for v in value if v in _VALID_STATUSES]
            if valid:
                out["statuses"] = valid
        elif key == "sort_field":
            if value in _VALID_SORT_FIELDS:
                out["sort_field"] = value
        elif key == "sort_direction":
            if value in _VALID_DIRECTIONS:
                out["sort_direction"] = value
        else:
            out[key] = value
    return out


@tool()
async def sr_parse_query(question: str) -> dict[str, Any]:
    """Parse a plain-language report question into a typed search filter."""
    question = (question or "").strip()
    if not question:
        return {"filter": {}, "source": "default"}

    if not llm_available():
        return {"filter": {"query_text": question}, "source": "fallback_no_key"}

    prompt = _SYSTEM_PROMPT.format(
        today=date.today().isoformat(),
        statuses=sorted(_VALID_STATUSES),
        sort_fields=sorted(_VALID_SORT_FIELDS),
    )
    try:
        raw = generate(prompt, f"Question: {question}", temperature=0)
        parsed = _sanitize(_parse_json(raw))
        # Always keep the raw text as a fallback match if the model found no fields.
        if not parsed:
            return {"filter": {"query_text": question}, "source": "llm_empty"}
        return {"filter": parsed, "source": "llm"}
    except Exception as e:  # noqa: BLE001
        logger.error(f"parse_query failed, using text fallback: {e}")
        return {"filter": {"query_text": question}, "source": "fallback_error", "error": str(e)}
