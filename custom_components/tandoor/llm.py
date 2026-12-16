"""The voice intent as a tool for AI voice assistants (Google AI, OpenAI, Ollama ... with Assist control).

From Home Assistant 2026.12, an integration offers its intents to AI assistants through this platform (the llm
integration loads it); before, every intent was offered by itself, and this file is not loaded.

Copyright (c) 2026 Cassar & Son Industries L.L.C.
SPDX-License-Identifier: GPL-3.0-or-later
"""

from __future__ import annotations

from homeassistant.components.llm import LLMTools
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import intent
from homeassistant.helpers.llm import LLM_API_ASSIST, IntentTool, LLMContext, ToolAnnotations

from .const import DOMAIN
from .intent import INTENT_WHATS_FOR

# It reads the meal plan and changes nothing; Tandoor is the household's own.
READ_ONLY = ToolAnnotations(read_only=True, destructive=False, idempotent=True, open_world=False)


@callback
def async_get_tools(hass: HomeAssistant, llm_context: LLMContext, api_id: str) -> LLMTools | None:
    """tandoor__whats_for, for the Assist API, while a Tandoor space is set up."""
    if api_id != LLM_API_ASSIST or not hass.config_entries.async_loaded_entries(DOMAIN):
        return None
    handler = next((h for h in intent.async_get(hass) if h.intent_type == INTENT_WHATS_FOR), None)
    if handler is None:
        return None
    tool = IntentTool(
        f"{DOMAIN}__whats_for", handler, title="What's for dinner", integration=DOMAIN, annotations=READ_ONLY
    )
    return LLMTools(tools=[tool])
