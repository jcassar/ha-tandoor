"""Tests of the actions: import a recipe, plan a meal, add to the shopping list, find recipes.

Copyright (c) 2026 Cassar & Son Industries L.L.C.
SPDX-License-Identifier: GPL-3.0-or-later
"""

from __future__ import annotations

import json
from typing import Any

from unittest.mock import patch

import pytest

from homeassistant.components import persistent_notification
from homeassistant.core_config import async_process_ha_core_config

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.tandoor.const import DOMAIN

from .conftest import API, TOKEN, URL, calls, load, mock_tandoor

ARTICLE = (
    "<p>Sunday pancakes.</p><h3>Ingredients</h3><ul><li>2 cups flour</li><li>salt</li></ul>"
    "<h3>Directions</h3><ol><li>Mix.</li><li>Fry.</li></ol>"
)


async def act(hass: HomeAssistant, service: str, data: dict[str, Any], response: bool = True) -> Any:
    return await hass.services.async_call(DOMAIN, service, data, blocking=True, return_response=response)


def importer(aioclient_mock: AiohttpClientMocker, *answers: dict[str, Any]) -> None:
    """The importer's answers, in order, then the recipe's save and its picture."""
    for answer in answers:
        aioclient_mock.post(f"{API}/recipe-from-source/", **answer)
    aioclient_mock.post(f"{API}/recipe/", json={"id": 55, "name": "Pancakes"})
    aioclient_mock.put(f"{API}/recipe/55/image/", json={"image": "x"})


async def test_import_from_url(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, setup_integration: MockConfigEntry
) -> None:
    """A web page: Tandoor reads it; the recipe is saved with its keywords and picture."""
    importer(aioclient_mock, {"json": load("from_source.json")})
    result = await act(
        hass, "import_recipe", {"url": "https://recipes.example/pancakes", "keywords": ["Joomla"]}
    )
    assert result == {
        "recipe_id": 55,
        "name": "Pancakes",
        "url": f"{URL}/recipe/55",
        "created": True,
        "duplicate": False,
        "method": "url",
        "steps": 2,
        "ingredients": 3,
        "image": True,
    }
    assert calls(aioclient_mock, "post", "recipe-from-source")[0][2] == {"url": "https://recipes.example/pancakes"}
    saved = calls(aioclient_mock, "post", r"/api/recipe/$")[0][2]
    assert saved["keywords"] == [{"name": "Breakfast"}, {"name": "Joomla"}]
    assert saved["source_url"] == "https://recipes.example/pancakes"
    assert calls(aioclient_mock, "put", "image")


async def test_import_article_html(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, setup_integration: MockConfigEntry
) -> None:
    """A Joomla article: Tandoor finds no recipe in it, so it is read here and given back as schema.org JSON."""
    parsed = load("from_source.json")
    parsed["recipe"]["image_url"] = ""
    parsed["images"] = []
    importer(
        aioclient_mock,
        {"json": {"recipe": {"name": "x", "steps": [{"instruction": "", "ingredients": []}]}, "error": False}},
        {"json": parsed},
    )
    # The mocker answers with the first match: the second answer is given once the first is gone.
    first, second = [m for m in aioclient_mock._mocks if "recipe-from-source" in str(m._url)]  # noqa: SLF001
    answers = iter([first, second])

    async def side_effect(method, url, data):
        return next(answers)

    first.side_effect = side_effect
    aioclient_mock._mocks.remove(second)  # noqa: SLF001

    result = await act(
        hass,
        "import_recipe",
        {
            "html": ARTICLE,
            "name": "Sunday pancakes",
            "source_url": "http://intranet.test/index.php/recipes/12",
            "image_url": "",
        },
    )
    assert result["method"] == "article"
    assert result["name"] == "Pancakes"
    assert result["image"] is False
    sent = calls(aioclient_mock, "post", "recipe-from-source")
    assert sent[0][2] == {"data": ARTICLE}
    schema = json.loads(sent[1][2]["data"])
    assert schema["name"] == "Sunday pancakes"
    assert schema["recipeIngredient"] == ["2 cups flour", "salt"]
    assert schema["url"] == "http://intranet.test/index.php/recipes/12"
    saved = calls(aioclient_mock, "post", r"/api/recipe/$")[0][2]
    assert saved["name"] == "Sunday pancakes"
    assert saved["source_url"] == "http://intranet.test/index.php/recipes/12"


