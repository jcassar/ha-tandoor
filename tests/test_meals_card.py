"""The meals card: its meal plan over the websocket (tandoor/meals) and its file.

Copyright (c) 2026 Cassar & Son Industries L.L.C.
SPDX-License-Identifier: GPL-3.0-or-later
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.tandoor.frontend import MEALS_CARD_FILE

from .conftest import API, URL, calls, load, meal_plans, page


def with_recipes(plans: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The meal plan as Tandoor gives it: each recipe with its overview (description, picture, times)."""
    for p in plans:
        if p["recipe"] and p["recipe"]["id"] == 7:
            p["recipe"] = {
                "id": 7, "name": "Lasagna", "description": "Layers of pasta.", "image": f"{URL}/media/recipes/l.jpg",
                "keywords": [{"label": "Italian"}, {"label": "www.example.com"}], "working_time": 45, "waiting_time": 60,
            }
    return plans


def mock_plans(aioclient_mock: AiohttpClientMocker, plans: list[dict[str, Any]]) -> None:
    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{API}/meal-plan/", json=page(plans))
    aioclient_mock.get(f"{API}/meal-type/", json=page(load("meal_types.json")))


async def test_meals(hass: HomeAssistant, setup_integration: MockConfigEntry, mock_api, hass_ws_client) -> None:
    """The meals of the days asked, in order (by day, then meal type), with their recipes' details."""
    today = dt_util.now().date()
    mock_plans(mock_api, with_recipes(meal_plans(today)))
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": "tandoor/meals", "start": (today - timedelta(days=7)).isoformat(), "days": 21})
    msg = await ws.receive_json()
    assert msg["success"], msg
    result = msg["result"]
    assert result["today"] == today.isoformat()
    assert result["start"] == (today - timedelta(days=7)).isoformat()
    assert result["end"] == (today + timedelta(days=13)).isoformat()
    assert result["meal_plan_url"] == f"{URL}/mealplan"
    assert [m["name"] for m in result["meals"]] == ["Leftovers", "Lasagna", "Tacos", "Chili"]
    lasagna = result["meals"][1]
    assert lasagna["meal_type"] == "Dinner" and lasagna["note"] == "Double the cheese"
    assert lasagna["description"] == "Layers of pasta." and lasagna["working_time"] == 45
    assert lasagna["keywords"] == ["Italian", "www.example.com"]
    assert lasagna["image"] == f"/api/tandoor/image/{setup_integration.entry_id}/7"
    assert lasagna["url"] == f"{URL}/recipe/7"
    chili = result["meals"][3]
    assert chili["to_date"] == (today + timedelta(days=8)).isoformat() and chili["image"] is None
    assert "description" not in result["meals"][0]  # a meal with a title, no recipe
    assert setup_integration.runtime_data.images[7] == f"{URL}/media/recipes/l.jpg"
    # The meal types in Tandoor's order, with their times (for the plan form), and what is left to buy.
    assert result["meal_types"] == [
        {"id": 1, "name": "Breakfast", "time": None},
        {"id": 2, "name": "Lunch", "time": None},
        {"id": 3, "name": "Dinner", "time": "18:30"},
    ]
    shopping = result["shopping"]
    assert shopping["count"] == 2
    assert [i["summary"] for i in shopping["items"]] == [i.summary for i in setup_integration.runtime_data.coordinator.data.to_buy]
    assert shopping["items"][1]["recipe"] == "Lasagna"
    assert shopping["todo_entity_id"].startswith("todo.")
    query = calls(mock_api, "GET", "/api/meal-plan/")[-1][1].query
    assert query["from_date"] == result["start"] and query["to_date"] == result["end"]


async def test_meals_defaults(hass: HomeAssistant, setup_integration: MockConfigEntry, mock_api, hass_ws_client) -> None:
    """From today, for a week; entries without a date are left out."""
    mock_plans(mock_api, [{"id": 1, "title": "No date"}])
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": "tandoor/meals"})
    result = (await ws.receive_json())["result"]
    today = dt_util.now().date()
    assert result["start"] == today.isoformat() and result["end"] == (today + timedelta(days=6)).isoformat()
    assert result["meals"] == []


async def test_meals_refused(hass: HomeAssistant, setup_integration: MockConfigEntry, mock_api, hass_ws_client) -> None:
    """Too many days, an unknown space, and Tandoor down."""
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": "tandoor/meals", "days": 400})
    assert (await ws.receive_json())["error"]["code"] == "invalid_format"
    await ws.send_json({"id": 2, "type": "tandoor/meals", "space": "Elsewhere"})
    assert (await ws.receive_json())["error"]["code"] == "not_found"
    mock_api.clear_requests()
    mock_api.get(f"{API}/meal-plan/", status=500, text="boom")
    await ws.send_json({"id": 3, "type": "tandoor/meals"})
    assert (await ws.receive_json())["error"]["code"] == "tandoor_error"


def test_meals_card_file() -> None:
    text = MEALS_CARD_FILE.read_text(encoding="utf-8")
    assert 'customElements.define("tandoor-meals-card"' in text and '"tandoor/meals"' in text
