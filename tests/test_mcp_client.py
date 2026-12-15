"""The agent must understand every reply shape the MCP client can return."""

from types import SimpleNamespace

from utils.mcp_client import _normalise


def test_reads_list_of_json_strings():
    assert _normalise(['{"count": 1, "reports": []}']) == {"count": 1, "reports": []}


def test_reads_content_blocks():
    result = SimpleNamespace(content=[SimpleNamespace(text='{"count": 2}')])
    assert _normalise(result) == {"count": 2}


def test_unreadable_reply_is_reported_as_error():
    for reply in ([], ["not json"], None):
        assert _normalise(reply)["error"] == "unrecognised MCP result"
