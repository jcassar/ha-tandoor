"""A recipe in another language, through Home Assistant's AI Task (ai_task.generate_data).

The recipe view (frontend/tandoor-card.js) guesses a recipe's language from its text; when it is not the user's,
it asks tandoor/translate for the recipe in the user's language. Every text of the recipe (name, description,
keywords, steps, ingredients' units, foods and notes) goes to the AI task as one JSON object, numbered, and comes
back translated; amounts, times and the rest stay as they are. A translation is kept for the recipe as it was
(its last change) and the language, so a recipe is translated once, and saved in Home Assistant's storage
(.storage/tandoor.translations.<entry>), so it is still there after a restart.

The AI task is the one given, else Home Assistant's own choice for AI tasks, else the first AI task entity that
generates data (Home Assistant's choice may name one that is gone).

Copyright (c) 2026 Cassar & Son Industries L.L.C.
SPDX-License-Identifier: GPL-3.0-or-later
"""

from __future__ import annotations

import copy
import json
import re
from collections import OrderedDict
from typing import Any

from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.storage import Store

AI_TASK = "ai_task"
GENERATE_DATA = 1  # AITaskEntityFeature.GENERATE_DATA
CACHE_MOST = 50
STORAGE_VERSION = 1
SAVE_DELAY = 10  # seconds: a few translations in a row are written once

# The texts of an ingredient that are words, not amounts.
INGREDIENT_TEXTS = ("header", "unit", "unit_plural", "food", "food_plural", "note", "text")

PROMPT = (
    "Translate the values of this JSON object, the texts of a cooking recipe, from {source} to {target} "
    "(ISO 639-1 language codes). Keep every key. Keep Markdown, numbers, quantities, temperatures and times as "
    "they are written. Write units and ingredients the way a cookbook in that language names them. Leave a "
    "value that is already in {target}, or a name, as it is. Answer with the JSON object only.\n\n{texts}"
)


class TranslationError(HomeAssistantError):
    """The recipe could not be translated."""


def _texts(recipe: dict[str, Any]) -> list[tuple[tuple[Any, ...], str]]:
    """Where each text of the recipe is, and the text."""
    out: list[tuple[tuple[Any, ...], str]] = []

    def add(path: tuple[Any, ...], value: Any) -> None:
        if isinstance(value, str) and value.strip() and not value.strip().replace(".", "").isdigit():
            out.append((path, value))

    add(("name",), recipe.get("name"))
    add(("description",), recipe.get("description"))
    if not str(recipe.get("servings_text") or "").strip().isdigit():
        add(("servings_text",), recipe.get("servings_text"))
    for k, keyword in enumerate(recipe.get("keywords") or []):
        add(("keywords", k), keyword)
    for s, step in enumerate(recipe.get("steps") or []):
        add(("steps", s, "name"), step.get("name"))
        add(("steps", s, "instruction"), step.get("instruction"))
        for i, ing in enumerate(step.get("ingredients") or []):
            for key in INGREDIENT_TEXTS:
                add(("steps", s, "ingredients", i, key), ing.get(key))
    return out


def _parse(answer: Any) -> dict[str, Any]:
    """The AI task's answer as a JSON object: a dict already, or text with the object in it."""
    if isinstance(answer, dict):
        return answer
    text = str(answer or "")
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        raise TranslationError("The AI task did not answer with the translation")
    try:
        return json.loads(text[start : end + 1])  # from { to }: an object, if anything
    except ValueError as err:
        raise TranslationError("The AI task's translation could not be read") from err


def ai_task_entities(hass: HomeAssistant) -> list[str]:
    """The AI task entities that generate data and are there."""
    return [
        state.entity_id
        for state in hass.states.async_all(AI_TASK)
        if state.state != STATE_UNAVAILABLE and int(state.attributes.get("supported_features") or 0) & GENERATE_DATA
    ]


