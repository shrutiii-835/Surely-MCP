"""
reports-api access for the Surely MCP server.

Holds the closed vocabularies (mirroring the SDL), the typed filter, and a
deterministic GraphQL builder + caller. No DB: reports-api owns the data and the
persona scoping. The caller's Bearer token is forwarded unchanged.
"""

from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from typing import Any

import httpx
from pydantic import BaseModel, Field, field_validator

from mcp_server.config import Platform, Settings, settings

# Report statuses that exist only on the tenant schema. Keystone's reports-api
# does not define these ReportStatus values, so sending one there is a GraphQL
# error. Strip them from the filter when targeting keystone; if nothing is left,
# fail clearly instead of running a search with no status filter.
_TENANT_ONLY_STATUSES = {"COURT_HOLIDAY"}

# The candidate-email filter field is named differently per platform:
#   keystone -> candidateEmailAddress   tenant -> candidateEmail
_CANDIDATE_EMAIL_FIELD = {
    Platform.KEYSTONE: "candidateEmailAddress",
    Platform.TENANT: "candidateEmail",
}


class ReportStatus(str, Enum):
    COMPLETE = "COMPLETE"
    CLEAR = "CLEAR"
    IN_PROCESS = "IN_PROCESS"
    NEEDS_REVIEW = "NEEDS_REVIEW"
    IN_DISPUTE = "IN_DISPUTE"
    CANCELLING = "CANCELLING"
    CANCELLED = "CANCELLED"
    CLIENT_ACTION_NEEDED = "CLIENT_ACTION_NEEDED"
    DRAFT = "DRAFT"
    SENT_TO_STATE = "SENT_TO_STATE"
    COURT_DELAY = "COURT_DELAY"
    COURT_CLOSED = "COURT_CLOSED"
    COURT_HOLIDAY = "COURT_HOLIDAY"
    PENDING_CANDIDATE = "PENDING_CANDIDATE"
    EXPIRED_CANDIDATE = "EXPIRED_CANDIDATE"
    DEFERRED = "DEFERRED"
    CANDIDATE_UNABLE_TO_VALIDATE = "CANDIDATE_UNABLE_TO_VALIDATE"


class ReportSortField(str, Enum):
    RECEIVED_ON = "RECEIVED_ON"
    DUE_ON = "DUE_ON"
    COMPLETED_ON = "COMPLETED_ON"
    CANDIDATE_NAME = "CANDIDATE_NAME"
    REPORT_NUMBER = "REPORT_NUMBER"
    STATUS = "STATUS"
    SCORE = "SCORE"
    ORG_UNIT_NAME = "ORG_UNIT_NAME"
    CLIENT_NAME = "CLIENT_NAME"


class SortDirection(str, Enum):
    ASC = "ASC"
    DESC = "DESC"


MAX_LIMIT = 100
DEFAULT_LIMIT = 20


class SearchFilter(BaseModel):
    """Typed filter the agent fills. Every field optional; dates are ISO (YYYY-MM-DD)."""

    query_text: str | None = None
    statuses: list[ReportStatus] | None = None
    score_labels: list[str] | None = None
    candidate_first_name: str | None = None
    candidate_last_name: str | None = None
    candidate_email: str | None = None
    client_ids: list[str] | None = None
    org_unit_ids: list[str] | None = None
    from_date: date | None = None
    to_date: date | None = None
    last_modified_start: datetime | None = None
    last_modified_end: datetime | None = None
    sort_field: ReportSortField = ReportSortField.RECEIVED_ON
    sort_direction: SortDirection = SortDirection.DESC
    limit: int = Field(default=DEFAULT_LIMIT, ge=1, le=MAX_LIMIT)

    @field_validator("limit")
    @classmethod
    def _cap_limit(cls, v: int) -> int:
        return max(1, min(v, MAX_LIMIT))

    def to_graphql_variables(self, platform: Platform = Platform.TENANT) -> dict[str, Any]:
        """Build GraphQL variables. ``platform`` selects schema-specific field
        names and drops filter values the target schema does not define."""
        filt: dict[str, Any] = {}
        if self.statuses:
            statuses = [s.value for s in self.statuses]
            if platform is Platform.KEYSTONE:
                statuses = [s for s in statuses if s not in _TENANT_ONLY_STATUSES]
                if not statuses:
                    unsupported = ", ".join(s.value for s in self.statuses)
                    raise ReportsApiError(f"Status not available on keystone: {unsupported}.")
            filt["statuses"] = statuses
        if self.score_labels:
            filt["scoreLabels"] = self.score_labels
        if self.candidate_first_name:
            filt["candidateFirstName"] = self.candidate_first_name
        if self.candidate_last_name:
            filt["candidateLastName"] = self.candidate_last_name
        if self.candidate_email:
            filt[_CANDIDATE_EMAIL_FIELD[platform]] = self.candidate_email
        if self.client_ids:
            filt["clientIds"] = self.client_ids
        if self.org_unit_ids:
            filt["orgUnitIds"] = self.org_unit_ids
        if self.from_date:
            filt["fromDate"] = self.from_date.isoformat()
        if self.to_date:
            filt["toDate"] = self.to_date.isoformat()
        if self.last_modified_start:
            filt["lastModifiedOnStartDate"] = self.last_modified_start.isoformat()
        if self.last_modified_end:
            filt["lastModifiedOnEndDate"] = self.last_modified_end.isoformat()

        variables: dict[str, Any] = {
            "first": self.limit,
            "sortBy": {"field": self.sort_field.value, "direction": self.sort_direction.value},
        }
        if filt:
            variables["filter"] = filt
        if self.query_text:
            variables["queryString"] = self.query_text
        return variables


