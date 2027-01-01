"""Tests of the set-up, the entities (sensors, shopping list, meal plan calendar) and the diagnostics.

Copyright (c) 2026 Cassar & Son Industries L.L.C.
SPDX-License-Identifier: GPL-3.0-or-later
"""

from __future__ import annotations

from datetime import datetime, timedelta

import aiohttp
from freezegun.api import FrozenDateTimeFactory
import pytest

from homeassistant.components.todo import DOMAIN as TODO_DOMAIN
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed
from pytest_homeassistant_custom_component.components.diagnostics import (
    get_diagnostics_for_config_entry,
)
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker
from pytest_homeassistant_custom_component.typing import ClientSessionGenerator

from custom_components.tandoor.const import UPDATE_INTERVAL

from .conftest import API, TOKEN, URL, calls, meal_plans, mock_tandoor, page

PREFIX = "tandoor_cassar_kitchen"


# The frozen clock's day. Tests that call the HTTP API ask for hass_client after `loaded`, so that its access
# token is issued on the frozen clock.
DAY = datetime(2026, 12, 16).date()


def at(hour: int, minute: int = 0) -> datetime:
    """The test day at a local time."""
    return datetime(DAY.year, DAY.month, DAY.day, hour, minute, tzinfo=dt_util.get_default_time_zone())


@pytest.fixture
async def loaded(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    aioclient_mock: AiohttpClientMocker,
    config_entry: MockConfigEntry,
) -> MockConfigEntry:
    """Set up at noon."""
    freezer.move_to(at(12))
    mock_tandoor(aioclient_mock)
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    return config_entry


