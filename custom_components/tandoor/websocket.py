"""The data of the recipe picker card (frontend/tandoor-recipes-card.js), over Home Assistant's websocket.

tandoor/recipes answers with every recipe of a space: what the card lists (name, description, times, keywords) and
whether it has a picture, which the card then loads from the image view (views.py).

Copyright (c) 2026 Cassar & Son Industries L.L.C.
SPDX-License-Identifier: GPL-3.0-or-later
"""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback

from .api import TandoorError
from .const import DOMAIN, IMAGE_URL
from .coordinator import TandoorConfigEntry


@callback
def async_setup_websocket(hass: HomeAssistant) -> None:
    """Registers tandoor/recipes."""
    websocket_api.async_register_command(hass, ws_recipes)


def _keywords(recipe: dict[str, Any]) -> list[str]:
    return [
        str(k.get("label") or k.get("name"))
        for k in recipe.get("keywords") or []
        if isinstance(k, dict) and (k.get("label") or k.get("name"))
    ]


@websocket_api.websocket_command({vol.Required("type"): "tandoor/recipes", vol.Optional("space"): str})
@websocket_api.async_response
async def ws_recipes(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Every recipe of one space (by config entry ID or title; the only or first loaded one otherwise)."""
    entries: list[TandoorConfigEntry] = hass.config_entries.async_loaded_entries(DOMAIN)
    wanted = msg.get("space")
    if wanted:
        entries = [e for e in entries if wanted in (e.entry_id, e.title)]
    if not entries:
        connection.send_error(
            msg["id"],
            "not_found",
            f"No Tandoor space {wanted} is set up and loaded" if wanted else "No Tandoor space is set up and loaded",
        )
        return
    entry = entries[0]
    runtime = entry.runtime_data
    try:
        recipes = await runtime.client.async_all_recipes()
    except TandoorError as err:
        connection.send_error(msg["id"], "tandoor_error", f"Cannot read the recipes: {err}")
        return
    listed = []
    for recipe in recipes:
        if recipe.get("id") is None:
            continue
        recipe_id = int(recipe["id"])
        runtime.images[recipe_id] = recipe.get("image") or None
        listed.append(
            {
                "id": recipe_id,
                "name": recipe.get("name") or "",
                "description": recipe.get("description") or "",
                "keywords": _keywords(recipe),
                "working_time": recipe.get("working_time") or 0,
                "waiting_time": recipe.get("waiting_time") or 0,
                "servings": recipe.get("servings"),
                "rating": recipe.get("rating"),
                "updated_at": recipe.get("updated_at") or None,
                "url": runtime.client.recipe_url(recipe_id),
                "image": IMAGE_URL.format(entry_id=entry.entry_id, recipe_id=recipe_id)
                if recipe.get("image")
                else None,
            }
        )
    listed.sort(key=lambda r: r["name"].casefold())
    connection.send_result(
        msg["id"], {"space": entry.title, "entry_id": entry.entry_id, "recipes": listed}
    )
