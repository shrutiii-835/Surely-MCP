"""Filters and token handling when calling keystone's reports-api."""

from dataclasses import replace

import httpx
import pytest
from pydantic import ValidationError

from mcp_server.config import settings
from mcp_server.reports_api import ReportsApiError, SearchFilter, run_search


def test_email_filter_uses_keystone_field_name():
    variables = SearchFilter(candidate_email="a@b.com").to_graphql_variables()
    assert variables["filter"] == {"candidateEmailAddress": "a@b.com"}


def test_statuses_are_sent_as_given():
    variables = SearchFilter(statuses=["COMPLETE", "IN_PROCESS"]).to_graphql_variables()
    assert variables["filter"]["statuses"] == ["COMPLETE", "IN_PROCESS"]


def test_tenant_only_status_is_rejected():
    with pytest.raises(ValidationError):
        SearchFilter(statuses=["COURT_HOLIDAY"])


def test_user_token_wins_over_fallback(monkeypatch):
    sent = {}

    def fake_post(url, **kwargs):
        sent.update(kwargs["headers"])
        return httpx.Response(200, json={"data": {}})

    monkeypatch.setattr(httpx, "post", fake_post)
    cfg = replace(settings, reports_api_url="http://reports.test", bearer_token="fallback")
    result = run_search(SearchFilter(), "user-token", cfg)
    assert sent["Authorization"] == "Bearer user-token"
    assert "platform" not in result


def test_search_without_any_token_is_refused():
    cfg = replace(settings, reports_api_url="http://reports.test", bearer_token=None)
    with pytest.raises(ReportsApiError, match="No Bearer token"):
        run_search(SearchFilter(), None, cfg)


def test_search_without_url_is_refused():
    cfg = replace(settings, reports_api_url="", bearer_token="t")
    with pytest.raises(ReportsApiError, match="REPORTS_API_URL"):
        run_search(SearchFilter(), "t", cfg)
