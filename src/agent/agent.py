"""
Surely Report agent.

A minimal but real agent: model + MCP tools + system prompt + loop. It connects
to the Surely MCP server **in-process** (FastMCP in-memory transport), so there
is no second process to run in local dev, yet the call path is true MCP.

Loop: user question -> model picks ``search_reports_tool`` and fills its typed
params -> MCP runs it -> model reads the result -> model writes the answer. The
model never writes a query; it only fills the validated schema.

Accuracy guards live in the prompt: today's date is given (no date math by the
model), enums are closed (invalid values are rejected by the tool), and the
model is told to ask instead of guess.
"""

from __future__ import annotations

import json
from datetime import date
from typing import Any

from fastmcp import Client

from src.agent import llm
from src.config import settings
from src.mcp_server.server import mcp

MAX_TOOL_ROUNDS = 4


def _system_prompt() -> str:
    return (
        "You are Surely, an assistant that finds background-screening reports.\n"
        f"Today's date is {date.today().isoformat()}. Resolve relative dates "
        "(e.g. 'last month') yourself and pass absolute ISO dates (YYYY-MM-DD).\n"
        f"You are running on the {settings.platform.value} platform.\n\n"
        "Use the search_reports_tool to answer. Rules:\n"
        "- Fill only the fields the question mentions; leave the rest empty.\n"
        "- Use only the allowed enum values; never invent a status or sort field.\n"
        "- If the request is ambiguous (unclear status, name, or date range), "
        "ask one short clarifying question instead of guessing.\n"
        "- After the tool returns, answer in plain language and, if helpful, list "
        "the matching reports (report number, candidate, status, date)."
    )


def _mcp_tools_to_openai(tools: list[Any]) -> list[dict[str, Any]]:
    """Convert MCP tool definitions to OpenAI tool specs."""
    specs: list[dict[str, Any]] = []
    for tool in tools:
        specs.append(
            {
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": tool.description or "",
                    "parameters": tool.inputSchema,
                },
            }
        )
    return specs


def _tool_result_text(result: Any) -> str:
    """FastMCP returns structured content; prefer the JSON data, fall back to text."""
    data = getattr(result, "data", None)
    if data is not None:
        return json.dumps(data, default=str)
    structured = getattr(result, "structured_content", None)
    if structured is not None:
        return json.dumps(structured, default=str)
    blocks = getattr(result, "content", None) or []
    return "\n".join(getattr(b, "text", "") for b in blocks) or "{}"


async def ask(question: str) -> dict[str, Any]:
    """Answer one plain-language question. Returns the answer plus a trace."""
    question = (question or "").strip()
    if not question:
        return {"status": "error", "answer": "Please ask a question."}
    if not llm.available():
        return {"status": "error", "answer": "OPENAI_API_KEY is not configured."}

    messages: list[dict[str, Any]] = [
        {"role": "system", "content": _system_prompt()},
        {"role": "user", "content": question},
    ]
    tool_calls_made: list[dict[str, Any]] = []

    async with Client(mcp) as client:
        openai_tools = _mcp_tools_to_openai(await client.list_tools())

        for _ in range(MAX_TOOL_ROUNDS):
            message = llm.chat(messages, tools=openai_tools)
            calls = message.tool_calls or []

            if not calls:
                return {
                    "status": "success",
                    "answer": message.content or "",
                    "tool_calls": tool_calls_made,
                }

            messages.append(
                {
                    "role": "assistant",
                    "content": message.content,
                    "tool_calls": [
                        {
                            "id": c.id,
                            "type": "function",
                            "function": {"name": c.function.name, "arguments": c.function.arguments},
                        }
                        for c in calls
                    ],
                }
            )

            for call in calls:
                try:
                    args = json.loads(call.function.arguments or "{}")
                except json.JSONDecodeError:
                    args = {}
                result = await client.call_tool(call.function.name, args)
                text = _tool_result_text(result)
                tool_calls_made.append({"name": call.function.name, "arguments": args})
                messages.append(
                    {"role": "tool", "tool_call_id": call.id, "content": text}
                )

    return {
        "status": "partial",
        "answer": "I couldn't finish within the allowed tool rounds. Please narrow the request.",
        "tool_calls": tool_calls_made,
    }