async def test_import_html_with_markup(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, setup_integration: MockConfigEntry
) -> None:
    """HTML with schema.org markup: Tandoor's reading is used as it is."""
    importer(aioclient_mock, {"json": load("from_source.json")})
    result = await act(hass, "import_recipe", {"html": "<script type='application/ld+json'>{}</script>"})
    assert result["method"] == "html"
    assert len(calls(aioclient_mock, "post", "recipe-from-source")) == 1


async def test_import_html_without_recipe(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, setup_integration: MockConfigEntry
) -> None:
    """HTML that neither Tandoor nor the article reader finds a recipe in."""
    importer(aioclient_mock, {"json": {"error": True, "msg": "No recipe found"}})
    with pytest.raises(ServiceValidationError) as err:
        await act(hass, "import_recipe", {"html": "<h1>News</h1><p>Power is back.</p>"})
    assert err.value.translation_key == "no_recipe_found"


async def test_import_json_and_fields(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, setup_integration: MockConfigEntry
) -> None:
    """schema.org JSON as an object, and a recipe as plain fields."""
    importer(aioclient_mock, {"json": load("from_source.json")})
    result = await act(hass, "import_recipe", {"json": {"@type": "Recipe", "name": "Pancakes"}, "servings": 2})
    assert result["method"] == "json"
    assert json.loads(calls(aioclient_mock, "post", "recipe-from-source")[0][2]["data"])["name"] == "Pancakes"
    assert calls(aioclient_mock, "post", r"/api/recipe/$")[0][2]["servings"] == 2

    result = await act(
        hass,
        "import_recipe",
        {
            "name": "Tea",
            "ingredients": ["1 tea bag"],
            "steps": ["Boil water."],
            "description": "Hot",
            "image_url": "https://img.test/tea.jpg",
        },
    )
    assert result["method"] == "fields"
    sent = json.loads(calls(aioclient_mock, "post", "recipe-from-source")[-1][2]["data"])
    assert sent["recipeIngredient"] == ["1 tea bag"]
    assert calls(aioclient_mock, "put", "image")[-1][2] is not None

    with pytest.raises(ServiceValidationError) as err:
        await act(hass, "import_recipe", {"ingredients": ["salt"]})
    assert err.value.translation_key == "name_required"
    with pytest.raises(ServiceValidationError) as err:
        await act(hass, "import_recipe", {})
    assert err.value.translation_key == "nothing_to_import"


async def test_import_description_and_empty(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, setup_integration: MockConfigEntry
) -> None:
    """A description fills an empty one; a recipe with no steps is not saved."""
    parsed = load("from_source.json")
    parsed["recipe"]["description"] = ""
    importer(aioclient_mock, {"json": parsed})
    await act(hass, "import_recipe", {"url": "https://r.test/x", "description": "Mine"})
    assert calls(aioclient_mock, "post", r"/api/recipe/$")[0][2]["description"] == "Mine"

    aioclient_mock.clear_requests()
    mock_tandoor(aioclient_mock)
    importer(aioclient_mock, {"json": {"recipe": {"name": "x", "steps": []}, "error": False}})
    with pytest.raises(ServiceValidationError):
        await act(hass, "import_recipe", {"url": "https://r.test/x"})


