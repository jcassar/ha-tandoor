"""A recipe translated by an AI task (tandoor/translate, translate.py).

Copyright (c) 2026 Cassar & Son Industries L.L.C.
SPDX-License-Identifier: GPL-3.0-or-later
"""

from __future__ import annotations

import json
from datetime import timedelta
from typing import Any
from unittest.mock import patch

import pytest

from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

from custom_components.tandoor import translate

from .conftest import API
from .test_tandoor_card import RECIPE


def ai_task(hass: HomeAssistant, answer: Any = None, fail_default: bool = False) -> list[dict[str, Any]]:
    """An AI task that puts "EN:" before every text (or answers with answer); the calls it got."""
    calls: list[dict[str, Any]] = []

    async def generate(call: ServiceCall) -> dict[str, Any]:
        calls.append(dict(call.data))
        if fail_default and "entity_id" not in call.data:
            raise HomeAssistantError("ai_task.ollama_ai_task is gone")
        if answer is not None:
            return {"conversation_id": "x", "data": answer}
        texts = json.loads(call.data["instructions"].split("\n\n", 1)[1])
        out = {key: f"EN:{value}" for key, value in texts.items()}
        return {"conversation_id": "x", "data": f"```json\n{json.dumps(out)}\n```"}

    hass.services.async_register("ai_task", "generate_data", generate, supports_response=SupportsResponse.ONLY)
    return calls


async def ask(hass_ws_client, hass: HomeAssistant, **extra: Any) -> dict[str, Any]:
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": "tandoor/translate", "recipe_id": 17, "language": "en-US", **extra})
    return await ws.receive_json()


async def test_translate(hass: HomeAssistant, setup_integration: MockConfigEntry, mock_api, hass_ws_client) -> None:
    """Every text translated, amounts and times left; asked once, then kept."""
    mock_api.get(f"{API}/recipe/17/", json={**RECIPE, "servings_text": "people", "updated_at": "2026-12-01"})
    calls = ai_task(hass)
    msg = await ask(hass_ws_client, hass, **{"from": "fr"})
    assert msg["success"], msg
    r = msg["result"]
    assert r["translated"] == {"from": "fr", "to": "en"}
    assert r["name"] == "EN:Lasagna" and r["description"] == "EN:Layers of pasta."
    assert r["keywords"] == ["EN:Italian"] and r["servings_text"] == "EN:people" and r["servings"] == 6
    first, second = r["steps"]
    assert first["instruction"].startswith("EN:1. Brown") and second["name"] == "EN:Bake" and second["time"] == 40
    header, beef, salt, love = first["ingredients"]
    assert header["text"] == "EN:The ragù" and beef["amount"] == 500.0
    assert beef["unit"] == "EN:gram" and beef["food"] == "EN:beef" and beef["food_plural"] == "EN:beef"
    assert salt["note"] == "EN:to taste" and love["text"] == "EN:a pinch of love"
    assert len(calls) == 1 and "entity_id" not in calls[0]
    assert "from fr to en" in calls[0]["instructions"]
    # "beef" is in the recipe twice (food and plural): sent once.
    texts = list(json.loads(calls[0]["instructions"].split("\n\n", 1)[1]).values())
    assert texts.count("beef") == 1
    # Asked again: kept.
    again = await ask(hass_ws_client, hass, **{"from": "fr"})
    assert again["result"]["name"] == "EN:Lasagna" and len(calls) == 1


async def test_translate_entity_and_fallback(
    hass: HomeAssistant, setup_integration: MockConfigEntry, mock_api, hass_ws_client
) -> None:
    """The AI task given is used; when Home Assistant's own choice fails, the first one that generates data."""
    mock_api.get(f"{API}/recipe/17/", json=RECIPE)
    calls = ai_task(hass, fail_default=True)
    hass.states.async_set("ai_task.gone", "unavailable", {"supported_features": 1})
    hass.states.async_set("ai_task.images", "unknown", {"supported_features": 2})
    hass.states.async_set("ai_task.google_ai_task", "unknown", {"supported_features": 7})
    msg = await ask(hass_ws_client, hass)
    assert msg["success"], msg
    assert [c.get("entity_id") for c in calls] == [None, "ai_task.google_ai_task"]
    assert "from the language it is written in to en" in calls[0]["instructions"]
    calls.clear()
    msg = await ask(hass_ws_client, hass, language="de", entity_id="ai_task.mine")
    assert msg["success"] and [c.get("entity_id") for c in calls] == ["ai_task.mine"]


async def test_translate_fails(hass: HomeAssistant, setup_integration: MockConfigEntry, mock_api, hass_ws_client) -> None:
    mock_api.get(f"{API}/recipe/17/", json=RECIPE)
    msg = await ask(hass_ws_client, hass)
    assert msg["error"]["code"] == "translation_failed" and "no AI task" in msg["error"]["message"]
    ai_task(hass, fail_default=True)
    msg = await ask(hass_ws_client, hass)
    assert msg["error"]["code"] == "translation_failed" and "No AI task can translate" in msg["error"]["message"]


@pytest.mark.parametrize(
    ("answer", "error"),
    [
        ("Sorry, I cannot.", "did not answer"),
        ('{"1": "x"', "did not answer"),
        ("{not json}", "could not be read"),
        ('["a"] {"1"}', "could not be read"),
    ],
)
async def test_translate_bad_answers(
    hass: HomeAssistant, setup_integration: MockConfigEntry, mock_api, hass_ws_client, answer: str, error: str
) -> None:
    mock_api.get(f"{API}/recipe/17/", json=RECIPE)
    ai_task(hass, answer=answer)
    msg = await ask(hass_ws_client, hass)
    assert msg["error"]["code"] == "translation_failed" and error in msg["error"]["message"]


