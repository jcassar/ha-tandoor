"""The calendar feed (feed.py), its addresses (tandoor/calendar_feed), and the options: meal times, a new address.

Copyright (c) 2026 Cassar & Son Industries L.L.C.
SPDX-License-Identifier: GPL-3.0-or-later
"""

from __future__ import annotations

from unittest.mock import patch

from datetime import timedelta

from aiohttp import ClientError
import pytest

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.core_config import async_process_ha_core_config
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.tandoor.const import CONF_FEED_TOKEN, CONF_MEAL_LENGTH, CONF_MEAL_TIMES
from custom_components.tandoor.feed import _fold, feed_path, to_ics

from .conftest import API, URL, load, page


@pytest.fixture
async def web(hass: HomeAssistant) -> None:
    """The web server up before the integration, as in Home Assistant: the integration then registers the feed."""
    assert await async_setup_component(hass, "http", {})


def unfold(ics: str) -> list[str]:
    """The content lines, unfolded."""
    return ics.replace("\r\n ", "").split("\r\n")


async def test_feed(
    hass: HomeAssistant, web: None, setup_integration: MockConfigEntry, hass_client_no_auth, hass_ws_client
) -> None:
    """The meal plan, without signing in, at the secret address: timed meals in UTC, the others all day."""
    entry = setup_integration
    token = entry.data[CONF_FEED_TOKEN]
    assert len(token) >= 40
    client = await hass_client_no_auth()
    resp = await client.get(feed_path(entry))
    assert resp.status == 200
    assert resp.headers["Content-Type"].startswith("text/calendar")
    lines = unfold(await resp.text())
    assert lines[0] == "BEGIN:VCALENDAR" and lines[-2] == "END:VCALENDAR" and lines[-1] == ""
    assert "X-WR-CALNAME:Meals · Cassar Kitchen" in lines
    assert lines.count("BEGIN:VEVENT") == 4
    today = dt_util.now().date()
    # Dinner has its time in Tandoor (18:30): an hour, in UTC.
    dinner = dt_util.as_utc(dt_util.start_of_local_day(today) + timedelta(hours=18, minutes=30))
    assert f"DTSTART;VALUE=DATE-TIME:{dinner:%Y%m%dT%H%M%SZ}" in lines
    assert f"DTEND;VALUE=DATE-TIME:{dinner + timedelta(hours=1):%Y%m%dT%H%M%SZ}" in lines
    assert "SUMMARY:Dinner: Lasagna" in lines
    assert "DESCRIPTION:Double the cheese\\nServings: 4\\nhttp://tandoor.test/recipe/7" in lines
    assert "URL:http://tandoor.test/recipe/7" in lines
    assert f"UID:tandoor-meal-10@{entry.entry_id}.tandoor" in lines
    # Lunch has no time: all day; the chili, over two days.
    assert f"DTSTART;VALUE=DATE:{today:%Y%m%d}" in lines
    assert f"DTEND;VALUE=DATE:{today + timedelta(days=9):%Y%m%d}" in lines


async def test_feed_refused(
    hass: HomeAssistant, web: None, setup_integration: MockConfigEntry, mock_api: AiohttpClientMocker, hass_client_no_auth
) -> None:
    """A wrong token or entry: not found, the same way; Tandoor down or the entry unloaded: try later."""
    entry = setup_integration
    client = await hass_client_no_auth()
    assert (await client.get(f"/api/tandoor/calendar/{entry.entry_id}/wrong/meals.ics")).status == 404
    assert (await client.get(f"/api/tandoor/calendar/nope/{entry.data[CONF_FEED_TOKEN]}/meals.ics")).status == 404
    mock_api.clear_requests()
    mock_api.get(f"{API}/meal-plan/", exc=ClientError("down"))
    assert (await client.get(feed_path(entry))).status == 503
    await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED
    assert (await client.get(feed_path(entry))).status == 503


async def test_feed_addresses(hass: HomeAssistant, setup_integration: MockConfigEntry, hass_ws_client) -> None:
    """From outside and at home; None where Home Assistant has no such address."""
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": "tandoor/calendar_feed"})
    result = (await ws.receive_json())["result"]
    assert result["external"] is None
    await async_process_ha_core_config(
        hass, {"internal_url": "http://ha.lan:8123", "external_url": "https://ha.example.com"}
    )
    await ws.send_json({"id": 2, "type": "tandoor/calendar_feed"})
    result = (await ws.receive_json())["result"]
    path = feed_path(setup_integration)
    assert result["external"] == f"https://ha.example.com{path}"
    assert result["internal"] == f"http://ha.lan:8123{path}"
    assert result["entry_id"] == setup_integration.entry_id


async def test_feed_token_kept(hass: HomeAssistant, setup_integration: MockConfigEntry) -> None:
    """The address stays the same across restarts."""
    token = setup_integration.data[CONF_FEED_TOKEN]
    assert await hass.config_entries.async_reload(setup_integration.entry_id)
    assert setup_integration.data[CONF_FEED_TOKEN] == token


