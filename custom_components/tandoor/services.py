"""The integration's actions: import a recipe, plan a meal, add to or send the shopping list, find recipes.

tandoor.import_recipe takes a web page's URL, HTML (a Joomla article, say), schema.org Recipe JSON, or a name with
ingredients and steps. Tandoor's importer reads it; a page it finds no recipe in is read here (recipe.py) and
given to the importer again as schema.org JSON. The recipe is then saved, with its picture.

Copyright (c) 2026 Cassar & Son Industries L.L.C.
SPDX-License-Identifier: GPL-3.0-or-later
"""

from __future__ import annotations

from datetime import date
import json
from typing import Any, NoReturn

import voluptuous as vol

from homeassistant.components import persistent_notification
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
    callback,
)
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv, entity_registry as er
from homeassistant.helpers.network import NoURLAvailableError, get_url
from homeassistant.util import dt as dt_util

from .api import TandoorClient, TandoorError, TandoorResponseError
from .const import ATTR_CONFIG_ENTRY_ID, DOMAIN, LOGGER
from .coordinator import TandoorConfigEntry, to_meal
from .whatsfor import answer
from .recipe import (
    build_schema,
    html_to_schema,
    ingredient_count,
    recipe_summary,
    recipe_to_html,
    to_recipe_payload,
)

SERVICE_IMPORT_RECIPE = "import_recipe"
SERVICE_ADD_TO_MEAL_PLAN = "add_to_meal_plan"
SERVICE_ADD_TO_SHOPPING_LIST = "add_to_shopping_list"
SERVICE_GET_RECIPES = "get_recipes"
SERVICE_GET_RECIPE = "get_recipe"
SERVICE_WHATS_FOR = "whats_for"
SERVICE_SEND_SHOPPING_LIST = "send_shopping_list"

ENTRY = {vol.Optional(ATTR_CONFIG_ENTRY_ID): cv.string}


