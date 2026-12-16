"""Tests of the Tandoor client (api.py).

Copyright (c) 2026 Cassar & Son Industries L.L.C.
SPDX-License-Identifier: GPL-3.0-or-later
"""

from __future__ import annotations

import asyncio

import aiohttp
import pytest

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.tandoor.api import (
    TandoorAuthError,
    TandoorClient,
    TandoorConnectionError,
    TandoorResponseError,
    normalize_url,
)

from .conftest import API, TOKEN, URL, calls


def client(hass: HomeAssistant) -> TandoorClient:
    return TandoorClient(async_get_clientsession(hass), URL, f" {TOKEN} ")


@pytest.mark.parametrize(
    ("raw", "url"),
    [
        ("tandoor.test:8080", "http://tandoor.test:8080"),
        ("http://tandoor.test/", "http://tandoor.test"),
        ("https://tandoor.test/api/", "https://tandoor.test"),
        ("http://tandoor.test/openapi", "http://tandoor.test"),
        ("  http://tandoor.test/recipes/  ", "http://tandoor.test/recipes"),
    ],
)
def test_normalize_url(raw: str, url: str) -> None:
    assert normalize_url(raw) == url


async def test_token_sent_and_errors(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    """The bearer token goes with each request; Tandoor's error statuses become our errors."""
    api = client(hass)
    aioclient_mock.get(f"{API}/space/", json={"count": 1, "next": None, "results": [{"id": 1}]})
    assert await api.async_get_space() == {"id": 1}
    assert aioclient_mock.mock_calls[-1][3]["Authorization"] == f"Bearer {TOKEN}"

    for status, body, error, text in (
        (401, {"detail": "Invalid token."}, TandoorAuthError, "Invalid token."),
        (403, None, TandoorAuthError, "HTTP 403"),
        (302, None, TandoorResponseError, "redirected"),
        (400, {"name": ["This field is required."]}, TandoorResponseError, "name:"),
        (500, None, TandoorResponseError, "HTTP 500"),
    ):
        aioclient_mock.clear_requests()
        if body is None:
            aioclient_mock.get(f"{API}/space/", status=status, text="<html>  oops </html>")
        else:
            aioclient_mock.get(f"{API}/space/", status=status, json=body)
        with pytest.raises(error, match=text):
            await api.async_get_space()

    for exc in (aiohttp.ClientError("down"), asyncio.TimeoutError()):
        aioclient_mock.clear_requests()
        aioclient_mock.get(f"{API}/space/", exc=exc)
        with pytest.raises(TandoorConnectionError):
            await api.async_get_space()


async def test_lists(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    """Paginated lists are read page after page; plain lists as they are; an empty space is an error."""
    api = client(hass)
    aioclient_mock.get(f"{API}/meal-type/?page=1", json={"count": 3, "next": "x", "results": [{"id": 1}, {"id": 2}]})
    aioclient_mock.get(f"{API}/meal-type/?page=2", json={"count": 3, "next": None, "results": [{"id": 3}]})
    assert [t["id"] for t in await api.async_meal_types()] == [1, 2, 3]
    aioclient_mock.get(f"{API}/shopping-list-entry/", json=[{"id": 9}])
    assert await api.async_shopping_entries() == [{"id": 9}]
    aioclient_mock.get(f"{API}/space/", json={"count": 0, "next": None, "results": []})
    with pytest.raises(TandoorResponseError, match="no space"):
        await api.async_get_space()
    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{API}/space/", text="hello")
    with pytest.raises(TandoorResponseError, match="not a list"):
        await api.async_get_space()


async def test_version(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    """The version comes from the OpenAPI description's head; None when it can't be read."""
    api = client(hass)
    aioclient_mock.get(f"{URL}/openapi/", text="openapi: 3.0.3\ninfo:\n  version: 0.0.0 (2.7.9)\n")
    assert await api.async_get_version() == "2.7.9"
    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{URL}/openapi/", text="openapi: 3.0.3\ninfo:\n  version: 1.5.20\n")
    assert await api.async_get_version() == "1.5.20"
    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{URL}/openapi/", text="nothing here")
    assert await api.async_get_version() is None
    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{URL}/openapi/", status=404)
    assert await api.async_get_version() is None
    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{URL}/openapi/", exc=aiohttp.ClientError())
    assert await api.async_get_version() is None


async def test_writes(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    """The write requests: their paths and bodies."""
    api = client(hass)
    aioclient_mock.post(f"{API}/recipe-from-source/", json={"recipe": {"name": "x"}, "error": False})
    assert (await api.async_parse_source(url="https://r.test/x"))["recipe"]["name"] == "x"
    assert calls(aioclient_mock, "post", "recipe-from-source")[-1][2] == {"url": "https://r.test/x"}

    aioclient_mock.clear_requests()
    aioclient_mock.post(f"{API}/recipe-from-source/", json={"error": True, "msg": "No recipe"})
    with pytest.raises(TandoorResponseError, match="No recipe"):
        await api.async_parse_source(data="<p>x</p>")
    aioclient_mock.clear_requests()
    aioclient_mock.post(f"{API}/recipe-from-source/", json=[])
    with pytest.raises(TandoorResponseError, match="no recipe"):
        await api.async_parse_source(data="<p>x</p>")

    aioclient_mock.post(f"{API}/ingredient-parser/post/", json={"ingredient": None, "ingredients": [{"amount": 2}]})
    assert await api.async_parse_ingredients(["2 eggs"]) == [{"amount": 2}]
    aioclient_mock.post(f"{API}/recipe/", json={"id": 5})
    assert await api.async_create_recipe({"name": "x"}) == {"id": 5}
    aioclient_mock.put(f"{API}/recipe/5/image/", json={"image": "x"})
    await api.async_set_recipe_image(5, "https://img.test/x.jpg")
    aioclient_mock.put(f"{API}/recipe/5/shopping/", json={})
    await api.async_recipe_to_shopping(5, 2)
    assert calls(aioclient_mock, "put", "shopping")[-1][2] == {"ingredients": None, "servings": 2}
    aioclient_mock.post(f"{API}/shopping-list-entry/", json={"id": 1})
    await api.async_add_shopping_entry("milk")
    assert calls(aioclient_mock, "post", "shopping-list-entry")[-1][2] == {
        "food": {"name": "milk"}, "amount": 0, "unit": None
    }
    aioclient_mock.patch(f"{API}/shopping-list-entry/1/", json={})
    await api.async_update_shopping_entry(1, {"checked": True})
    aioclient_mock.delete(f"{API}/shopping-list-entry/1/", status=204)
    await api.async_delete_shopping_entry(1)
    aioclient_mock.post(f"{API}/meal-plan/", json={"id": 3})
    assert await api.async_create_meal_plan({}) == {"id": 3}
    aioclient_mock.delete(f"{API}/meal-plan/3/", status=204)
    await api.async_delete_meal_plan(3)
    aioclient_mock.get(f"{API}/recipe/", json={"count": 2, "results": [{"id": 1}]})
    assert await api.async_recipe_count() == 2
    assert await api.async_search_recipes("soup", 5) == [{"id": 1}]
    assert api.recipe_url(5) == f"{URL}/recipe/5"
    assert api.meal_plan_url == f"{URL}/mealplan"