async def test_sensors(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    """Recipes, today's meals, the next meal and what is left to buy."""
    assert hass.states.get(f"sensor.{PREFIX}_recipes").state == "42"
    today = hass.states.get(f"sensor.{PREFIX}_meals_today")
    assert today.state == "2"
    assert [m["name"] for m in today.attributes["meals"]] == ["Leftovers", "Lasagna"]
    lasagna = today.attributes["meals"][1]
    assert lasagna["time"] == "18:30" and lasagna["note"] == "Double the cheese"
    assert lasagna["url"] == f"{URL}/recipe/7"
    nxt = hass.states.get(f"sensor.{PREFIX}_next_meal")
    assert nxt.state == "Leftovers"
    assert nxt.attributes["meal_type"] == "Lunch"
    shopping = hass.states.get(f"sensor.{PREFIX}_shopping_list")
    assert shopping.state == "2"
    assert shopping.attributes["items"] == ["2 kg potatoes", "milk"]


async def test_next_meal_moves_on(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, loaded: MockConfigEntry
) -> None:
    """After dinner's time today, the next meal is tomorrow's; with nothing left, it is unknown."""
    freezer.move_to(at(19))
    async_fire_time_changed(hass, dt_util.utcnow() + UPDATE_INTERVAL)
    await hass.async_block_till_done()
    nxt = hass.states.get(f"sensor.{PREFIX}_next_meal")
    assert nxt.state == "Tacos"
    assert nxt.attributes["date"] == (at(19).date() + timedelta(days=1)).isoformat()

    runtime = loaded.runtime_data
    runtime.coordinator.data.meals = []
    runtime.coordinator.async_update_listeners()
    assert hass.states.get(f"sensor.{PREFIX}_next_meal").state == "unknown"


async def test_device(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    """One service device, with Tandoor's version."""
    from homeassistant.helpers import device_registry as dr

    devices = dr.async_entries_for_config_entry(dr.async_get(hass), loaded.entry_id)
    assert len(devices) == 1
    device = devices[0]
    assert device.identifiers == {("tandoor", loaded.entry_id)}
    assert device.name == "Tandoor (Cassar Kitchen)"
    assert device.sw_version == "2.7.9"
    assert device.configuration_url == URL


async def test_shopping_todo(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, loaded: MockConfigEntry
) -> None:
    """The shopping list as a To-do list: read, add, check off, rename and remove."""
    entity_id = f"todo.{PREFIX}_shopping_list"
    assert hass.states.get(entity_id).state == "2"
    items = await hass.services.async_call(
        TODO_DOMAIN, "get_items", {}, target={"entity_id": entity_id}, blocking=True, return_response=True
    )
    listed = items[entity_id]["items"]
    assert [(i["summary"], i["status"]) for i in listed] == [
        ("milk", "needs_action"),
        ("2 kg potatoes", "needs_action"),
        ("12 eggs", "completed"),
    ]
    assert listed[0]["description"] == "Lasagna"

    aioclient_mock.post(
        f"{API}/ingredient-parser/post/",
        json={"ingredients": [{"amount": 3, "unit": {"name": "lb"}, "food": {"name": "apples"}}]},
    )
    aioclient_mock.post(f"{API}/shopping-list-entry/", json={"id": 104})
    aioclient_mock.patch(f"{API}/shopping-list-entry/101/", json={})
    aioclient_mock.patch(f"{API}/shopping-list-entry/104/", json={})
    aioclient_mock.delete(f"{API}/shopping-list-entry/103/", status=204)

    await hass.services.async_call(
        TODO_DOMAIN, "add_item", {"item": "3 lb apples"}, target={"entity_id": entity_id}, blocking=True
    )
    assert calls(aioclient_mock, "post", "shopping-list-entry")[-1][2] == {
        "food": {"name": "apples"}, "amount": 3.0, "unit": {"name": "lb"}
    }
    await hass.services.async_call(
        TODO_DOMAIN, "update_item", {"item": "101", "status": "completed"},
        target={"entity_id": entity_id}, blocking=True,
    )
    assert calls(aioclient_mock, "patch", "entry/101/")[-1][2] == {"checked": True}
    await hass.services.async_call(
        TODO_DOMAIN, "update_item", {"item": "101", "rename": "3 lb apples"},
        target={"entity_id": entity_id}, blocking=True,
    )
    assert calls(aioclient_mock, "patch", "entry/101/")[-1][2] == {
        "food": {"name": "apples"}, "amount": 3.0, "unit": {"name": "lb"}
    }
    await hass.services.async_call(
        TODO_DOMAIN, "remove_item", {"item": ["103"]}, target={"entity_id": entity_id}, blocking=True
    )
    assert calls(aioclient_mock, "delete", "entry/103/")


async def test_shopping_todo_edges(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, loaded: MockConfigEntry
) -> None:
    """A text the parser can't read is the food itself; an item added as done is checked off; errors raise."""
    from homeassistant.components.todo import TodoItem, TodoItemStatus

    entity = hass.data["entity_components"]["todo"].get_entity(f"todo.{PREFIX}_shopping_list")
    aioclient_mock.post(f"{API}/ingredient-parser/post/", status=500)
    aioclient_mock.post(f"{API}/shopping-list-entry/", json={"id": 105})
    aioclient_mock.patch(f"{API}/shopping-list-entry/105/", json={})
    await entity.async_create_todo_item(TodoItem(summary="paper towels", status=TodoItemStatus.COMPLETED))
    assert calls(aioclient_mock, "post", "shopping-list-entry")[-1][2]["food"] == {"name": "paper towels"}
    assert calls(aioclient_mock, "patch", "entry/105/")[-1][2] == {"checked": True}
    await entity.async_create_todo_item(TodoItem(summary="  "))  # nothing to add

    with pytest.raises(HomeAssistantError):
        await entity.async_update_todo_item(TodoItem(uid="999", summary="x"))
    # Unchanged: no request.
    before = len(aioclient_mock.mock_calls)
    await entity.async_update_todo_item(
        TodoItem(uid="101", summary="2 kg potatoes", status=TodoItemStatus.NEEDS_ACTION)
    )
    assert not calls(aioclient_mock, "patch", "entry/101/")
    assert len(aioclient_mock.mock_calls) >= before

    aioclient_mock.clear_requests()
    mock_tandoor(aioclient_mock)
    aioclient_mock.post(f"{API}/shopping-list-entry/", status=400, json={"food": ["bad"]})
    aioclient_mock.patch(f"{API}/shopping-list-entry/101/", status=500)
    aioclient_mock.delete(f"{API}/shopping-list-entry/101/", status=404, json={"detail": "Not found."})
    aioclient_mock.post(f"{API}/ingredient-parser/post/", json={"ingredients": [{"food": None}]})
    with pytest.raises(HomeAssistantError, match="bad"):
        await entity.async_create_todo_item(TodoItem(summary="x"))
    with pytest.raises(HomeAssistantError):
        await entity.async_update_todo_item(TodoItem(uid="101", summary="2 kg potatoes", status=TodoItemStatus.COMPLETED))
    with pytest.raises(HomeAssistantError, match="Not found"):
        await entity.async_delete_todo_items(["101"])


async def test_pantry_todo(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, loaded: MockConfigEntry
) -> None:
    """The pantry as a To-do list: read, add, change the expiry date, use up and remove."""
    entity_id = f"todo.{PREFIX}_pantry"
    target = {"entity_id": entity_id}
    assert hass.states.get(entity_id).state == "3"
    items = await hass.services.async_call(
        TODO_DOMAIN, "get_items", {}, target=target, blocking=True, return_response=True
    )
    assert [(i["summary"], i.get("due"), i.get("description")) for i in items[entity_id]["items"]] == [
        ("1 piece cauliflower", "2026-12-18", "Fridge"),
        ("500 g peas", "2027-03-01", "Freezer, Drawer 2\nOpened"),
        ("1.5 kg lentils", None, "Shelf"),
    ]

    shelf = {"id": 3, "name": "Shelf", "is_freezer": False}
    aioclient_mock.get(f"{API}/inventory-location/", json=page([{"id": 4, "name": "Freezer", "is_freezer": True}, shelf]))
    aioclient_mock.post(
        f"{API}/ingredient-parser/post/",
        json={"ingredients": [{"amount": 0, "unit": None, "food": {"name": "tofu"}}]},
    )
    aioclient_mock.post(f"{API}/inventory-entry/", json={"id": 204})
    aioclient_mock.patch(f"{API}/inventory-entry/202/", json={})
    aioclient_mock.delete(f"{API}/inventory-entry/203/", status=204)

    # No amount and no unit: Tandoor would hide the one and refuse the other.
    await hass.services.async_call(
        TODO_DOMAIN, "add_item", {"item": "tofu", "due_date": "2026-12-20"}, target=target, blocking=True
    )
    assert calls(aioclient_mock, "post", "inventory-entry")[-1][2] == {
        "food": {"name": "tofu"}, "amount": 1, "unit": {"name": "piece"},
        "inventory_location": shelf, "expires": "2026-12-20",
    }
    for change, sent in (
        ({"due_date": "2027-01-15"}, {"expires": "2027-01-15"}),
        ({"due_date": None}, {"expires": None}),
        ({"status": "completed"}, {"amount": 0}),
        ({"rename": "tofu"}, {"food": {"name": "tofu"}, "amount": 1, "unit": {"name": "piece"}}),
    ):
        await hass.services.async_call(
            TODO_DOMAIN, "update_item", {"item": "202", **change}, target=target, blocking=True
        )
        assert calls(aioclient_mock, "patch", "inventory-entry/202/")[-1][2] == sent
    await hass.services.async_call(TODO_DOMAIN, "remove_item", {"item": ["203"]}, target=target, blocking=True)
    assert calls(aioclient_mock, "delete", "inventory-entry/203/")


async def test_pantry_todo_errors(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, loaded: MockConfigEntry
) -> None:
    """A pantry without a location, an item that is gone and a refused request raise."""
    from homeassistant.components.todo import TodoItem, TodoItemStatus

    entity = hass.data["entity_components"]["todo"].get_entity(f"todo.{PREFIX}_pantry")
    aioclient_mock.get(f"{API}/inventory-location/", json=page([]))
    with pytest.raises(HomeAssistantError) as raised:
        await entity.async_create_todo_item(TodoItem(summary="tofu"))
    assert raised.value.translation_key == "no_pantry_location"
    await entity.async_create_todo_item(TodoItem(summary="  "))  # nothing to add
    with pytest.raises(HomeAssistantError) as raised:
        await entity.async_update_todo_item(TodoItem(uid="999", summary="x"))
    assert raised.value.translation_key == "pantry_item_not_found"

    aioclient_mock.clear_requests()
    mock_tandoor(aioclient_mock)
    aioclient_mock.get(f"{API}/inventory-location/", status=500)
    aioclient_mock.patch(f"{API}/inventory-entry/201/", status=400, json={"amount": ["bad"]})
    aioclient_mock.delete(f"{API}/inventory-entry/201/", status=404, json={"detail": "Not found."})
    with pytest.raises(HomeAssistantError):
        await entity.async_create_todo_item(TodoItem(summary="tofu"))
    with pytest.raises(HomeAssistantError, match="bad"):
        await entity.async_update_todo_item(TodoItem(uid="201", status=TodoItemStatus.COMPLETED))
    with pytest.raises(HomeAssistantError, match="Not found"):
        await entity.async_delete_todo_items(["201"])


async def test_no_pantry(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, config_entry: MockConfigEntry
) -> None:
    """Before Tandoor 2.6 there is no pantry: the rest works without it."""
    mock_tandoor(aioclient_mock, pantry={"status": 404})
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(f"todo.{PREFIX}_shopping_list").state == "2"
    assert hass.states.get(f"todo.{PREFIX}_pantry") is None


async def test_calendar(
    hass: HomeAssistant,
    loaded: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
    hass_client: ClientSessionGenerator,
) -> None:
    """The meal plan as a calendar: dinner at its time, the others all day."""
    entity_id = f"calendar.{PREFIX}_meal_plan"
    state = hass.states.get(entity_id)
    assert state.attributes["message"] == "Lunch: Leftovers"
    assert state.attributes["all_day"] is True

    client = await hass_client()
    start, end = at(0), at(0) + timedelta(days=10)
    resp = await client.get(f"/api/calendars/{entity_id}?start={start.isoformat()}&end={end.isoformat()}")
    assert resp.status == 200
    events = await resp.json()
    by_summary = {e["summary"]: e for e in events}
    assert set(by_summary) == {"Lunch: Leftovers", "Dinner: Lasagna", "Dinner: Tacos", "Lunch: Chili"}
    dinner = by_summary["Dinner: Lasagna"]
    assert "T18:30:00" in dinner["start"]["dateTime"]
    assert dinner["description"] == f"Double the cheese\nServings: 4\n{URL}/recipe/7"
    chili = by_summary["Lunch: Chili"]
    assert chili["end"]["date"] == (at(0).date() + timedelta(days=9)).isoformat()
    assert calls(aioclient_mock, "get", "meal-plan")

    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{API}/meal-plan/", status=500)
    resp = await client.get(f"/api/calendars/{entity_id}?start={start.isoformat()}&end={end.isoformat()}")
    assert resp.status == 500  # HA answers a calendar's HomeAssistantError with 500


async def test_calendar_no_upcoming_meal(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, aioclient_mock: AiohttpClientMocker, loaded: MockConfigEntry
) -> None:
    """With no meal ahead, the calendar is off."""
    aioclient_mock.clear_requests()
    mock_tandoor(aioclient_mock)
    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{URL}/openapi/", status=404)
    aioclient_mock.get(f"{API}/recipe/", json={"count": 0, "results": []})
    aioclient_mock.get(f"{API}/meal-plan/", json=page([]))
    aioclient_mock.get(f"{API}/shopping-list-entry/", json=page([]))
    aioclient_mock.get(f"{API}/inventory-entry/", json=page([]))
    async_fire_time_changed(hass, dt_util.utcnow() + UPDATE_INTERVAL)
    await hass.async_block_till_done()
    assert hass.states.get(f"calendar.{PREFIX}_meal_plan").state == "off"


async def test_diagnostics(
    hass: HomeAssistant, loaded: MockConfigEntry, hass_client: ClientSessionGenerator
) -> None:
    """The diagnostics hide the token and the space's personal fields."""
    diag = await get_diagnostics_for_config_entry(hass, hass_client, loaded)
    assert diag["entry"]["api_token"] == "**REDACTED**"
    assert diag["entry"]["feed_token"] == "**REDACTED**"  # the calendar feed's secret address
    assert diag["space"]["created_by"] == "**REDACTED**"
    assert diag["version"] == "2.7.9"
    assert diag["data"]["recipe_count"] == 42
    assert len(diag["data"]["meals"]) == 4
    assert TOKEN not in str(diag)


async def test_unload(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    """The entry unloads."""
    assert await hass.config_entries.async_unload(loaded.entry_id)
    assert loaded.state is ConfigEntryState.NOT_LOADED


@pytest.mark.parametrize(
    ("answer", "state"),
    [
        ({"status": 401, "json": {"detail": "Invalid token."}}, ConfigEntryState.SETUP_ERROR),
        ({"exc": aiohttp.ClientError()}, ConfigEntryState.SETUP_RETRY),
    ],
)
async def test_setup_failures(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    config_entry: MockConfigEntry,
    answer: dict,
    state: ConfigEntryState,
) -> None:
    """A refused token asks for a new one; an unreachable Tandoor is retried."""
    mock_tandoor(aioclient_mock, **answer)
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert config_entry.state is state
    if state is ConfigEntryState.SETUP_ERROR:
        assert any(f["context"]["source"] == "reauth" for f in hass.config_entries.flow.async_progress())


async def test_update_failures(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, loaded: MockConfigEntry
) -> None:
    """A failed reading makes the entities unavailable; a refused token starts a reauth."""
    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{API}/recipe/", status=500)
    async_fire_time_changed(hass, dt_util.utcnow() + UPDATE_INTERVAL)
    await hass.async_block_till_done()
    assert hass.states.get(f"sensor.{PREFIX}_recipes").state == "unavailable"

    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{API}/recipe/", status=401, json={"detail": "Invalid token."})
    async_fire_time_changed(hass, dt_util.utcnow() + UPDATE_INTERVAL * 2)
    await hass.async_block_till_done()
    assert any(f["context"]["source"] == "reauth" for f in hass.config_entries.flow.async_progress())


def test_meal_plans_fixture_is_around_today() -> None:
    """The fixture's helper takes a day."""
    day = datetime(2026, 1, 1).date()
    assert meal_plans(day)[1]["from_date"].startswith("2026-01-01")