async def _generate(hass: HomeAssistant, instructions: str, entity_id: str | None) -> Any:
    """ai_task.generate_data: with the entity given, else Home Assistant's choice, else the first that can."""
    if not hass.services.has_service(AI_TASK, "generate_data"):
        raise TranslationError("Home Assistant has no AI task to translate with (Settings → AI tasks)")

    async def call(entity: str | None) -> Any:
        data: dict[str, Any] = {"task_name": "Tandoor recipe translation", "instructions": instructions}
        if entity:
            data["entity_id"] = entity
        response = await hass.services.async_call(
            AI_TASK, "generate_data", data, blocking=True, return_response=True
        )
        return (response or {}).get("data")

    if entity_id:
        return await call(entity_id)
    try:
        return await call(None)
    except HomeAssistantError as first:
        entities = ai_task_entities(hass)
        if not entities:
            raise TranslationError(f"No AI task can translate: {first}") from first
        return await call(entities[0])


async def translate_recipe(
    hass: HomeAssistant,
    recipe: dict[str, Any],
    source: str,
    target: str,
    entity_id: str | None = None,
) -> dict[str, Any]:
    """The recipe (as tandoor/recipe gives it) with its texts in the target language."""
    texts = _texts(recipe)
    unique: dict[str, str] = {}
    for _, text in texts:
        unique.setdefault(text, str(len(unique) + 1))
    numbered = {number: text for text, number in unique.items()}
    answer = _parse(
        await _generate(
            hass,
            PROMPT.format(source=source, target=target, texts=json.dumps(numbered, ensure_ascii=False)),
            entity_id,
        )
    )
    out = copy.deepcopy(recipe)
    for path, text in texts:
        new = answer.get(unique[text])
        if not isinstance(new, str) or not new.strip():
            continue
        node: Any = out
        for key in path[:-1]:
            node = node[key]
        node[path[-1]] = new
    out["keywords"] = _unique(out.get("keywords"))
    out["translated"] = {"from": source, "to": target}
    return out


def _unique(keywords: Any) -> Any:
    """The keywords once each: two keywords may translate to one ("Poulet" and "poulet" to "Chicken")."""
    if not isinstance(keywords, list):
        return keywords
    seen: set[str] = set()
    out = []
    for keyword in keywords:
        folded = keyword.strip().casefold() if isinstance(keyword, str) else None
        if folded is not None and folded in seen:
            continue
        if folded is not None:
            seen.add(folded)
        out.append(keyword)
    return out


def cache_key(recipe: dict[str, Any], target: str) -> tuple[Any, ...]:
    """A translation is for the recipe as it was last changed, and for one language."""
    return (recipe.get("id"), recipe.get("updated_at"), target.lower())


def clean_code(code: str) -> str:
    """"en-US" -> "en"."""
    return re.split(r"[-_]", code.strip().lower(), maxsplit=1)[0]


def translation_store(hass: HomeAssistant, entry_id: str) -> Store[dict[str, Any]]:
    """Where one Tandoor space's translations are saved."""
    return Store(hass, STORAGE_VERSION, f"tandoor.translations.{entry_id}")


async def load_translations(store: Store[dict[str, Any]]) -> OrderedDict[tuple[Any, ...], dict[str, Any]]:
    """The translations saved, the most recent last; one that cannot be read is left out."""
    kept: OrderedDict[tuple[Any, ...], dict[str, Any]] = OrderedDict()
    data = await store.async_load()
    for item in (data or {}).get("translations") or []:
        try:
            key = (item["id"], item["updated_at"], str(item["language"]).lower())
            recipe = item["recipe"]
        except (KeyError, TypeError):
            continue
        if isinstance(recipe, dict):
            kept[key] = recipe
    while len(kept) > CACHE_MOST:
        kept.popitem(last=False)
    return kept


def save_translations(
    store: Store[dict[str, Any]], kept: OrderedDict[tuple[Any, ...], dict[str, Any]]
) -> None:
    """Saves the translations a little later (and at the latest when Home Assistant stops)."""
    store.async_delay_save(
        lambda: {
            "translations": [
                {"id": key[0], "updated_at": key[1], "language": key[2], "recipe": recipe}
                for key, recipe in kept.items()
            ]
        },
        SAVE_DELAY,
    )
