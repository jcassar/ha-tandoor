"""Diagnostics: the settings without the token, the space, and the latest reading.

Copyright (c) 2026 Cassar & Son Industries L.L.C.
SPDX-License-Identifier: GPL-3.0-or-later
"""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_API_TOKEN
from homeassistant.core import HomeAssistant

from .const import CONF_FEED_TOKEN
from .coordinator import TandoorConfigEntry

TO_REDACT = {CONF_API_TOKEN, CONF_FEED_TOKEN, "created_by", "message", "image", "nav_logo", "custom_space_theme"}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: TandoorConfigEntry
) -> dict[str, Any]:
    """The diagnostics of one Tandoor space."""
    runtime = entry.runtime_data
    coordinator = runtime.coordinator
    data = coordinator.data
    out: dict[str, Any] = {
        "entry": dict(entry.data),
        "version": runtime.version,
        "space": runtime.space,
        "last_update_success": coordinator.last_update_success,
        "data": None
        if data is None
        else {
            "recipe_count": data.recipe_count,
            "meals": [meal.as_dict() for meal in data.meals],
            "shopping": [asdict(item) for item in data.shopping],
            "pantry": None if data.pantry is None else [asdict(item) for item in data.pantry],
        },
    }
    return async_redact_data(out, TO_REDACT)
