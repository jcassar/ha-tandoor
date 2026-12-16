"""What's for dinner: the question read (whatsfor.parse), the answer said, the action, the intent and the blueprints.

Copyright (c) 2026 Cassar & Son Industries L.L.C.
SPDX-License-Identifier: GPL-3.0-or-later
"""

from __future__ import annotations

import asyncio
from datetime import date, datetime, time, timedelta
from pathlib import Path
import shutil
from typing import Any

from aiohttp import ClientError
from freezegun.api import FrozenDateTimeFactory
import pytest

from homeassistant.core import Context, HomeAssistant
from homeassistant.helpers import intent
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.tandoor.coordinator import Meal
from custom_components.tandoor.whatsfor import Question, next_meal, parse, say

from .conftest import API, load, page

TYPES = [
    {"id": 1, "name": "Breakfast", "time": "06:30"},
    {"id": 2, "name": "Lunch", "time": None},
    {"id": 3, "name": "Dinner", "time": "18:00"},
]
WED = date(2026, 12, 16)  # a Wednesday
BLUEPRINTS = Path(__file__).parent.parent / "blueprints"


@pytest.mark.parametrize(
    ("text", "day", "meal"),
    [
        ("dinner", WED, "Dinner"),
        ("Dinner?", WED, "Dinner"),
        ("tonight", WED, "Dinner"),
        ("supper", WED, "Dinner"),
        ("lunch tomorrow", WED + timedelta(days=1), "Lunch"),
        ("tomorrow's breakfast", WED + timedelta(days=1), "Breakfast"),
        ("Tomorrow’s breakfast", WED + timedelta(days=1), "Breakfast"),
        ("breakfast on Saturday", date(2026, 12, 19), "Breakfast"),
        ("Wednesday", WED, None),
        ("dinner on Monday", date(2026, 12, 21), "Dinner"),
        ("last Monday", date(2026, 12, 14), None),
        ("last Wednesday", date(2026, 12, 9), None),
        ("yesterday", WED - timedelta(days=1), None),
        ("today", WED, None),
        ("tomorrow", WED + timedelta(days=1), None),
        ("dinners", WED, "Dinner"),
        ("", None, None),
        (None, None, None),
        ("the weekend", None, None),
    ],
)
def test_parse(text: str | None, day: date | None, meal: str | None) -> None:
    question = parse(text, TYPES, WED)
    assert question.day == day
    assert (question.meal_type or {}).get("name") == meal


def test_parse_aliases() -> None:
    """Brunch finds Lunch when there is no Brunch; supper finds Dinner; tonight without an evening meal type."""
    assert parse("brunch", TYPES, WED).meal_type["name"] == "Lunch"
    assert parse("tonight", [{"id": 1, "name": "Breakfast"}], WED).meal_type is None


def meal(mid: int, day: date, meal_type: str, name: str, at: time | None, *, until: date | None = None) -> Meal:
    order = {"Breakfast": 0, "Lunch": 1, "Dinner": 2}[meal_type]
    return Meal(
        id=mid, title=name, start=day, end=until or day, meal_type=meal_type, meal_type_order=order, meal_time=at,
        recipe_id=None, recipe_name=None, servings=None, note="",
    )


MEALS = [
    meal(1, WED, "Breakfast", "Pancakes", time(6, 30)),
    meal(2, WED, "Dinner", "Pork steak", time(18, 0)),
    meal(3, WED, "Dinner", "Green beans", time(18, 0)),
    meal(4, WED, "Dinner", "Rolls", time(18, 0)),
    meal(5, WED + timedelta(days=1), "Lunch", "Soup", None),
    meal(6, WED + timedelta(days=3), "Dinner", "Shrimp scampi", time(18, 30)),
]
NOON = datetime(2026, 12, 16, 12, 0)