def _url_or_none(value: Any) -> str | None:
    """A URL, or None for an empty value (a template such as {{ article.image or '' }})."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    return cv.url(value)


IMPORT_SCHEMA = vol.Schema(
    {
        **ENTRY,
        vol.Optional("url"): _url_or_none,
        vol.Optional("html"): cv.string,
        vol.Optional("json"): vol.Any(dict, cv.string),
        vol.Optional("name"): cv.string,
        vol.Optional("description"): cv.string,
        vol.Optional("ingredients"): vol.All(cv.ensure_list, [cv.string]),
        vol.Optional("steps"): vol.All(cv.ensure_list, [cv.string]),
        vol.Optional("servings"): vol.All(vol.Coerce(int), vol.Range(min=1, max=1000)),
        vol.Optional("image_url"): _url_or_none,
        vol.Optional("source_url"): _url_or_none,
        vol.Optional("keywords"): vol.All(cv.ensure_list, [cv.string]),
        vol.Optional("skip_duplicates", default=True): cv.boolean,
    }
)

WHATS_FOR_SCHEMA = vol.Schema({**ENTRY, vol.Optional("question"): vol.All(cv.string, vol.Length(max=200))})

MEAL_PLAN_SCHEMA = vol.Schema(
    {
        **ENTRY,
        vol.Optional("recipe_id"): vol.All(vol.Coerce(int), vol.Range(min=1)),
        vol.Optional("title"): vol.All(cv.string, vol.Length(max=64)),
        vol.Optional("date"): cv.date,
        vol.Optional("to_date"): cv.date,
        vol.Optional("meal_type"): cv.string,
        vol.Optional("servings"): vol.All(vol.Coerce(float), vol.Range(min=0.1, max=1000)),
        vol.Optional("note"): cv.string,
        vol.Optional("add_to_shopping_list", default=False): cv.boolean,
    }
)

SHOPPING_SCHEMA = vol.Schema(
    {
        **ENTRY,
        vol.Optional("recipe_id"): vol.All(vol.Coerce(int), vol.Range(min=1)),
        vol.Optional("servings"): vol.All(vol.Coerce(float), vol.Range(min=0.1, max=1000)),
        vol.Optional("items"): vol.All(cv.ensure_list, [cv.string]),
    }
)

SEND_SHOPPING_SCHEMA = vol.Schema(
    {
        **ENTRY,
        vol.Required("to"): vol.All(cv.string, vol.Length(min=3, max=255)),
        vol.Optional("target"): vol.All(cv.ensure_list, [cv.string]),
        vol.Optional("title"): vol.All(cv.string, vol.Length(max=100)),
        vol.Optional("notification", default=True): cv.boolean,
    }
)

GET_RECIPES_SCHEMA = vol.Schema(
    {
        **ENTRY,
        vol.Optional("query"): cv.string,
        vol.Optional("limit", default=10): vol.All(vol.Coerce(int), vol.Range(min=1, max=100)),
    }
)


GET_RECIPE_SCHEMA = vol.Schema(
    {
        **ENTRY,
        vol.Optional("recipe_id"): vol.All(vol.Coerce(int), vol.Range(min=1)),
        vol.Optional("name"): cv.string,
        vol.Optional("include_image", default=True): cv.boolean,
    }
)


def _entry(hass: HomeAssistant, call: ServiceCall) -> TandoorConfigEntry:
    """The Tandoor space the action is for: the one named, or the only one set up."""
    entry_id = call.data.get(ATTR_CONFIG_ENTRY_ID)
    if entry_id:
        entry = hass.config_entries.async_get_entry(entry_id)
        if entry is None or entry.domain != DOMAIN:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="entry_not_found")
    else:
        entries = hass.config_entries.async_loaded_entries(DOMAIN)
        if len(entries) != 1:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="entry_required" if entries else "entry_not_found",
            )
        entry = entries[0]
    if entry.state is not ConfigEntryState.LOADED:
        raise ServiceValidationError(translation_domain=DOMAIN, translation_key="entry_not_loaded")
    return entry


def _raise(err: TandoorError) -> NoReturn:
    raise HomeAssistantError(
        translation_domain=DOMAIN,
        translation_key="request_failed",
        translation_placeholders={"error": str(err)},
    ) from err


def _invalid(key: str) -> NoReturn:
    raise ServiceValidationError(translation_domain=DOMAIN, translation_key=key)


async def _parse_html(client: TandoorClient, data: dict[str, Any]) -> tuple[dict[str, Any], str]:
    """Tandoor's importer on the HTML; when it finds no ingredients, the page read here."""
    html: str = data["html"]
    try:
        parsed = await client.async_parse_source(data=html)
        if ingredient_count(parsed.get("recipe") or {}):
            return parsed, "html"
    except TandoorResponseError as err:
        LOGGER.debug("Tandoor's importer found no recipe in the HTML: %s", err)
    schema = html_to_schema(
        html,
        name=data.get("name"),
        base_url=data.get("source_url"),
        image_url=data.get("image_url"),
    )
    if schema is None:
        _invalid("no_recipe_found")
    if data.get("source_url"):
        schema["url"] = data["source_url"]
    return await client.async_parse_source(data=json.dumps(schema)), "article"


