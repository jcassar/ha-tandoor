"""The data of the cards (frontend/), over Home Assistant's websocket.

tandoor/recipes answers with every recipe of a space: what the recipe picker card lists (name, description, times,
keywords) and whether it has a picture, which the card then loads from the image view (views.py).

tandoor/recipe answers with one recipe in full, for the Tandoor card: its times, servings, keywords and picture,
its steps with their instructions (Markdown, as Tandoor keeps them) and ingredients (amount for the recipe's
servings, unit, food, note), and its pages in Tandoor. tandoor/translate gives the same, translated to the user's
language by an AI task (translate.py). tandoor/links gives Tandoor's own pages (meal plan, shopping,
import, search, books) for the card's shortcuts.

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
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from .api import TandoorError, TandoorResponseError
from .const import DOMAIN, IMAGE_URL
from .coordinator import TandoorConfigEntry, meal_times, to_meal
from .feed import feed_urls
from .translate import CACHE_MOST, cache_key, clean_code, save_translations, translate_recipe

MEALS_MOST_DAYS = 62
SHOPPING_MOST = 100


@callback
def async_setup_websocket(hass: HomeAssistant) -> None:
    """Registers tandoor/recipes."""
    websocket_api.async_register_command(hass, ws_recipes)
    websocket_api.async_register_command(hass, ws_meals)
    websocket_api.async_register_command(hass, ws_calendar_feed)
    websocket_api.async_register_command(hass, ws_recipe)
    websocket_api.async_register_command(hass, ws_translate)
    websocket_api.async_register_command(hass, ws_links)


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


def _named(item: Any) -> tuple[str, str]:
    """A unit's or a food's name and plural ("" when it has none)."""
    if not isinstance(item, dict):
        return "", ""
    name = str(item.get("name") or "")
    return name, str(item.get("plural_name") or "") or name


def _ingredient(raw: dict[str, Any]) -> dict[str, Any]:
    unit, units = _named(raw.get("unit"))
    food, foods = _named(raw.get("food"))
    no_amount = bool(raw.get("no_amount"))
    amount = raw.get("amount")
    return {
        "header": bool(raw.get("is_header")),
        "amount": None if no_amount or not amount else float(amount),
        "unit": unit,
        "unit_plural": units,
        "food": food,
        "food_plural": foods,
        "note": str(raw.get("note") or ""),
        # What was imported, for an ingredient Tandoor could not split into amount, unit and food.
        "text": str(raw.get("original_text") or "") if not food else "",
    }


def _links(client: Any) -> dict[str, str]:
    return {
        "tandoor": client.url,
        "meal_plan": client.meal_plan_url,
        "shopping": f"{client.url}/shopping",
        "import": f"{client.url}/recipe/import",
        "search": f"{client.url}/advanced-search",
        "books": f"{client.url}/books",
    }


class _RecipeError(Exception):
    """tandoor/recipe's error code and message."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


async def _recipe_out(entry: TandoorConfigEntry, recipe_id: int) -> dict[str, Any]:
    """One recipe in full, as tandoor/recipe gives it."""
    runtime = entry.runtime_data
    try:
        recipe = await runtime.client.async_get_recipe(recipe_id)
    except TandoorResponseError as err:
        if err.status == 404:
            raise _RecipeError("not_found", f"Tandoor has no recipe {recipe_id}") from err
        raise _RecipeError("tandoor_error", f"Cannot read the recipe: {err}") from err
    except TandoorError as err:
        raise _RecipeError("tandoor_error", f"Cannot read the recipe: {err}") from err
    runtime.images[recipe_id] = recipe.get("image") or None
    steps = []
    for step in sorted((s for s in recipe.get("steps") or [] if isinstance(s, dict)), key=lambda s: s.get("order") or 0):
        steps.append(
            {
                "name": str(step.get("name") or ""),
                "instruction": str(step.get("instruction") or ""),
                "time": step.get("time") or 0,
                "ingredients": [
                    _ingredient(i)
                    for i in sorted(
                        (i for i in step.get("ingredients") or [] if isinstance(i, dict)),
                        key=lambda i: i.get("order") or 0,
                    )
                ],
            }
        )
    return {
        "space": entry.title,
        "entry_id": entry.entry_id,
        "id": recipe_id,
        "name": recipe.get("name") or "",
        "description": recipe.get("description") or "",
        "keywords": _keywords(recipe),
        "servings": recipe.get("servings") or 1,
        "servings_text": recipe.get("servings_text") or "",
        "working_time": recipe.get("working_time") or 0,
        "waiting_time": recipe.get("waiting_time") or 0,
        "rating": recipe.get("rating"),
        "last_cooked": recipe.get("last_cooked") or None,
        "updated_at": recipe.get("updated_at") or None,
        "source_url": recipe.get("source_url") or None,
        "url": runtime.client.recipe_url(recipe_id),
        "image": IMAGE_URL.format(entry_id=entry.entry_id, recipe_id=recipe_id) if recipe.get("image") else None,
        "steps": steps,
        "links": _links(runtime.client),
    }


@websocket_api.websocket_command(
    {
        vol.Required("type"): "tandoor/recipe",
        vol.Required("recipe_id"): vol.All(int, vol.Range(min=1)),
        vol.Optional("space"): str,
    }
)
@websocket_api.async_response
async def ws_recipe(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """One recipe in full: its steps, with their ingredients and instructions."""
    if (entry := _entry(hass, connection, msg)) is None:
        return
    try:
        connection.send_result(msg["id"], await _recipe_out(entry, msg["recipe_id"]))
    except _RecipeError as err:
        connection.send_error(msg["id"], err.code, str(err))


@websocket_api.websocket_command(
    {
        vol.Required("type"): "tandoor/translate",
        vol.Required("recipe_id"): vol.All(int, vol.Range(min=1)),
        vol.Required("language"): vol.All(str, vol.Length(min=2, max=12)),
        vol.Optional("from"): vol.All(str, vol.Length(min=2, max=12)),
        vol.Optional("entity_id"): str,
        vol.Optional("space"): str,
    }
)
@websocket_api.async_response
async def ws_translate(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """One recipe in full, translated to language by an AI task (translate.py); kept (and saved) once translated."""
    if (entry := _entry(hass, connection, msg)) is None:
        return
    runtime = entry.runtime_data
    target = clean_code(msg["language"])
    try:
        recipe = await _recipe_out(entry, msg["recipe_id"])
    except _RecipeError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    key = cache_key(recipe, target)
    if key in runtime.translations:
        runtime.translations.move_to_end(key)
        connection.send_result(msg["id"], runtime.translations[key])
        return
    source = clean_code(msg["from"]) if msg.get("from") else "the language it is written in"
    try:
        translated = await translate_recipe(hass, recipe, source, target, msg.get("entity_id"))
    except HomeAssistantError as err:
        connection.send_error(msg["id"], "translation_failed", str(err))
        return
    runtime.translations[key] = translated
    while len(runtime.translations) > CACHE_MOST:
        runtime.translations.popitem(last=False)
    if runtime.translations_store is not None:
        save_translations(runtime.translations_store, runtime.translations)
    connection.send_result(msg["id"], translated)


@websocket_api.websocket_command({vol.Required("type"): "tandoor/links", vol.Optional("space"): str})
@callback
def ws_links(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Tandoor's own pages: the meal plan, the shopping list, recipe import, search and books."""
    if (entry := _entry(hass, connection, msg)) is None:
        return
    connection.send_result(
        msg["id"], {"space": entry.title, "entry_id": entry.entry_id, **_links(entry.runtime_data.client)}
    )