@pytest.mark.parametrize(
    ("question", "speech"),
    [
        (Question(WED, TYPES[2]), "Tonight's dinner is Pork steak, Green beans, and Rolls, at 6 PM."),
        (Question(WED, TYPES[0]), "Today's breakfast is Pancakes, at 6:30 AM."),
        (Question(WED, TYPES[1]), "Nothing is planned for lunch today."),
        (Question(WED + timedelta(days=1), TYPES[1]), "Tomorrow's lunch is Soup."),
        (Question(WED + timedelta(days=3), TYPES[2]), "Saturday's dinner is Shrimp scampi, at 6:30 PM."),
        (Question(WED - timedelta(days=1), TYPES[2]), "Nothing was planned for dinner yesterday."),
        (
            Question(WED, None),
            "Today: breakfast at 6:30 AM, Pancakes; dinner at 6 PM, Pork steak, Green beans, and Rolls.",
        ),
        (Question(WED + timedelta(days=3), None), "Saturday: dinner at 6:30 PM, Shrimp scampi."),
        (Question(WED + timedelta(days=2), None), "Nothing is planned on Friday."),
        (Question(WED + timedelta(days=14), None), "Nothing is planned on Wednesday December 30."),
        (Question(None, None), "Next is dinner tonight at 6 PM: Pork steak, Green beans, and Rolls."),
    ],
)
def test_say(question: Question, speech: str) -> None:
    assert say(question, MEALS, WED, NOON) == speech


def test_say_past_and_next() -> None:
    """A past day says "was", without times; the next meal skips what is over, and can be days ahead."""
    past = [meal(1, WED - timedelta(days=1), "Dinner", "Chili", time(18, 0))]
    assert say(Question(WED - timedelta(days=1), TYPES[2]), past, WED, NOON) == "Yesterday's dinner was Chili."
    assert say(Question(WED - timedelta(days=1), None), past, WED, NOON) == "Yesterday: dinner, Chili."
    evening = datetime(2026, 12, 16, 19, 0)
    assert next_meal(MEALS, evening).title == "Soup"
    assert say(Question(None, None), MEALS, WED, evening) == "Next is lunch tomorrow: Soup."
    assert say(Question(None, None), [], WED, NOON) == "Nothing is planned in the next two weeks."
    assert say(Question(None, None), past, WED, NOON) == "Nothing is planned in the next two weeks."


@pytest.fixture
def planned(mock_api: AiohttpClientMocker) -> None:
    """Tandoor's answers (conftest): today, lunch (no time) and dinner (18:30, Tandoor's); tomorrow, dinner."""


@pytest.fixture(autouse=True)
def blueprints_cleaned(hass: HomeAssistant):
    """The blueprints a test copies into the test configuration, removed after it."""
    yield
    for kind in ("automation", "script"):
        shutil.rmtree(hass.config.path("blueprints", kind, "jcassar"), ignore_errors=True)


async def test_action(
    hass: HomeAssistant, setup_integration: MockConfigEntry, planned: None, freezer: FrozenDateTimeFactory
) -> None:
    """The sentence and the meals; the space's own meal types and times."""
    freezer.move_to(dt_util.start_of_local_day() + timedelta(hours=9))
    result = await hass.services.async_call(
        "tandoor", "whats_for", {"question": "dinner"}, blocking=True, return_response=True
    )
    assert result["speech"] == "Tonight's dinner is Lasagna, at 6:30 PM."
    assert result["day"] == dt_util.now().date().isoformat() and result["meal_type"] == "Dinner"
    assert [m["name"] for m in result["meals"]] == ["Lasagna"]
    assert result["meal_plan_url"] == "http://tandoor.test/mealplan"
    result = await hass.services.async_call("tandoor", "whats_for", {}, blocking=True, return_response=True)
    assert result["speech"] == "Next is lunch today: Leftovers."
    assert result["day"] is None and [m["name"] for m in result["meals"]] == ["Leftovers"]
    result = await hass.services.async_call(
        "tandoor", "whats_for", {"question": "tomorrow"}, blocking=True, return_response=True
    )
    assert result["speech"] == "Tomorrow: dinner at 6:30 PM, Tacos."


