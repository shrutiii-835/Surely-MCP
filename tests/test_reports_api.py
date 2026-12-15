"""Status filtering and token handling when calling reports-api."""

from dataclasses import replace

import httpx
import pytest

from mcp_server.config import Platform, settings
from mcp_server.reports_api import ReportsApiError, SearchFilter, run_search


def test_tenant_only_status_fails_clearly_on_keystone():
    with pytest.raises(ReportsApiError, match="COURT_HOLIDAY"):
        SearchFilter(statuses=["COURT_HOLIDAY"]).to_graphql_variables(Platform.KEYSTONE)


def test_supported_statuses_are_kept_on_keystone():
    search = SearchFilter(statuses=["COMPLETE", "COURT_HOLIDAY"])
    variables = search.to_graphql_variables(Platform.KEYSTONE)
    assert variables["filter"]["statuses"] == ["COMPLETE"]


def test_tenant_keeps_court_holiday():
    variables = SearchFilter(statuses=["COURT_HOLIDAY"]).to_graphql_variables(Platform.TENANT)
    assert variables["filter"]["statuses"] == ["COURT_HOLIDAY"]


def test_user_token_wins_over_fallback(monkeypatch):
    sent = {}

    def fake_post(url, **kwargs):
        sent.update(kwargs["headers"])
        return httpx.Response(200, json={"data": {}})

    monkeypatch.setattr(httpx, "post", fake_post)
    cfg = replace(settings, reports_api_url="http://reports.test", bearer_token="fallback")
    run_search(SearchFilter(), "user-token", cfg)
    assert sent["Authorization"] == "Bearer user-token"


def test_search_without_any_token_is_refused():
    cfg = replace(settings, reports_api_url="http://reports.test", bearer_token=None)
    with pytest.raises(ReportsApiError, match="No Bearer token"):
        run_search(SearchFilter(), None, cfg)