async def import_recipe(client: TandoorClient, data: dict[str, Any]) -> dict[str, Any]:
    """Reads, saves and illustrates a recipe; returns what was done."""
    if data.get("json") is not None:
        raw = data["json"]
        parsed = await client.async_parse_source(data=raw if isinstance(raw, str) else json.dumps(raw))
        method = "json"
    elif data.get("html"):
        parsed, method = await _parse_html(client, data)
    elif data.get("ingredients") or data.get("steps"):
        if not data.get("name"):
            _invalid("name_required")
        schema = build_schema(
            name=data["name"],
            ingredients=data.get("ingredients") or [],
            steps=data.get("steps") or [],
            description=data.get("description"),
            servings=data.get("servings"),
            image_url=data.get("image_url"),
            source_url=data.get("source_url"),
        )
        parsed = await client.async_parse_source(data=json.dumps(schema))
        method = "fields"
    elif data.get("url"):
        parsed = await client.async_parse_source(url=data["url"])
        method = "url"
    else:
        _invalid("nothing_to_import")

    recipe = parsed.get("recipe") or {}
    source_url = data.get("source_url") or data.get("url")
    duplicates = [d for d in parsed.get("duplicates") or [] if isinstance(d, dict) and d.get("id")]
    name = (data.get("name") or str(recipe.get("name") or "")).strip()
    if not duplicates and name:
        # Tandoor's importer finds duplicates by their source only: a recipe of the same name counts too.
        found = await client.async_search_recipes(name, 25)
        duplicates = [
            {"id": r["id"], "name": r.get("name")}
            for r in found
            if r.get("id") is not None and str(r.get("name") or "").strip().casefold() == name.casefold()
        ]
    if duplicates and data.get("skip_duplicates", True):
        first = duplicates[0]
        return {
            "recipe_id": int(first["id"]),
            "name": first.get("name"),
            "url": client.recipe_url(int(first["id"])),
            "created": False,
            "duplicate": True,
            "method": method,
        }

    payload = to_recipe_payload(
        recipe, name=data.get("name"), keywords=data.get("keywords"), source_url=source_url
    )
    if data.get("description") and not payload["description"]:
        payload["description"] = data["description"][:512]
    if data.get("servings"):
        payload["servings"] = data["servings"]
    if not payload["steps"]:
        _invalid("no_recipe_found")
    saved = await client.async_create_recipe(payload)
    recipe_id = int(saved["id"])

    image = data.get("image_url") or recipe.get("image_url") or next(iter(parsed.get("images") or []), None)
    image_set = False
    if image:
        try:
            await client.async_set_recipe_image(recipe_id, image)
            image_set = True
        except TandoorError as err:
            LOGGER.warning("Recipe %s saved, but Tandoor could not set its picture: %s", recipe_id, err)
    return {
        "recipe_id": recipe_id,
        "name": saved.get("name") or payload["name"],
        "url": client.recipe_url(recipe_id),
        "created": True,
        "duplicate": bool(duplicates),
        "method": method,
        "steps": len(payload["steps"]),
        "ingredients": sum(len(step["ingredients"]) for step in payload["steps"]),
        "image": image_set,
    }


async def _meal_type(client: TandoorClient, wanted: str | None) -> dict[str, Any]:
    """The meal type named (by name, case ignored, or by ID), or Tandoor's first one."""
    types = sorted(await client.async_meal_types(), key=lambda t: (t.get("order") or 0, t.get("id") or 0))
    if not types:
        _invalid("no_meal_type")
    if not wanted:
        return types[0]
    for meal_type in types:
        if str(meal_type.get("name", "")).casefold() == wanted.strip().casefold() or str(
            meal_type.get("id")
        ) == wanted.strip():
            return meal_type
    raise ServiceValidationError(
        translation_domain=DOMAIN,
        translation_key="unknown_meal_type",
        translation_placeholders={
            "meal_type": wanted,
            "known": ", ".join(str(t.get("name")) for t in types),
        },
    )


async def add_to_meal_plan(client: TandoorClient, data: dict[str, Any]) -> dict[str, Any]:
    """Plans a meal; returns the new entry."""
    if not data.get("recipe_id") and not data.get("title"):
        _invalid("recipe_or_title")
    meal_type = await _meal_type(client, data.get("meal_type"))
    start: date = data.get("date") or dt_util.now().date()
    end: date = max(data.get("to_date") or start, start)
    payload: dict[str, Any] = {
        "title": data.get("title") or "",
        "from_date": f"{start.isoformat()}T00:00:00",
        "to_date": f"{end.isoformat()}T00:00:00",
        "meal_type": {"id": meal_type["id"], "name": meal_type.get("name")},
        "note": data.get("note") or "",
        "servings": data.get("servings") or 1,
        "addshopping": bool(data.get("add_to_shopping_list")),
    }
    if data.get("recipe_id"):
        recipe = await client.async_get_recipe(data["recipe_id"])
        payload["recipe"] = {"id": recipe["id"], "name": recipe.get("name")}
        if not data.get("servings") and recipe.get("servings"):
            payload["servings"] = recipe["servings"]
    saved = await client.async_create_meal_plan(payload)
    meal = to_meal(saved)
    return meal.as_dict(client) if meal else {"id": saved.get("id")}