async def test_options_meal_times(
    hass: HomeAssistant, web: None, setup_integration: MockConfigEntry, hass_client_no_auth
) -> None:
    """The meal types without a time in Tandoor (Breakfast, Lunch) get one, suggested by name; the meal length."""
    entry = setup_integration
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    fields = {str(k): k for k in result["data_schema"].schema}
    assert list(fields) == ["Breakfast", "Lunch", CONF_MEAL_LENGTH, "new_feed_address"]  # Dinner has its time
    assert fields["Breakfast"].description == {"suggested_value": "07:30"}
    assert fields["Lunch"].description == {"suggested_value": "12:00"}
    assert result["description_placeholders"] == {"timed": "Dinner 18:30", "count": "2"}
    token = entry.data[CONF_FEED_TOKEN]
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"Lunch": "12:15:00", CONF_MEAL_LENGTH: 90, "new_feed_address": False}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options == {CONF_MEAL_TIMES: {"2": "12:15"}, CONF_MEAL_LENGTH: 90}
    assert entry.data[CONF_FEED_TOKEN] == token
    # The entry reloaded: lunch is at 12:15 now, for 90 minutes, everywhere.
    lunch = next(m for m in entry.runtime_data.coordinator.data.meals if m.meal_type == "Lunch")
    assert lunch.meal_time is not None and lunch.meal_time.strftime("%H:%M") == "12:15"
    client = await hass_client_no_auth()
    lines = unfold(await (await client.get(feed_path(entry))).text())
    noon = dt_util.as_utc(dt_util.start_of_local_day(dt_util.now().date()) + timedelta(hours=12, minutes=15))
    assert f"DTSTART;VALUE=DATE-TIME:{noon:%Y%m%dT%H%M%SZ}" in lines
    assert f"DTEND;VALUE=DATE-TIME:{noon + timedelta(minutes=90):%Y%m%dT%H%M%SZ}" in lines
    # Saved once: the form shows the saved times, not the suggestions.
    result = await hass.config_entries.options.async_init(entry.entry_id)
    fields = {str(k): k for k in result["data_schema"].schema}
    assert fields["Breakfast"].description is None
    assert fields["Lunch"].description == {"suggested_value": "12:15"}


async def test_options_new_feed_address(hass: HomeAssistant, setup_integration: MockConfigEntry) -> None:
    """A new address: a new token; the times are kept."""
    entry = setup_integration
    token = entry.data[CONF_FEED_TOKEN]
    result = await hass.config_entries.options.async_init(entry.entry_id)
    await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_MEAL_LENGTH: 60, "new_feed_address": True}
    )
    await hass.async_block_till_done()
    assert entry.data[CONF_FEED_TOKEN] != token
    assert entry.options == {CONF_MEAL_TIMES: {}, CONF_MEAL_LENGTH: 60}


async def test_options_tandoor_down(
    hass: HomeAssistant, setup_integration: MockConfigEntry, mock_api: AiohttpClientMocker
) -> None:
    """Without the meal types: only the length and the address, and the times already set are kept."""
    entry = setup_integration
    hass.config_entries.async_update_entry(entry, options={CONF_MEAL_TIMES: {"1": "08:00"}, CONF_MEAL_LENGTH: 60})
    await hass.async_block_till_done()
    mock_api.clear_requests()
    mock_api.get(f"{API}/meal-type/", exc=ClientError("down"))
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert [str(k) for k in result["data_schema"].schema] == [CONF_MEAL_LENGTH, "new_feed_address"]
    assert result["description_placeholders"] == {"timed": "none", "count": "0"}
    mock_api.clear_requests()
    mock_api.get(f"{API}/meal-type/", json=page(load("meal_types.json")))
    mock_api.get(f"{API}/meal-plan/", json=page([]))
    mock_api.get(f"{API}/recipe/", json=load("recipes.json"))
    mock_api.get(f"{API}/shopping-list-entry/", json=page([]))
    mock_api.get(f"{API}/space/", json=page([load("space.json")]))
    mock_api.get(f"{URL}/openapi/", text="openapi: 3.0.3\ninfo:\n  version: 2.0.0\n")
    result = await hass.config_entries.options.async_configure(result["flow_id"], {CONF_MEAL_LENGTH: 45})
    await hass.async_block_till_done()
    assert entry.options == {CONF_MEAL_TIMES: {"1": "08:00"}, CONF_MEAL_LENGTH: 45}


def test_ics_text_and_folding() -> None:
    """Escaped text, and long lines folded at 75 octets, never inside a character."""
    from homeassistant.components.calendar import CalendarEvent  # noqa: PLC0415

    day = dt_util.now().date()
    event = CalendarEvent(
        start=day, end=day + timedelta(days=1), summary="Bœuf; carrots, wine\\", description="é" * 80, uid="1"
    )
    ics = to_ics([(event, None)], "Meals", "x")
    assert all(len(line.encode()) <= 75 for line in ics.split("\r\n"))
    lines = unfold(ics)
    assert "SUMMARY:Bœuf\\; carrots\\, wine\\\\" in lines
    assert "DESCRIPTION:" + "é" * 80 in lines
    assert not any(line.startswith("URL:") for line in lines)
    assert _fold("short") == "short"



async def test_feed_address_own_before_cloud(
    hass: HomeAssistant, setup_integration: MockConfigEntry, hass_ws_client
) -> None:
    """From outside: Home Assistant Cloud's address only while no external URL is set; the one set comes first."""
    path = feed_path(setup_integration)
    ws = await hass_ws_client(hass)
    with patch("homeassistant.helpers.network._get_cloud_url", return_value="https://abc.ui.nabu.casa"):
        await ws.send_json({"id": 1, "type": "tandoor/calendar_feed"})
        assert (await ws.receive_json())["result"]["external"] == f"https://abc.ui.nabu.casa{path}"
        await async_process_ha_core_config(hass, {"external_url": "https://ha.example.com"})
        await ws.send_json({"id": 2, "type": "tandoor/calendar_feed"})
        assert (await ws.receive_json())["result"]["external"] == f"https://ha.example.com{path}"
