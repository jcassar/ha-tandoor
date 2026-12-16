"""The data of the cards (frontend/), over Home Assistant's websocket.

tandoor/recipes answers with every recipe of a space: what the recipe picker card lists (name, description, times,
keywords) and whether it has a picture, which the card then loads from the image view (views.py).

tandoor/calendar_feed answers with the meal plan's calendar feed addresses (feed.py), for the meals card's "Add to
my calendar".

tandoor/meals answers with the meal plan of a range of days, for the meals card: each meal with its type, time,
servings and note, and its recipe's description, times, keywords and picture; with the meal types (to plan a recipe
dropped on a day) and what is left on the shopping list, with its To-do list's entity.

Copyright (c) 2026 Cassar & Son Industries L.L.C.
SPDX-License-Identifier: GPL-3.0-or-later
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from .api import TandoorError
from .const import DOMAIN, IMAGE_URL
from .coordinator import TandoorConfigEntry, meal_times, to_meal
from .feed import feed_urls

MEALS_MOST_DAYS = 62
SHOPPING_MOST = 100


@callback
def async_setup_websocket(hass: HomeAssistant) -> None:
    """Registers tandoor/recipes."""
    websocket_api.async_register_command(hass, ws_recipes)
    websocket_api.async_register_command(hass, ws_meals)
    websocket_api.async_register_command(hass, ws_calendar_feed)


def _entry(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> TandoorConfigEntry | None:
    """The space asked for (by config entry ID or title), else the only or first loaded one; None, with the error
    sent, when there is none."""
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
        return None
    return entries[0]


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
    if (entry := _entry(hass, connection, msg)) is None:
        return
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


@websocket_api.websocket_command(
    {
        vol.Required("type"): "tandoor/meals",
        vol.Optional("space"): str,
        vol.Optional("start"): vol.Date(),
        vol.Optional("days", default=7): vol.All(int, vol.Range(min=1, max=MEALS_MOST_DAYS)),
    }
)
@websocket_api.async_response
async def ws_meals(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """The meals planned from start (today when left out) for days days, in order, with their recipes."""
    if (entry := _entry(hass, connection, msg)) is None:
        return
    runtime = entry.runtime_data
    today = dt_util.now().date()
    # vol.Date() checks the date but keeps it as text.
    start: date = dt_util.parse_date(msg["start"]) if msg.get("start") else today
    end = start + timedelta(days=msg["days"] - 1)
    try:
        raw = await runtime.client.async_meal_plans(start, end)
        types = await runtime.client.async_meal_types()
    except TandoorError as err:
        connection.send_error(msg["id"], "tandoor_error", f"Cannot read the meal plan: {err}")
        return
    times = meal_times(entry)
    meals = []
    for item in raw:
        if (meal := to_meal(item, times)) is None:
            continue
        out = meal.as_dict(runtime.client)  # with to_date for a meal over several days
        recipe = item.get("recipe") if isinstance(item.get("recipe"), dict) else None
        if recipe and meal.recipe_id is not None:
            runtime.images[meal.recipe_id] = recipe.get("image") or None
            out.update(
                description=recipe.get("description") or "",
                keywords=_keywords(recipe),
                working_time=recipe.get("working_time") or 0,
                waiting_time=recipe.get("waiting_time") or 0,
                image=IMAGE_URL.format(entry_id=entry.entry_id, recipe_id=meal.recipe_id)
                if recipe.get("image")
                else None,
            )
        meals.append((meal.sort_key(), out))
    meals.sort(key=lambda m: m[0])
    data = runtime.coordinator.data
    to_buy = data.to_buy if data else []
    todo = next(
        (
            e.entity_id
            for e in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
            if e.domain == "todo"
        ),
        None,
    )
    connection.send_result(
        msg["id"],
        {
            "space": entry.title,
            "entry_id": entry.entry_id,
            "today": today.isoformat(),
            "start": start.isoformat(),
            "end": end.isoformat(),
            "meal_plan_url": runtime.client.meal_plan_url,
            "meals": [m[1] for m in meals],
            "meal_types": [
                {"id": t.get("id"), "name": t.get("name") or "", "time": (t.get("time") or "")[:5] or times.get(str(t.get("id")))}
                for t in sorted(types, key=lambda t: t.get("order") or 0)
                if t.get("id") is not None
            ],
            "shopping": {
                "count": len(to_buy),
                "items": [{"id": i.id, "summary": i.summary, "recipe": i.recipe} for i in to_buy[:SHOPPING_MOST]],
                "todo_entity_id": todo,
            },
        },
    )


@websocket_api.websocket_command({vol.Required("type"): "tandoor/calendar_feed", vol.Optional("space"): str})
@callback
def ws_calendar_feed(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """The calendar feed's addresses: from outside (Home Assistant Cloud or the external URL) and at home."""
    if (entry := _entry(hass, connection, msg)) is None:
        return
    connection.send_result(msg["id"], {"space": entry.title, "entry_id": entry.entry_id, **feed_urls(hass, entry)})
