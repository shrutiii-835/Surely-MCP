"""The parser keeps only values keystone's reports-api understands."""

from tools.sr_parse_query import _sanitize


def test_tenant_only_status_is_dropped():
    assert _sanitize({"statuses": ["COURT_HOLIDAY", "COMPLETE"]}) == {"statuses": ["COMPLETE"]}
