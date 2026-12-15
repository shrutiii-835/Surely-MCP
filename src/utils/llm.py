"""
Sanctioned LLM access for the Surely Report agent.

The platform's publish policy forbids calling the OpenAI client classes directly
(they bypass the AI gateway). All model calls go through
``agent_lib.llm.LlmFactory``, which returns a gateway-routed client. ``generate()``
is a thin "system + user prompt -> text" helper so the tools don't repeat the
factory wiring. The gateway URL and key come from the environment
(``AI_GATEWAY_URL`` with ``AI_GATEWAY_KEY`` or ``BIFROST_VIRTUAL_KEY``), which the
platform sets for published agents. Provider keys are never used here.
"""

from __future__ import annotations

import os

from agent_lib.llm.llm_factory import LlmFactory
from common_lib.models.embeddings import Reference
from common_lib.utils.logger import setup_logger
from dotenv import load_dotenv

load_dotenv()
logger = setup_logger(__name__)

AGENT_NAME = "SurelyReportAgent"


def llm_available() -> bool:
    """True when an AI gateway key is configured."""
    return bool(os.getenv("BIFROST_VIRTUAL_KEY") or os.getenv("AI_GATEWAY_KEY"))


def generate(system_prompt: str, user_prompt: str, temperature: float = 0.0) -> str:
    """Run one LLM call via the sanctioned factory and return the full text.

    Raises if the AI gateway is not configured so callers can fall back.
    """
    config = LlmFactory.build_config(os.getenv("OPENAI_MODEL_ID", "gpt-4o"))
    config.temperature = temperature
    llm = LlmFactory.get_llm_connection(config, agent_name=AGENT_NAME, guardrails_config=None)

    prompt = f"{system_prompt}\n\n{user_prompt}"
    # The reference labels this call in the platform's LLM audit.
    response = llm.call_llm_sync(Reference(agent=AGENT_NAME), prompt)
    return (response.content or "").strip()
