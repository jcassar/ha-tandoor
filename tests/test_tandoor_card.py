"""The Tandoor card: one recipe in full (tandoor/recipe), Tandoor's pages (tandoor/links), and its file.

Copyright (c) 2026 Cassar & Son Industries L.L.C.
SPDX-License-Identifier: GPL-3.0-or-later
"""

from __future__ import annotations

from unittest.mock import patch

from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.tandoor.api import TandoorConnectionError
from custom_components.tandoor.frontend import TANDOOR_CARD_FILE

from .conftest import API, URL

RECIPE = {
    "id": 7,
    "name": "Lasagna",
    "description": "Layers of pasta.",
    "image": f"{URL}/media/recipes/l.jpg",
    "keywords": [{"label": "Italian"}],
    "servings": 6,
    "servings_text": "",
    "working_time": 45,
    "waiting_time": 60,
    "rating": 4.5,
    "last_cooked": None,
    "source_url": "https://example.com/lasagna",
    "steps": [
        "junk",
        {
            "name": "Bake",
            "instruction": "Bake for **40** minutes.",
            "time": 40,
            "order": 1,
            "ingredients": [],
        },
        {
            "name": "",
            "instruction": "1. Brown the meat.\n2. Add the sauce.",
            "time": 0,
            "order": 0,
            "ingredients": [
                {"order": 2, "amount": 0, "no_amount": True, "unit": None, "food": {"name": "salt"}, "note": "to taste"},
                {"order": 0, "is_header": True, "food": None, "note": "The ragù", "original_text": "The ragù"},
                {
                    "order": 1,
                    "amount": 500,
                    "unit": {"name": "gram", "plural_name": "grams"},
                    "food": {"name": "beef", "plural_name": None},
                    "note": "",
                },
                {"order": 3, "amount": 1, "unit": None, "food": None, "original_text": "a pinch of love"},
                "junk",
            ],
        },
    ],
}


async def test_recipe(hass: HomeAssistant, setup_integration: MockConfigEntry, mock_api, hass_ws_client) -> None:
    """A recipe with its steps in order, each with its ingredients in order: amounts, units, foods and notes."""
    mock_api.clear_requests()
    mock_api.get(f"{API}/recipe/7/", json=RECIPE)
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": "tandoor/recipe", "recipe_id": 7})
    msg = await ws.receive_json()
    assert msg["success"], msg
    r = msg["result"]
    assert r["name"] == "Lasagna" and r["servings"] == 6 and r["rating"] == 4.5 and r["keywords"] == ["Italian"]
    assert r["url"] == f"{URL}/recipe/7" and r["source_url"] == "https://example.com/lasagna"
    assert r["image"] == f"/api/tandoor/image/{setup_integration.entry_id}/7"
    assert r["links"]["shopping"] == f"{URL}/shopping" and r["links"]["import"] == f"{URL}/recipe/import"
    first, second = r["steps"]
    assert first["instruction"].startswith("1. Brown") and second["name"] == "Bake" and second["time"] == 40
    header, beef, salt, love = first["ingredients"]
    assert header["header"] and header["text"] == "The ragù"
    assert beef == {
        "header": False, "amount": 500.0, "unit": "gram", "unit_plural": "grams", "food": "beef",
        "food_plural": "beef", "note": "", "text": "",
    }
    assert salt["amount"] is None and salt["note"] == "to taste"
    assert love["food"] == "" and love["text"] == "a pinch of love"


async def test_recipe_errors(hass: HomeAssistant, setup_integration: MockConfigEntry, mock_api, hass_ws_client) -> None:
    ws = await hass_ws_client(hass)
    mock_api.clear_requests()
    mock_api.get(f"{API}/recipe/8/", status=404, json={"detail": "Not found."})
    await ws.send_json({"id": 1, "type": "tandoor/recipe", "recipe_id": 8})
    assert (await ws.receive_json())["error"]["code"] == "not_found"
    mock_api.clear_requests()
    mock_api.get(f"{API}/recipe/8/", status=500, text="boom")
    await ws.send_json({"id": 2, "type": "tandoor/recipe", "recipe_id": 8})
    assert (await ws.receive_json())["error"]["code"] == "tandoor_error"
    with patch(
        "custom_components.tandoor.api.TandoorClient.async_get_recipe", side_effect=TandoorConnectionError("down")
    ):
        await ws.send_json({"id": 3, "type": "tandoor/recipe", "recipe_id": 8})
        assert (await ws.receive_json())["error"]["code"] == "tandoor_error"
    await ws.send_json({"id": 4, "type": "tandoor/recipe", "recipe_id": 8, "space": "elsewhere"})
    assert (await ws.receive_json())["error"]["code"] == "not_found"


async def test_links(hass: HomeAssistant, setup_integration: MockConfigEntry, hass_ws_client) -> None:
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": "tandoor/links"})
    msg = await ws.receive_json()
    assert msg["success"], msg
    assert msg["result"]["meal_plan"] == f"{URL}/mealplan" and msg["result"]["search"] == f"{URL}/advanced-search"
    await ws.send_json({"id": 2, "type": "tandoor/links", "space": "elsewhere"})
    assert (await ws.receive_json())["error"]["code"] == "not_found"


def test_tandoor_card_file() -> None:
    text = TANDOOR_CARD_FILE.read_text(encoding="utf-8")
    assert 'customElements.define("tandoor-card"' in text and '"tandoor/recipe"' in text and '"tandoor/links"' in text
    assert 'customElements.define("tandoor-cook-view"' in text and 'wakeLock.request("screen")' in text
    # The recipe view is shared: the meals card opens it over the page.
    assert 'customElements.define("tandoor-recipe"' in text
    assert 'customElements.define("tandoor-recipe-dialog"' in text and "window.tandoorOpenRecipe" in text
    # Cook mode: timer dials, the recipe's thumbnail, the other system's amounts and temperatures.
    assert 'class="dial"' in text and 'class="thumb"' in text
    assert "function tcconvert(" in text and "function tctemperatures(" in text
    # A recipe in another language: guessed, then translated by tandoor/translate.
    assert "function tclang(" in text and '"tandoor/translate"' in text
    meals = (TANDOOR_CARD_FILE.parent / "tandoor-meals-card.js").read_text(encoding="utf-8")
    assert "window.tandoorOpenRecipe" in meals and "data-recipe=" in meals
    assert "send_shopping_list" in meals and "services.whatsapp" in meals
    # A meal of a recipe in another language, in the user's (tandoor-card.js asks tandoor/translate).
    assert "tandoorRecipeInLanguage" in meals and "window.tandoorRecipeInLanguage =" in text
    # A recipe added or deleted (the Recipes sensor's count changes): every card reads its list again.
    recipes = (TANDOOR_CARD_FILE.parent / "tandoor-recipes-card.js").read_text(encoding="utf-8")
    for js in (text, meals, recipes):
        assert 'e.translation_key === "recipes"' in js and "RecipeStamp(hass)" in js
    # Every card has a visual editor (tandoor-card-editor, on ha-form) and shows in the card picker with a preview.
    assert 'customElements.define("tandoor-card-editor"' in text and 'createElement("ha-form")' in text
    for js in (text, meals, recipes):
        assert "static getConfigElement()" in js and "window.tandoorCardEditor(" in js
        assert "static getStubConfig()" in js and "preview: true" in js and "preview: false" not in js
