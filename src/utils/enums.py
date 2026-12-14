"""
Closed vocabularies used by the agent to validate the parsed filter before it is
sent to the MCP server. Kept in sync with the MCP server's SDL-mirrored enums.
"""

from __future__ import annotations

from enum import Enum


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
