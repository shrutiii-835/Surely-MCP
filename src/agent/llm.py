"""
LLM access for the Surely agent.

A real agent needs *function calling* (the model chooses the tool and fills its
params), so this uses the OpenAI chat-completions tools API directly. It is kept
behind this thin module so it can later be swapped for the sanctioned AI gateway
once that supports tool calling, without touching the agent loop.
"""

from __future__ import annotations

from typing import Any

from openai import OpenAI

from src.config import settings

_client: OpenAI | None = None


def available() -> bool:
    return bool(settings.openai_api_key)


def _get_client() -> OpenAI:
    global _client
    if _client is None:
        if not settings.openai_api_key:
            raise RuntimeError("OPENAI_API_KEY not set")
        _client = OpenAI(api_key=settings.openai_api_key)
    return _client


def chat(
    messages: list[dict[str, Any]],
    tools: list[dict[str, Any]] | None = None,
    temperature: float = 0.0,
) -> Any:
    """One chat-completion turn. temperature 0 for deterministic filter-filling.

    Returns the raw ``message`` object (which may contain ``tool_calls``).
    """
    kwargs: dict[str, Any] = {
        "model": settings.openai_model_id,
        "messages": messages,
        "temperature": temperature,
    }
    if tools:
        kwargs["tools"] = tools
        kwargs["tool_choice"] = "auto"
    response = _get_client().chat.completions.create(**kwargs)
    return response.choices[0].message