async def test_import_duplicate(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, setup_integration: MockConfigEntry
) -> None:
    """A recipe Tandoor already has is returned, unless duplicates are wanted."""
    parsed = load("from_source.json")
    parsed["duplicates"] = [{"id": 7, "name": "Pancakes"}]
    importer(aioclient_mock, {"json": parsed})
    result = await act(hass, "import_recipe", {"url": "https://r.test/x"})
    assert result == {
        "recipe_id": 7, "name": "Pancakes", "url": f"{URL}/recipe/7",
        "created": False, "duplicate": True, "method": "url",
    }
    assert not calls(aioclient_mock, "post", r"/api/recipe/$")
    result = await act(hass, "import_recipe", {"url": "https://r.test/x", "skip_duplicates": False})
    assert result["created"] is True and result["duplicate"] is True


async def test_import_duplicate_by_name(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, setup_integration: MockConfigEntry
) -> None:
    """A recipe of the same name (case ignored) counts as a duplicate, though Tandoor's importer found none."""
    importer(aioclient_mock, {"json": load("from_source.json")})
    result = await act(hass, "import_recipe", {"url": "https://r.test/x", "name": "lasagna "})
    assert result["recipe_id"] == 7 and result["duplicate"] is True and result["created"] is False
    search = [c for c in calls(aioclient_mock, "get", r"/api/recipe/$") if c[1].query.get("query")]
    assert search[-1][1].query["query"] == "lasagna"


async def test_import_picture_fails(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, setup_integration: MockConfigEntry
) -> None:
    """The recipe is kept when its picture can't be set; an importer error is an action error."""
    aioclient_mock.post(f"{API}/recipe-from-source/", json=load("from_source.json"))
    aioclient_mock.post(f"{API}/recipe/", json={"id": 55})
    aioclient_mock.put(f"{API}/recipe/55/image/", status=500)
    result = await act(hass, "import_recipe", {"url": "https://r.test/x"})
    assert result["image"] is False and result["created"] is True

    aioclient_mock.clear_requests()
    mock_tandoor(aioclient_mock)
    aioclient_mock.post(f"{API}/recipe-from-source/", json={"error": True, "msg": "Blocked by the site"})
    with pytest.raises(HomeAssistantError, match="Blocked by the site"):
        await act(hass, "import_recipe", {"url": "https://r.test/x"})
    # Without asking for the response, nothing comes back.
    aioclient_mock.clear_requests()
    mock_tandoor(aioclient_mock)
    importer(aioclient_mock, {"json": load("from_source.json")})
    assert await act(hass, "import_recipe", {"url": "https://r.test/x"}, response=False) is None


async def test_add_to_meal_plan(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, setup_integration: MockConfigEntry
) -> None:
    """A recipe planned for dinner, with its servings and its ingredients on the shopping list."""
    aioclient_mock.post(
        f"{API}/meal-plan/",
        json={"id": 30, "title": "", "recipe": {"id": 7, "name": "Lasagna"}, "servings": 6,
              "from_date": "2026-12-20T00:00:00-06:00", "to_date": "2026-12-20T00:00:00-06:00",
              "meal_type": {"id": 3, "name": "Dinner", "order": 2, "time": "18:30:00"}, "note": ""},
    )
    result = await act(
        hass, "add_to_meal_plan",
        {"recipe_id": 7, "date": "2026-12-20", "meal_type": "dinner", "add_to_shopping_list": True},
    )
    assert result["id"] == 30 and result["recipe"] == "Lasagna" and result["time"] == "18:30"
    sent = calls(aioclient_mock, "post", "meal-plan")[0][2]
    assert sent == {
        "title": "",
        "from_date": "2026-12-20T00:00:00",
        "to_date": "2026-12-20T00:00:00",
        "meal_type": {"id": 3, "name": "Dinner"},
        "note": "",
        "servings": 6,
        "addshopping": True,
        "recipe": {"id": 7, "name": "Lasagna"},
    }