async def add_to_shopping_list(client: TandoorClient, data: dict[str, Any]) -> dict[str, Any]:
    """A recipe's ingredients and/or free items onto the shopping list."""
    if not data.get("recipe_id") and not data.get("items"):
        _invalid("recipe_or_items")
    added = 0
    if data.get("recipe_id"):
        await client.async_recipe_to_shopping(data["recipe_id"], data.get("servings"))
    items = [item.strip() for item in data.get("items") or [] if item.strip()]
    if items:
        parsed = []
        try:
            parsed = await client.async_parse_ingredients(items)
        except TandoorError as err:
            LOGGER.debug("Tandoor's ingredient parser failed, adding the items as they are: %s", err)
        for index, text in enumerate(items):
            ing = parsed[index] if index < len(parsed) else {}
            food = (ing.get("food") or {}).get("name") if isinstance(ing.get("food"), dict) else None
            unit = (ing.get("unit") or {}).get("name") if isinstance(ing.get("unit"), dict) else None
            try:
                amount = float(ing.get("amount") or 0) if food else 0.0
            except (TypeError, ValueError):
                amount = 0.0
            await client.async_add_shopping_entry(food or text, amount, unit if food else None)
            added += 1
    return {"items_added": added, "recipe_id": data.get("recipe_id")}


async def get_recipes(client: TandoorClient, data: dict[str, Any]) -> dict[str, Any]:
    """Recipes matching a search."""
    found = await client.async_search_recipes(data.get("query"), data.get("limit", 10))
    return {
        "recipes": [
            {
                "id": recipe.get("id"),
                "name": recipe.get("name"),
                "description": recipe.get("description") or "",
                "url": client.recipe_url(int(recipe["id"])),
                "keywords": [
                    k.get("label") or k.get("name")
                    for k in recipe.get("keywords") or []
                    if isinstance(k, dict)
                ],
                "rating": recipe.get("rating"),
                "last_cooked": recipe.get("last_cooked"),
                "working_time": recipe.get("working_time"),
                "waiting_time": recipe.get("waiting_time"),
            }
            for recipe in found
            if recipe.get("id") is not None
        ]
    }


async def get_recipe(client: TandoorClient, data: dict[str, Any]) -> dict[str, Any]:
    """One recipe, by ID or by name: its fields, and its whole text as an article's HTML (for Joomla, say)."""
    recipe_id = data.get("recipe_id")
    if not recipe_id:
        name = (data.get("name") or "").strip()
        if not name:
            _invalid("recipe_or_name")
        found = await client.async_search_recipes(name, 25)
        exact = [r for r in found if str(r.get("name") or "").strip().casefold() == name.casefold()]
        match = (exact or found or [None])[0]
        if match is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="recipe_not_found",
                translation_placeholders={"name": name},
            )
        recipe_id = int(match["id"])
    try:
        recipe = await client.async_get_recipe(recipe_id)
    except TandoorResponseError as err:
        if err.status == 404:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="recipe_not_found",
                translation_placeholders={"name": str(recipe_id)},
            ) from err
        raise
    url = client.recipe_url(int(recipe["id"]))
    out = recipe_summary(recipe, url=url)
    out["html"] = recipe_to_html(recipe, url=url, image=data.get("include_image", True))
    return out


def shopping_message(items: list[Any], title: str, link: str | None, bold: str = "", tail: str = "") -> tuple[str, str]:
    """The shopping list as a message: its title, and a line per item to buy ("• 2 kg potatoes"), then a closing
    line and the link."""
    lines = sorted({item.summary.strip() for item in items if item.summary.strip()}, key=str.lower)
    head = f"{title} ({len(lines)} {'item' if len(lines) == 1 else 'items'})"
    body = "\n".join(f"• {line}" for line in lines) if lines else "Nothing to buy."
    end = "\n".join(part for part in (tail, link) if part)
    if end:
        body += f"\n\n{end}"
    return head, f"{bold}{head}{bold}\n{body}" if bold else body


def _shopping_path(hass: HomeAssistant, entry: TandoorConfigEntry) -> str:
    """The shopping list's page in Home Assistant: its To-do list."""
    todo = next(
        (e.entity_id for e in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id) if e.domain == "todo"),
        None,
    )
    return f"/todo?entity_id={todo}" if todo else "/todo"


def _outside(hass: HomeAssistant, path: str, fallback: str) -> str:
    """A page of Home Assistant at its outside address (external URL, else Home Assistant Cloud), so that a link sent
    to a phone opens away from home too; its home address, else Tandoor's page, when there is none."""
    for kwargs in ({"allow_internal": False, "prefer_external": True}, {}):
        try:
            return get_url(hass, **kwargs) + path
        except NoURLAvailableError:
            continue
    return fallback


