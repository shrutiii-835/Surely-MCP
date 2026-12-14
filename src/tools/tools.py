"""
Tool package for the Surely Report agent.

Importing them here registers their @tool decorators with the worker.

  - sr_parse_query.py   — NLP: question -> typed search filter (LLM + fallback)
  - sr_search_reports.py — run the filter against reports-api (persona-scoped)
  - sr_explain.py        — compose the plain-language answer (LLM + fallback)
"""

from __future__ import annotations

from . import (  # noqa: F401
    sr_explain,
    sr_parse_query,
    sr_search_reports,
)