async def test_add_to_meal_plan_title_and_errors(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, setup_integration: MockConfigEntry
) -> None:
    """A titled meal on the first meal type today; a meal type by ID; unknown or missing ones refused."""
    aioclient_mock.post(f"{API}/meal-plan/", json={"id": 31})
    result = await act(hass, "add_to_meal_plan", {"title": "Pizza night", "servings": 3, "note": "Friday"})
    assert result == {"id": 31}
    sent = calls(aioclient_mock, "post", "meal-plan")[0][2]
    assert sent["meal_type"] == {"id": 1, "name": "Breakfast"}
    assert sent["servings"] == 3 and "recipe" not in sent
    await act(hass, "add_to_meal_plan", {"title": "x", "meal_type": "2", "date": "2026-12-20", "to_date": "2026-12-19"})
    sent = calls(aioclient_mock, "post", "meal-plan")[-1][2]
    assert sent["meal_type"]["id"] == 2 and sent["to_date"] == "2026-12-20T00:00:00"

    with pytest.raises(ServiceValidationError) as err:
        await act(hass, "add_to_meal_plan", {"title": "x", "meal_type": "Brunch"})
    assert err.value.translation_key == "unknown_meal_type"
    assert "Breakfast, Lunch, Dinner" in err.value.translation_placeholders["known"]
    with pytest.raises(ServiceValidationError) as err:
        await act(hass, "add_to_meal_plan", {})
    assert err.value.translation_key == "recipe_or_title"

    aioclient_mock.clear_requests()
    mock_tandoor(aioclient_mock)
    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{API}/meal-type/", json={"count": 0, "next": None, "results": []})
    with pytest.raises(ServiceValidationError) as err:
        await act(hass, "add_to_meal_plan", {"title": "x"})
    assert err.value.translation_key == "no_meal_type"


async def test_add_to_shopping_list(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, setup_integration: MockConfigEntry
) -> None:
    """A recipe's ingredients, and items read by Tandoor's parser (as they are when it can't)."""
    aioclient_mock.put(f"{API}/recipe/7/shopping/", json={})
    aioclient_mock.post(
        f"{API}/ingredient-parser/post/",
        json={"ingredients": [{"amount": 2, "unit": {"name": "kg"}, "food": {"name": "potatoes"}}, {"food": None}]},
    )
    aioclient_mock.post(f"{API}/shopping-list-entry/", json={"id": 1})
    result = await act(
        hass, "add_to_shopping_list", {"recipe_id": 7, "servings": 2, "items": ["2 kg potatoes", "a treat", " "]}
    )
    assert result == {"items_added": 2, "recipe_id": 7}
    assert calls(aioclient_mock, "put", "recipe/7/shopping")[0][2] == {"ingredients": None, "servings": 2.0}
    added = [c[2] for c in calls(aioclient_mock, "post", "shopping-list-entry")]
    assert added == [
        {"food": {"name": "potatoes"}, "amount": 2.0, "unit": {"name": "kg"}},
        {"food": {"name": "a treat"}, "amount": 0.0, "unit": None},
    ]

    aioclient_mock.clear_requests()
    mock_tandoor(aioclient_mock)
    aioclient_mock.post(f"{API}/ingredient-parser/post/", status=500)
    aioclient_mock.post(f"{API}/shopping-list-entry/", json={"id": 2})
    await act(hass, "add_to_shopping_list", {"items": ["milk"]}, response=False)
    assert calls(aioclient_mock, "post", "shopping-list-entry")[0][2]["food"] == {"name": "milk"}
    with pytest.raises(ServiceValidationError) as err:
        await act(hass, "add_to_shopping_list", {"servings": 2})
    assert err.value.translation_key == "recipe_or_items"


async def test_get_recipes(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, setup_integration: MockConfigEntry
) -> None:
    """A search returns the recipes with their links and keywords."""
    result = await act(hass, "get_recipes", {"query": "lasagna", "limit": 5})
    first = result["recipes"][0]
    assert first["name"] == "Lasagna" and first["url"] == f"{URL}/recipe/7"
    assert first["keywords"] == ["Dinner"]
    search = [c for c in calls(aioclient_mock, "get", r"/api/recipe/$") if c[1].query.get("query")]
    assert search[-1][1].query["query"] == "lasagna" and search[-1][1].query["page_size"] == "5"


