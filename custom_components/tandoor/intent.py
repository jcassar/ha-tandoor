"""The voice intent TandoorWhatsFor: "what's for dinner?", for any voice assistant of Home Assistant.

An AI voice assistant (Google AI, OpenAI, Ollama ... with "Assist" control) gets it as a tool, with its description,
and calls it with the question in plain words: by itself up to Home Assistant 2026.11, through llm.py from 2026.12. Home Assistant's own assistant matches sentences instead: the
"What's for dinner" blueprint (blueprints/) gives it the sentences. The answer comes from whatsfor.py.

Copyright (c) 2026 Cassar & Son Industries L.L.C.
SPDX-License-Identifier: GPL-3.0-or-later
"""

from __future__ import annotations

import voluptuous as vol

from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv, intent

from .api import TandoorError
from .const import DOMAIN
from .whatsfor import answer

INTENT_WHATS_FOR = "TandoorWhatsFor"


async def async_setup_intents(hass: HomeAssistant) -> None:
    """Registers TandoorWhatsFor."""
    intent.async_register(hass, WhatsForIntent())


class WhatsForIntent(intent.IntentHandler):
    """Says what is planned in Tandoor's meal plan."""

    intent_type = INTENT_WHATS_FOR
    description = (
        "Tells what is planned to eat, from the household's Tandoor meal plan: what's for dinner, lunch or breakfast, "
        "today, tonight, tomorrow, yesterday or on a weekday, or the next meal. Use it for any question about meals, "
        "the menu or what we are eating. Answer with its speech as it is."
    )
    slot_schema = {
        vol.Optional("question"): vol.All(cv.string, vol.Length(max=200)),
    }

    async def async_handle(self, intent_obj: intent.Intent) -> intent.IntentResponse:
        hass = intent_obj.hass
        slots = self.async_validate_slots(intent_obj.slots)
        question = slots.get("question", {}).get("value")
        response = intent_obj.create_response()
        entries = hass.config_entries.async_loaded_entries(DOMAIN)
        if not entries:
            response.async_set_speech("Tandoor is not set up in Home Assistant.")
            return response
        try:
            result = await answer(entries[0], question)
        except TandoorError:
            response.async_set_speech("I could not reach Tandoor to read the meal plan.")
            return response
        response.async_set_speech(result["speech"])
        response.async_set_speech_slots({"meals": result["meals"]})
        return response
