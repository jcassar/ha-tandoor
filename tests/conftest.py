"""Fixtures: a Tandoor space answering on a mocked HTTP session.

Copyright (c) 2026 Cassar & Son Industries L.L.C.
SPDX-License-Identifier: GPL-3.0-or-later
"""

from __future__ import annotations

from datetime import date, timedelta
import json
from pathlib import Path
import re
from typing import Any

import pytest

from homeassistant.const import CONF_API_TOKEN, CONF_URL
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
try:  # The newest test harness patches habluetooth.util.recover_adapter, which newer habluetooth releases dropped.
    import habluetooth.util as _habluetooth_util

    if not hasattr(_habluetooth_util, "recover_adapter"):  # pragma: no cover
        async def _recover_adapter(*args: Any, **kwargs: Any) -> bool:
            return False

        _habluetooth_util.recover_adapter = _recover_adapter
except ImportError:  # pragma: no cover
    pass
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.tandoor.const import DOMAIN

FIXTURES = Path(__file__).parent / "fixtures"

URL = "http://tandoor.test"
API = f"{URL}/api"
TOKEN = "tda_test_token"
OPENAPI_HEAD = "openapi: 3.0.3\ninfo:\n  title: Tandoor\n  version: 0.0.0 (2.7.9)\n"


def load(name: str) -> Any:
    """A fixture file's JSON (a fresh copy each time, to change in a test)."""
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def page(results: list[dict[str, Any]]) -> dict[str, Any]:
    """A one-page DRF list."""
    return {"count": len(results), "next": None, "previous": None, "results": results}


def meal_plans(today: date | None = None) -> list[dict[str, Any]]:
    """Meal plan entries around today: lunch and dinner today, dinner tomorrow, one over two days next week."""
    today = today or dt_util.now().date()
    types = {t["name"]: t for t in load("meal_types.json")}
    lasagna = {"id": 7, "name": "Lasagna"}

    def plan(pid: int, day: date, meal_type: str, *, title: str = "", recipe: dict | None = None, to: date | None = None, note: str = "") -> dict[str, Any]:
        return {
            "id": pid,
            "title": title,
            "recipe": recipe,
            "servings": 4.0,
            "note": note,
            "from_date": f"{day.isoformat()}T00:00:00-06:00",
            "to_date": f"{(to or day).isoformat()}T00:00:00-06:00",
            "meal_type": types[meal_type],
            "meal_type_name": meal_type,
            "recipe_name": recipe["name"] if recipe else None,
        }

    return [
        plan(12, today + timedelta(days=1), "Dinner", title="Tacos"),
        plan(10, today, "Dinner", recipe=lasagna, note="Double the cheese"),
        plan(11, today, "Lunch", title="Leftovers"),
        plan(13, today + timedelta(days=7), "Lunch", recipe={"id": 8, "name": "Chili"}, to=today + timedelta(days=8)),
    ]


def mock_tandoor(aioclient_mock: AiohttpClientMocker, pantry: dict[str, Any] | None = None, **kw: Any) -> None:
    """Tandoor's answers. kw (such as exc= or status=) replaces the space's answer (the token check), pantry= the
    pantry's."""
    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{URL}/openapi/", text=OPENAPI_HEAD)
    if kw:
        aioclient_mock.get(f"{API}/space/", **kw)
    else:
        aioclient_mock.get(f"{API}/space/", json=page([load("space.json")]))
    aioclient_mock.get(f"{API}/recipe/", json=load("recipes.json"))
    aioclient_mock.get(f"{API}/recipe/7/", json=load("recipe.json"))
    aioclient_mock.get(f"{API}/meal-plan/", json=page(meal_plans()))
    aioclient_mock.get(f"{API}/meal-type/", json=page(load("meal_types.json")))
    aioclient_mock.get(f"{API}/shopping-list-entry/", json=page(load("shopping.json")))
    aioclient_mock.get(f"{API}/inventory-entry/", **(pantry or {"json": page(load("pantry.json"))}))


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Loads custom_components/ in every test."""


@pytest.fixture
def mock_api(aioclient_mock: AiohttpClientMocker) -> AiohttpClientMocker:
    """Tandoor answering every read."""
    mock_tandoor(aioclient_mock)
    return aioclient_mock


@pytest.fixture
def config_entry() -> MockConfigEntry:
    """The entry for the mocked Tandoor (not added to hass yet)."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="Tandoor (Cassar Kitchen)",
        unique_id=f"{URL}#1",
        data={CONF_URL: URL, CONF_API_TOKEN: TOKEN},
    )


@pytest.fixture
async def setup_integration(
    hass: HomeAssistant, mock_api: AiohttpClientMocker, config_entry: MockConfigEntry
) -> MockConfigEntry:
    """The integration set up against the mocked Tandoor."""
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    return config_entry


def calls(aioclient_mock: AiohttpClientMocker, method: str, path: str) -> list[tuple[Any, Any, Any, Any]]:
    """The requests made to a path (regex on the URL's path)."""
    return [
        call
        for call in aioclient_mock.mock_calls
        if call[0].lower() == method.lower() and re.search(path, str(call[1].path))
    ]