async def test_entry_choice(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, setup_integration: MockConfigEntry
) -> None:
    """The action's space: by ID, else the only one; unknown, missing or unloaded ones refused."""
    assert await act(hass, "get_recipes", {"config_entry_id": setup_integration.entry_id})
    with pytest.raises(ServiceValidationError) as err:
        await act(hass, "get_recipes", {"config_entry_id": "nope"})
    assert err.value.translation_key == "entry_not_found"

    other = MockConfigEntry(domain=DOMAIN, unique_id="http://other.test#1", data={"url": "http://other.test", "api_token": TOKEN})
    other.add_to_hass(hass)
    with pytest.raises(ServiceValidationError) as err:
        await act(hass, "get_recipes", {"config_entry_id": other.entry_id})
    assert err.value.translation_key == "entry_not_loaded"

    await hass.config_entries.async_unload(setup_integration.entry_id)
    with pytest.raises(ServiceValidationError) as err:
        await act(hass, "get_recipes", {})
    assert err.value.translation_key == "entry_not_found"


async def test_two_spaces_need_a_choice(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, setup_integration: MockConfigEntry
) -> None:
    """With two spaces loaded, the action must name one."""
    other_url = "http://other.test"
    for path, body in (
        ("space/", {"count": 1, "next": None, "results": [{"id": 2, "name": "Other"}]}),
        ("recipe/", {"count": 0, "results": []}),
        ("meal-plan/", {"count": 0, "next": None, "results": []}),
        ("shopping-list-entry/", {"count": 0, "next": None, "results": []}),
        ("inventory-entry/", {"count": 0, "next": None, "results": []}),
    ):
        aioclient_mock.get(f"{other_url}/api/{path}", json=body)
    aioclient_mock.get(f"{other_url}/openapi/", status=404)
    other = MockConfigEntry(domain=DOMAIN, unique_id=f"{other_url}#2", data={"url": other_url, "api_token": TOKEN})
    other.add_to_hass(hass)
    assert await hass.config_entries.async_setup(other.entry_id)
    with pytest.raises(ServiceValidationError) as err:
        await act(hass, "get_recipes", {})
    assert err.value.translation_key == "entry_required"


async def test_get_recipe(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, setup_integration: MockConfigEntry
) -> None:
    """A recipe by ID or by name, with its article HTML; unknown ones refused."""
    result = await act(hass, "get_recipe", {"recipe_id": 7})
    assert result["name"] == "Lasagna" and result["url"] == f"{URL}/recipe/7"
    assert result["html"].startswith("<p><img ")
    assert result["ingredients"][0] == "500 g ground beef"
    result = await act(hass, "get_recipe", {"name": "LASAGNA", "include_image": False})
    assert result["recipe_id"] == 7 and "<img" not in result["html"]
    result = await act(hass, "get_recipe", {"name": "lasag"})  # no exact match: the first found
    assert result["recipe_id"] == 7

    with pytest.raises(ServiceValidationError) as err:
        await act(hass, "get_recipe", {})
    assert err.value.translation_key == "recipe_or_name"
    aioclient_mock.get(f"{API}/recipe/99/", status=404, json={"detail": "Not found."})
    with pytest.raises(ServiceValidationError) as err:
        await act(hass, "get_recipe", {"recipe_id": 99})
    assert err.value.translation_key == "recipe_not_found"
    aioclient_mock.get(f"{API}/recipe/98/", status=500)
    with pytest.raises(HomeAssistantError):
        await act(hass, "get_recipe", {"recipe_id": 98})
    aioclient_mock.clear_requests()
    mock_tandoor(aioclient_mock)
    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{API}/recipe/", json={"count": 0, "results": []})
    with pytest.raises(ServiceValidationError) as err:
        await act(hass, "get_recipe", {"name": "Nothing"})
    assert err.value.translation_key == "recipe_not_found"