_NODE_FIELDS = """
      reportNumber
      reportNumberAlt
      status
      score { label type }
      receivedOn
      dueOn
      completedOn
      lastModifiedOn
      candidate { name { firstName middleName lastName } emailAddress }
"""


def build_query(root_query: str) -> str:
    """Same query for both platforms; only the root field name changes."""
    return f"""
query SearchReports($filter: ReportsFilter, $queryString: String, $first: Int, $sortBy: ReportSort) {{
  {root_query}(filter: $filter, queryString: $queryString, first: $first, sortBy: $sortBy) {{
    edges {{
      node {{{_NODE_FIELDS}    }}
    }}
    pageInfo {{ hasNextPage endCursor }}
  }}
}}
""".strip()


def _full_name(name: dict[str, Any] | None) -> str | None:
    if not name:
        return None
    joined = " ".join(
        p for p in (name.get("firstName"), name.get("middleName"), name.get("lastName")) if p
    )
    return joined or None


def _trim(node: dict[str, Any]) -> dict[str, Any]:
    score = node.get("score") or {}
    candidate = node.get("candidate") or {}
    return {
        "report_number": node.get("reportNumber"),
        "report_number_alt": node.get("reportNumberAlt"),
        "status": node.get("status"),
        "score_label": score.get("label"),
        "score_type": score.get("type"),
        "received_on": node.get("receivedOn"),
        "due_on": node.get("dueOn"),
        "completed_on": node.get("completedOn"),
        "last_modified_on": node.get("lastModifiedOn"),
        "candidate_name": _full_name(candidate.get("name")),
        "candidate_email": candidate.get("emailAddress"),
    }


class ReportsApiError(RuntimeError):
    """reports-api returned GraphQL errors or a non-200 response."""


def run_search(
    params: SearchFilter,
    bearer_token: str | None,
    cfg: Settings = settings,
) -> dict[str, Any]:
    """Run one report search (blocking httpx) and return trimmed results."""
    token = bearer_token or cfg.bearer_token
    if not cfg.reports_api_url:
        raise ReportsApiError("reports-api URL is not configured (set REPORTS_API_URL).")
    if not token:
        raise ReportsApiError("No Bearer token available to call reports-api.")

    query = build_query(cfg.root_query)
    resp = httpx.post(
        cfg.reports_api_url,
        json={"query": query, "variables": params.to_graphql_variables(cfg.platform)},
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        timeout=cfg.http_timeout_seconds,
    )
    if resp.status_code != 200:
        raise ReportsApiError(f"reports-api HTTP {resp.status_code}: {resp.text[:300]}")

    body = resp.json()
    if body.get("errors"):
        messages = "; ".join(e.get("message", "?") for e in body["errors"])
        raise ReportsApiError(f"reports-api GraphQL error: {messages}")

    connection = (body.get("data") or {}).get(cfg.root_query) or {}
    edges = connection.get("edges") or []
    reports = [_trim(edge["node"]) for edge in edges if edge.get("node")]
    page = connection.get("pageInfo") or {}
    return {
        "platform": cfg.platform.value,
        "persona": cfg.persona.value,
        "count": len(reports),
        "has_next_page": bool(page.get("hasNextPage")),
        "reports": reports,
    }