async def test_translate_dict_answer_and_gaps(
    hass: HomeAssistant, setup_integration: MockConfigEntry, mock_api, hass_ws_client
) -> None:
    """An answer already a dict; a text left out or empty keeps its own."""
    mock_api.get(f"{API}/recipe/17/", json=RECIPE)
    ai_task(hass, answer={"1": "Lasagne", "2": "  "})
    msg = await ask(hass_ws_client, hass)
    assert msg["result"]["name"] == "Lasagne" and msg["result"]["description"] == "Layers of pasta."


async def test_translate_recipe_error_and_cache_size(
    hass: HomeAssistant, setup_integration: MockConfigEntry, mock_api, hass_ws_client
) -> None:
    mock_api.get(f"{API}/recipe/8/", status=404, json={"detail": "Not found."})
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": "tandoor/translate", "recipe_id": 8, "language": "en"})
    assert (await ws.receive_json())["error"]["code"] == "not_found"
    mock_api.get(f"{API}/recipe/17/", json=RECIPE)
    ai_task(hass)
    with patch("custom_components.tandoor.websocket.CACHE_MOST", 1):
        await ws.send_json({"id": 2, "type": "tandoor/translate", "recipe_id": 17, "language": "en"})
        assert (await ws.receive_json())["success"]
        await ws.send_json({"id": 3, "type": "tandoor/translate", "recipe_id": 17, "language": "de"})
        assert (await ws.receive_json())["success"]
    kept = setup_integration.runtime_data.translations
    assert list(kept) == [(17, None, "de")]


def test_clean_code() -> None:
    assert translate.clean_code(" en-US ") == "en" and translate.clean_code("pt_BR") == "pt"


async def test_translate_unknown_space(hass: HomeAssistant, setup_integration: MockConfigEntry, hass_ws_client) -> None:
    msg = await ask(hass_ws_client, hass, space="elsewhere")
    assert msg["error"]["code"] == "not_found"


async def test_translate_keywords_once(
    hass: HomeAssistant, setup_integration: MockConfigEntry, mock_api, hass_ws_client
) -> None:
    """Two keywords that translate to one are shown once."""
    keywords = [{"label": "Poulet"}, {"label": "Dîner"}, {"label": "poulet "}]
    mock_api.get(f"{API}/recipe/17/", json={**RECIPE, "keywords": keywords})
    ai_task(hass)
    msg = await ask(hass_ws_client, hass)
    assert msg["result"]["keywords"] == ["EN:Poulet", "EN:Dîner"]


def test_unique_keeps_what_is_not_a_list() -> None:
    assert translate._unique(None) is None and translate._unique(["A", 3, 3, "a"]) == ["A", 3, 3]


async def test_translations_saved_and_back_after_restart(
    hass: HomeAssistant, setup_integration: MockConfigEntry, mock_api, hass_ws_client, hass_storage
) -> None:
    """A translation is saved, there again once the integration is set up again, and deleted with it."""
    mock_api.get(f"{API}/recipe/17/", json=RECIPE)
    calls = ai_task(hass)
    assert (await ask(hass_ws_client, hass))["success"]
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=translate.SAVE_DELAY + 1))
    await hass.async_block_till_done()
    key = f"tandoor.translations.{setup_integration.entry_id}"
    saved = hass_storage[key]["data"]["translations"]
    assert [(t["id"], t["updated_at"], t["language"]) for t in saved] == [(17, None, "en")]
    assert saved[0]["recipe"]["name"] == "EN:Lasagna"

    assert await hass.config_entries.async_reload(setup_integration.entry_id)
    await hass.async_block_till_done()
    assert list(setup_integration.runtime_data.translations) == [(17, None, "en")]
    again = await ask(hass_ws_client, hass)
    assert again["result"]["name"] == "EN:Lasagna" and len(calls) == 1

    assert await hass.config_entries.async_remove(setup_integration.entry_id)
    await hass.async_block_till_done()
    assert key not in hass_storage


async def test_translations_loaded_leave_out_bad_ones(
    hass: HomeAssistant, mock_api, config_entry: MockConfigEntry, hass_storage
) -> None:
    """What cannot be read is left out, and no more than CACHE_MOST are kept."""
    good = {"id": 5, "updated_at": "2026-12-01", "language": "EN", "recipe": {"name": "Soup"}}
    hass_storage[f"tandoor.translations.{config_entry.entry_id}"] = {
        "version": translate.STORAGE_VERSION,
        "key": f"tandoor.translations.{config_entry.entry_id}",
        "data": {
            "translations": [
                {"id": 4, "updated_at": None, "language": "en", "recipe": {"name": "Old"}},
                "not a translation",
                {"id": 6},
                {"id": 7, "updated_at": None, "language": "en", "recipe": "not a recipe"},
                good,
            ]
        },
    }
    config_entry.add_to_hass(hass)
    with patch("custom_components.tandoor.translate.CACHE_MOST", 1):
        assert await hass.config_entries.async_setup(config_entry.entry_id)
        await hass.async_block_till_done()
    assert dict(config_entry.runtime_data.translations) == {(5, "2026-12-01", "en"): {"name": "Soup"}}