async def test_action_tandoor_down(
    hass: HomeAssistant, setup_integration: MockConfigEntry, mock_api: AiohttpClientMocker
) -> None:
    from homeassistant.exceptions import HomeAssistantError  # noqa: PLC0415

    mock_api.clear_requests()
    mock_api.get(f"{API}/meal-type/", exc=ClientError("down"))
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call("tandoor", "whats_for", {}, blocking=True, return_response=True)


async def test_intent(
    hass: HomeAssistant, setup_integration: MockConfigEntry, planned: None, mock_api, freezer: FrozenDateTimeFactory
) -> None:
    """TandoorWhatsFor answers; an AI assistant gets it as a tool, with its description."""
    freezer.move_to(dt_util.start_of_local_day() + timedelta(hours=9))
    assert await async_setup_component(hass, "intent", {})
    await hass.async_block_till_done()
    response = await intent.async_handle(
        hass, "test", "TandoorWhatsFor", {"question": {"value": "dinner tomorrow"}}
    )
    assert response.speech["plain"]["speech"] == "Tomorrow's dinner is Tacos, at 6:30 PM."
    assert response.speech_slots["meals"][0]["name"] == "Tacos"
    # What makes an AI assistant offer it as a tool: registered, described, and not tied to a domain.
    handler = next(h for h in intent.async_get(hass) if h.intent_type == "TandoorWhatsFor")
    assert "what's for dinner" in handler.description and handler.platforms is None
    # Tandoor down, then not set up.
    mock_api.clear_requests()
    mock_api.get(f"{API}/meal-type/", exc=ClientError("down"))
    response = await intent.async_handle(hass, "test", "TandoorWhatsFor", {})
    assert response.speech["plain"]["speech"] == "I could not reach Tandoor to read the meal plan."
    await hass.config_entries.async_unload(setup_integration.entry_id)
    response = await intent.async_handle(hass, "test", "TandoorWhatsFor", {})
    assert response.speech["plain"]["speech"] == "Tandoor is not set up in Home Assistant."


def use(hass: HomeAssistant, kind: str, name: str) -> dict[str, Any]:
    """A blueprint copied into the test configuration, as Home Assistant imports it."""
    target = Path(hass.config.path("blueprints", kind, "jcassar"))
    target.mkdir(parents=True, exist_ok=True)
    shutil.copy(BLUEPRINTS / kind / "jcassar" / name, target / name)
    return {"path": f"jcassar/{name}"}


async def test_blueprint_voice(
    hass: HomeAssistant, setup_integration: MockConfigEntry, planned: None, freezer: FrozenDateTimeFactory
) -> None:
    """Home Assistant's own assistant answers "What's for dinner tomorrow?" through the blueprint."""
    pytest.importorskip("hassil")  # the sentence matching (installed in CI)
    from homeassistant.components import conversation  # noqa: PLC0415

    freezer.move_to(dt_util.start_of_local_day() + timedelta(hours=9))
    assert await async_setup_component(hass, "homeassistant", {})  # exposed entities, for the conversation agent
    assert await async_setup_component(hass, "conversation", {})
    assert await async_setup_component(
        hass,
        "automation",
        {"automation": {"alias": "Whats for", "use_blueprint": {**use(hass, "automation", "tandoor_whats_for.yaml"), "input": {}}}},
    )
    await hass.async_block_till_done()
    for asked, said in (
        ("What's for dinner tomorrow", "Tomorrow's dinner is Tacos, at 6:30 PM."),
        ("what are we having tonight", "Tonight's dinner is Lasagna, at 6:30 PM."),
        ("what's the next meal", "Next is lunch today: Leftovers."),
    ):
        result = await conversation.async_converse(hass, asked, None, Context(), language="en")
        assert result.response.speech["plain"]["speech"] == said, asked