async def send_shopping_list(hass: HomeAssistant, entry: TandoorConfigEntry, data: dict[str, Any]) -> dict[str, Any]:
    """The items still to buy, sent to a phone: a notify entity (notify.iphone), a notify action
    (notify.mobile_app_iphone: a tap opens the list in the Home Assistant app), or WhatsApp (whatsapp.send_message,
    to the number or group in target). The list is also put in Home Assistant's notifications (notification: true)."""
    runtime = entry.runtime_data
    await runtime.coordinator.async_refresh()
    items = runtime.coordinator.data.to_buy if runtime.coordinator.data else []
    path = _shopping_path(hass, entry)
    link = _outside(hass, path, f"{runtime.client.url}/shopping")
    title = data.get("title") or "Shopping list"
    to = data["to"].strip()
    target = data.get("target")
    domain, _, service = to.partition(".")
    if domain == "whatsapp":
        if not target:
            _invalid("whatsapp_target")
        _, message = shopping_message(items, title, link, bold="*")
        await hass.services.async_call(
            "whatsapp", service or "send_message", {"target": target, "message": message}, blocking=True
        )
    elif domain == "notify" and hass.states.get(to) is not None:
        head, message = shopping_message(items, title, link)
        await hass.services.async_call(
            "notify", "send_message", {"entity_id": to, "title": head, "message": message}, blocking=True
        )
    elif hass.services.has_service(domain, service):
        app = service.startswith("mobile_app_")
        head, message = shopping_message(
            items, title, None if app else link, tail="Tap to open it in Home Assistant." if app else ""
        )
        call: dict[str, Any] = {"title": head, "message": message}
        if target:
            call["target"] = target
        if app:
            # A tap opens the list in the Home Assistant app, wherever the phone is (iOS: url, Android: clickAction).
            call["data"] = {"url": path, "clickAction": path, "group": "tandoor-shopping"}
        await hass.services.async_call(domain, service, call, blocking=True)
    else:
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="unknown_destination", translation_placeholders={"to": to}
        )
    if data.get("notification", True):
        head, message = shopping_message(items, title, None)
        persistent_notification.async_create(
            hass,
            f"{message}\n\n[Open the shopping list]({path})",
            title=head,
            notification_id=f"{DOMAIN}_shopping_{entry.entry_id}",
        )
    return {"items": len(items), "sent_to": to}


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Registers the actions."""

    def handler(func: Any, refresh: bool):
        async def handle(call: ServiceCall) -> ServiceResponse:
            entry = _entry(hass, call)
            runtime = entry.runtime_data
            data = {k: v for k, v in call.data.items() if k != ATTR_CONFIG_ENTRY_ID}
            try:
                result = await func(runtime.client, data)
            except TandoorError as err:
                _raise(err)
            if refresh:
                await runtime.coordinator.async_request_refresh()
            return result if call.return_response else None

        return handle

    hass.services.async_register(
        DOMAIN,
        SERVICE_IMPORT_RECIPE,
        handler(import_recipe, True),
        schema=IMPORT_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_ADD_TO_MEAL_PLAN,
        handler(add_to_meal_plan, True),
        schema=MEAL_PLAN_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_ADD_TO_SHOPPING_LIST,
        handler(add_to_shopping_list, True),
        schema=SHOPPING_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_GET_RECIPE,
        handler(get_recipe, False),
        schema=GET_RECIPE_SCHEMA,
        supports_response=SupportsResponse.ONLY,
    )
    async def whats_for(call: ServiceCall) -> ServiceResponse:
        entry = _entry(hass, call)
        try:
            return await answer(entry, call.data.get("question"))
        except TandoorError as err:
            _raise(err)

    async def send(call: ServiceCall) -> ServiceResponse:
        entry = _entry(hass, call)
        try:
            result = await send_shopping_list(hass, entry, dict(call.data))
        except TandoorError as err:
            _raise(err)
        return result if call.return_response else None

    hass.services.async_register(
        DOMAIN,
        SERVICE_SEND_SHOPPING_LIST,
        send,
        schema=SEND_SHOPPING_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_WHATS_FOR,
        whats_for,
        schema=WHATS_FOR_SCHEMA,
        supports_response=SupportsResponse.ONLY,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_GET_RECIPES,
        handler(get_recipes, False),
        schema=GET_RECIPES_SCHEMA,
        supports_response=SupportsResponse.ONLY,
    )