async def test_send_shopping_list(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, setup_integration: MockConfigEntry
) -> None:
    """What is still to buy, to a phone's Companion app, a notify entity, or WhatsApp."""
    from pytest_homeassistant_custom_component.common import async_mock_service

    phone = async_mock_service(hass, "notify", "mobile_app_iphone")
    entity = async_mock_service(hass, "notify", "send_message")
    whatsapp = async_mock_service(hass, "whatsapp", "send_message")
    hass.states.async_set("notify.iphone", "unknown")
    await async_process_ha_core_config(hass, {"external_url": "https://ha.example.com"})
    todo = "todo.tandoor_cassar_kitchen_shopping_list"

    answer = await act(hass, "send_shopping_list", {"to": "notify.mobile_app_iphone"})
    assert answer == {"items": 2, "sent_to": "notify.mobile_app_iphone"}
    sent = phone[0].data
    assert sent["title"] == "Shopping list (2 items)"
    # Eggs are checked off; a tap opens the To-do list in the app, wherever the phone is.
    assert sent["message"] == "• 2 kg potatoes\n• milk\n\nTap to open it in Home Assistant."
    assert sent["data"]["url"] == sent["data"]["clickAction"] == f"/todo?entity_id={todo}"
    # And the list is in Home Assistant's notifications, with a link to it.
    notes = persistent_notification._async_get_or_create_notifications(hass)
    note = notes[f"{DOMAIN}_shopping_{setup_integration.entry_id}"]
    assert note["title"] == "Shopping list (2 items)"
    assert note["message"].endswith(f"[Open the shopping list](/todo?entity_id={todo})")

    await act(hass, "send_shopping_list", {"to": "notify.iphone", "title": "Groceries"}, response=False)
    assert entity[0].data["entity_id"] == "notify.iphone"
    assert entity[0].data["title"] == "Groceries (2 items)"
    assert entity[0].data["message"].endswith(f"\n\nhttps://ha.example.com/todo?entity_id={todo}")

    await act(hass, "send_shopping_list", {"to": "whatsapp.send_message", "target": "15125550123"})
    assert whatsapp[0].data["target"] == ["15125550123"]
    assert whatsapp[0].data["message"].startswith("*Shopping list (2 items)*\n• 2 kg potatoes")
    assert whatsapp[0].data["message"].endswith("https://ha.example.com/todo?entity_id=" + todo)

    with pytest.raises(ServiceValidationError) as err:
        await act(hass, "send_shopping_list", {"to": "whatsapp"})
    assert err.value.translation_key == "whatsapp_target"
    with pytest.raises(ServiceValidationError) as err:
        await act(hass, "send_shopping_list", {"to": "notify.nobody"})
    assert err.value.translation_key == "unknown_destination"


async def test_send_shopping_list_addresses(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, setup_integration: MockConfigEntry
) -> None:
    """No outside address: the home one; none at all: Tandoor's page. notification: false leaves the notifications."""
    from pytest_homeassistant_custom_component.common import async_mock_service

    from custom_components.tandoor import services

    entity = async_mock_service(hass, "notify", "send_message")
    hass.states.async_set("notify.iphone", "unknown")
    with patch.object(services, "get_url", side_effect=[services.NoURLAvailableError, "http://192.168.1.2:8123"]):
        await act(hass, "send_shopping_list", {"to": "notify.iphone", "notification": False}, response=False)
    assert "\n\nhttp://192.168.1.2:8123/todo?entity_id=" in entity[0].data["message"]
    with patch.object(services, "get_url", side_effect=services.NoURLAvailableError):
        await act(hass, "send_shopping_list", {"to": "notify.iphone", "notification": False}, response=False)
    assert entity[1].data["message"].endswith(f"\n\n{URL}/shopping")
    assert not persistent_notification._async_get_or_create_notifications(hass)


async def test_shopping_message_empty() -> None:
    """An empty list says so."""
    from custom_components.tandoor.services import shopping_message

    assert shopping_message([], "Shopping list", None) == ("Shopping list (0 items)", "Nothing to buy.")
