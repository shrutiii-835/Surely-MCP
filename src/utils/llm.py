"""
Sanctioned LLM access for the Surely Report agent.

The platform's publish policy forbids calling the OpenAI client classes directly
(they bypass the AI gateway). All model calls go through
``agent_lib.llm.LlmFactory``, which returns a gateway-routed client. ``generate()``
is a thin "system + user prompt -> text" helper so the tools don't repeat the
factory wiring.
"""

from __future__ import annotations

import os

from agent_lib.llm.llm_factory import LlmFactory
from agent_lib.llm.models import OpenAIConfig
from common_lib.utils.logger import setup_logger
from dotenv import load_dotenv

load_dotenv()
logger = setup_logger(__name__)

AGENT_NAME = "SurelyReportAgent"


def llm_available() -> bool:
    return bool(os.getenv("OPENAI_API_KEY"))


def generate(system_prompt: str, user_prompt: str, temperature: float = 0.0) -> str:
    """Run one LLM call via the sanctioned factory and return the full text.

    Raises RuntimeError if no API key is configured so callers can fall back.
    """
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY not set")

    config = OpenAIConfig(
        model_id=os.getenv("OPENAI_MODEL_ID", "gpt-4o"),
        api_key=api_key,
        temperature=temperature,
    )
    llm = LlmFactory.get_llm_connection(config, agent_name=AGENT_NAME, guardrails_config=None)

    prompt = f"{system_prompt}\n\n{user_prompt}"
    chunks = llm.call_llm_sync("", prompt)
    return "".join(getattr(c, "content", "") or "" for c in chunks).strip()