@pytest.mark.parametrize("expected_lingering_timers", [True])  # the calendar trigger's own refresh, every 15 minutes
async def test_blueprint_announce(
    hass: HomeAssistant, setup_integration: MockConfigEntry, planned: None, freezer: FrozenDateTimeFactory
) -> None:
    """15 minutes before dinner: on the satellite and the speaker, every dish of the meal in one sentence."""
    from pytest_homeassistant_custom_component.common import async_fire_time_changed  # noqa: PLC0415

    start = dt_util.start_of_local_day()
    freezer.move_to(start + timedelta(hours=18, minutes=10))
    announce = async_mock_service(hass, "assist_satellite", "announce")
    speak = async_mock_service(hass, "tts", "speak")
    alexa = async_mock_service(hass, "notify", "alexa_media")
    assert await async_setup_component(
        hass,
        "automation",
        {
            "automation": {
                "alias": "Announce",
                "use_blueprint": {
                    **use(hass, "automation", "tandoor_announce_meals.yaml"),
                    "input": {
                        "meal_plan": "calendar.tandoor_cassar_kitchen_meal_plan",
                        "satellites": ["assist_satellite.kitchen"],
                        "speakers": ["media_player.kitchen"],
                        "tts_engine": "tts.piper",
                        "echos": ["media_player.echo"],
                        "meal_types": ["dinner"],
                    },
                },
            }
        },
    )
    await hass.async_block_till_done()
    freezer.move_to(start + timedelta(hours=18, minutes=16))
    async_fire_time_changed(hass)
    for _ in range(50):  # the announcement, then the automation's one-minute hold
        await asyncio.sleep(0)
    freezer.move_to(start + timedelta(hours=18, minutes=18))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert [c.data["message"] for c in announce] == ["Dinner in 15 minutes: Lasagna."]
    assert speak[0].data["media_player_entity_id"] == ["media_player.kitchen"]
    assert alexa[0].data["data"] == {"type": "announce"} and alexa[0].data["target"] == ["media_player.echo"]


@pytest.mark.parametrize("expected_lingering_timers", [True])  # the time trigger, waiting for 7 PM
async def test_blueprint_nothing_planned(
    hass: HomeAssistant, setup_integration: MockConfigEntry, mock_api: AiohttpClientMocker
) -> None:
    """A notification when tomorrow has nothing planned; none when it has."""
    from homeassistant.helpers import device_registry as dr  # noqa: PLC0415

    phone_entry = MockConfigEntry(domain="mobile_app")
    phone_entry.add_to_hass(hass)
    phone = dr.async_get(hass).async_get_or_create(
        config_entry_id=phone_entry.entry_id, identifiers={("mobile_app", "x")}, name="JP iPhone"
    )
    notified = async_mock_service(hass, "notify", "mobile_app_jp_iphone")
    assert await async_setup_component(
        hass,
        "automation",
        {
            "automation": {
                "alias": "Nothing planned",
                "use_blueprint": {
                    **use(hass, "automation", "tandoor_nothing_planned.yaml"),
                    "input": {"phones": [phone.id]},
                },
            }
        },
    )
    mock_api.clear_requests()
    mock_api.get(f"{API}/meal-plan/", json=page([]))
    mock_api.get(f"{API}/meal-type/", json=page(load("meal_types.json")))
    await hass.services.async_call("automation", "trigger", {"entity_id": "automation.nothing_planned"}, blocking=True)
    await hass.async_block_till_done()
    assert len(notified) == 1
    assert notified[0].data["message"] == "Nothing is planned tomorrow. Plan it in Tandoor?"
    assert notified[0].data["data"]["url"] == "http://tandoor.test/mealplan"


