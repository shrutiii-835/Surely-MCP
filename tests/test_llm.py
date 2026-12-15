"""LLM access is decided by the AI gateway key, not by a provider key."""

import pytest

from utils import llm


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    for name in ("AI_GATEWAY_URL", "BIFROST_VIRTUAL_KEY", "AI_GATEWAY_KEY", "OPENAI_API_KEY"):
        monkeypatch.delenv(name, raising=False)


def test_provider_key_alone_does_not_enable_llm(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    assert llm.llm_available() is False


def test_gateway_config_is_used(monkeypatch):
    monkeypatch.setenv("AI_GATEWAY_URL", "https://gateway.test")
    monkeypatch.setenv("BIFROST_VIRTUAL_KEY", "vk-test")
    seen = {}

    class FakeConnection:
        def call_llm_sync(self, *_args):
            return []

    def fake_connect(config, **_kwargs):
        seen["config"] = config
        return FakeConnection()

    monkeypatch.setattr(llm.LlmFactory, "get_llm_connection", staticmethod(fake_connect))
    assert llm.llm_available() is True
    llm.generate("system", "user", temperature=0.2)
    assert seen["config"].base_url.startswith("https://gateway.test")
    assert seen["config"].temperature == 0.2