async def test_blueprint_alexa_script(
    hass: HomeAssistant, setup_integration: MockConfigEntry, planned: None, freezer: FrozenDateTimeFactory
) -> None:
    """Without Alexa Media Player, the satellites answer; the Echo is left alone."""
    freezer.move_to(dt_util.start_of_local_day() + timedelta(hours=9))
    announce = async_mock_service(hass, "assist_satellite", "announce")
    alexa = async_mock_service(hass, "notify", "alexa_media")
    assert await async_setup_component(
        hass,
        "script",
        {
            "script": {
                "whats_for_dinner": {
                    "use_blueprint": {
                        **use(hass, "script", "tandoor_alexa_whats_for.yaml"),
                        "input": {"question": "dinner", "satellites": ["assist_satellite.kitchen"]},
                    }
                }
            }
        },
    )
    await hass.services.async_call("script", "whats_for_dinner", blocking=True)
    assert [c.data["message"] for c in announce] == ["Tonight's dinner is Lasagna, at 6:30 PM."]
    assert alexa == []


async def test_blueprint_alexa_script_echo(
    hass: HomeAssistant, setup_integration: MockConfigEntry, planned: None, freezer: FrozenDateTimeFactory
) -> None:
    """With Alexa Media Player: the Echo that heard the question answers it."""
    freezer.move_to(dt_util.start_of_local_day() + timedelta(hours=9))
    for name, last in (("kitchen_echo", True), ("bedroom_echo", False)):
        hass.states.async_set(f"media_player.{name}", "idle", {"last_called": last})
    asked = async_mock_service(hass, "alexa_media", "update_last_called")
    alexa = async_mock_service(hass, "notify", "alexa_media")
    assert await async_setup_component(
        hass,
        "script",
        {
            "script": {
                "whats_for_dinner": {
                    "use_blueprint": {
                        **use(hass, "script", "tandoor_alexa_whats_for.yaml"),
                        "input": {"question": "dinner", "fallback": "media_player.bedroom_echo"},
                    }
                }
            }
        },
    )
    task = hass.async_create_task(hass.services.async_call("script", "whats_for_dinner", blocking=True))
    for _ in range(20):
        await asyncio.sleep(0)
    freezer.tick(timedelta(seconds=3))  # past the script's wait for Alexa Media Player
    from pytest_homeassistant_custom_component.common import async_fire_time_changed  # noqa: PLC0415

    async_fire_time_changed(hass)
    await task
    assert len(asked) == 1
    assert alexa[0].data == {
        "message": "Tonight's dinner is Lasagna, at 6:30 PM.",
        "target": "media_player.kitchen_echo",
        "data": {"type": "tts"},
    }


async def test_llm_tool(
    hass: HomeAssistant, setup_integration: MockConfigEntry, planned: None, freezer: FrozenDateTimeFactory
) -> None:
    """Home Assistant 2026.12 and later: AI assistants get tandoor__whats_for from llm.py, and it answers."""
    pytest.importorskip("homeassistant.components.llm")
    from homeassistant.helpers import llm  # noqa: PLC0415

    from custom_components.tandoor.llm import async_get_tools  # noqa: PLC0415

    freezer.move_to(dt_util.start_of_local_day() + timedelta(hours=9))
    for component in ("homeassistant", "intent", "llm"):
        assert await async_setup_component(hass, component, {})
    await hass.async_block_till_done()
    context = llm.LLMContext("test", Context(), "en", "conversation", None)
    api = await llm.async_get_api(hass, llm.LLM_API_ASSIST, context)
    tool = next(t for t in api.tools if t.name == "tandoor__whats_for")
    assert tool.integration == "tandoor" and tool.annotations.read_only
    result = await api.async_call_tool(llm.ToolInput("tandoor__whats_for", {"question": "dinner tomorrow"}))
    assert "Tomorrow's dinner is Tacos, at 6:30 PM." in str(result)
    assert async_get_tools(hass, context, "other_api") is None
    await hass.config_entries.async_unload(setup_integration.entry_id)
    assert async_get_tools(hass, context, llm.LLM_API_ASSIST) is None
