"""The recipe picker card: its recipe list over the websocket, its pictures, and its registration.

Copyright (c) 2026 Cassar & Son Industries L.L.C.
SPDX-License-Identifier: GPL-3.0-or-later
"""

from __future__ import annotations

import io
from unittest.mock import patch

from PIL import Image

from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.tandoor.frontend import CARD_FILE, ICONS_FILE, async_register_frontend
from custom_components.tandoor.views import TandoorImageView

from .conftest import API, URL, calls, page


def jpeg(width: int = 1200, height: int = 800) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (width, height), (200, 120, 40)).save(out, "JPEG")
    return out.getvalue()


RECIPES = [
    {
        "id": 7,
        "name": "lasagna",
        "description": "Layers of pasta, ragù and béchamel.",
        "image": "http://tandoor.lan:8080/media/recipes/lasagna.jpg",
        "keywords": [{"label": "Italian"}, {"name": "pasta"}, "junk"],
        "working_time": 45,
        "waiting_time": 60,
        "servings": 6,
        "rating": 4,
        "updated_at": "2026-12-16T10:12:13.456789-06:00",
    },
    {"id": 8, "name": "Chili", "description": None, "image": None, "keywords": []},
    {"name": "no id"},
]


def mock_list(aioclient_mock: AiohttpClientMocker) -> None:
    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{API}/recipe/", json=page(RECIPES))
    aioclient_mock.get(f"{URL}/media/recipes/lasagna.jpg", content=jpeg(), headers={"Content-Type": "image/jpeg"})


async def test_recipes(hass: HomeAssistant, setup_integration: MockConfigEntry, mock_api, hass_ws_client) -> None:
    """Every recipe, sorted by name, with a picture address only when it has one."""
    mock_list(mock_api)
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": "tandoor/recipes"})
    msg = await ws.receive_json()
    assert msg["success"], msg
    result = msg["result"]
    assert result["space"] == "Tandoor (Cassar Kitchen)"
    assert result["entry_id"] == setup_integration.entry_id
    assert [r["name"] for r in result["recipes"]] == ["Chili", "lasagna"]
    chili, lasagna = result["recipes"]
    assert chili == {
        "id": 8, "name": "Chili", "description": "", "keywords": [], "working_time": 0, "waiting_time": 0,
        "servings": None, "rating": None, "updated_at": None, "url": f"{URL}/recipe/8", "image": None,
    }
    assert lasagna["keywords"] == ["Italian", "pasta"]
    assert lasagna["image"] == f"/api/tandoor/image/{setup_integration.entry_id}/7"
    assert lasagna["working_time"] == 45 and lasagna["servings"] == 6
    assert lasagna["updated_at"] == "2026-12-16T10:12:13.456789-06:00"
    assert setup_integration.runtime_data.images == {7: RECIPES[0]["image"], 8: None}


async def test_recipes_by_space(hass: HomeAssistant, setup_integration: MockConfigEntry, mock_api, hass_ws_client) -> None:
    """A space named that is not set up is refused."""
    mock_list(mock_api)
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": "tandoor/recipes", "space": setup_integration.title})
    assert (await ws.receive_json())["success"]
    await ws.send_json({"id": 2, "type": "tandoor/recipes", "space": "Elsewhere"})
    msg = await ws.receive_json()
    assert not msg["success"] and msg["error"]["code"] == "not_found"


async def test_recipes_tandoor_down(hass: HomeAssistant, setup_integration: MockConfigEntry, mock_api, hass_ws_client) -> None:
    mock_api.clear_requests()
    mock_api.get(f"{API}/recipe/", status=500, text="boom")
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": "tandoor/recipes"})
    msg = await ws.receive_json()
    assert not msg["success"] and msg["error"]["code"] == "tandoor_error"


async def test_media_url(setup_integration: MockConfigEntry) -> None:
    """Only /media/ of the configured Tandoor, whatever host the recipe names."""
    client = setup_integration.runtime_data.client
    assert client.media_url("http://elsewhere:9928/media/recipes/a.jpg") == f"{URL}/media/recipes/a.jpg"
    assert client.media_url("/media/x.png") == f"{URL}/media/x.png"
    assert client.media_url("http://evil/static/x.png") is None
    assert client.media_url("/media/../settings.py") is None
    assert client.media_url(None) is None


async def test_image(hass: HomeAssistant, setup_integration: MockConfigEntry, mock_api, hass_client, hass_ws_client) -> None:
    """A thumbnail, from the configured Tandoor, kept for the next time."""
    hass.http.register_view(TandoorImageView())
    mock_list(mock_api)
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": "tandoor/recipes"})
    await ws.receive_json()
    client = await hass_client()
    url = f"/api/tandoor/image/{setup_integration.entry_id}/7"
    resp = await client.get(f"{url}?size=80")
    assert resp.status == 200
    assert resp.content_type == "image/jpeg"
    with Image.open(io.BytesIO(await resp.read())) as image:
        assert max(image.size) == 160
    assert "max-age" in resp.headers["Cache-Control"]
    assert (await client.get(f"{url}?size=80")).status == 200
    assert len(calls(mock_api, "get", "/media/")) == 1
    # A size out of range is brought into it; a recipe without a picture, or unknown, has none.
    assert (await client.get(f"{url}?size=99999")).status == 200
    assert (await client.get(f"/api/tandoor/image/{setup_integration.entry_id}/8")).status == 404
    assert (await client.get("/api/tandoor/image/nope/7")).status == 404
    assert (await client.get(f"/api/tandoor/image/{setup_integration.entry_id}/abc")).status == 404


async def test_image_not_listed_yet(hass: HomeAssistant, setup_integration: MockConfigEntry, mock_api, hass_client) -> None:
    """A recipe not listed yet: its picture's address is read from the recipe."""
    hass.http.register_view(TandoorImageView())
    mock_api.clear_requests()
    mock_api.get(f"{API}/recipe/7/", json={"id": 7, "image": f"{URL}/media/recipes/lasagna.jpg"})
    mock_api.get(f"{URL}/media/recipes/lasagna.jpg", content=b"not a picture", headers={"Content-Type": "image/jpeg"})
    client = await hass_client()
    resp = await client.get(f"/api/tandoor/image/{setup_integration.entry_id}/7")
    # Not readable as a picture: sent as it is.
    assert resp.status == 200 and await resp.read() == b"not a picture"


async def test_image_needs_auth(hass: HomeAssistant, setup_integration: MockConfigEntry, hass_client_no_auth) -> None:
    hass.http.register_view(TandoorImageView())
    client = await hass_client_no_auth()
    assert (await client.get(f"/api/tandoor/image/{setup_integration.entry_id}/7")).status == 401


async def test_image_not_a_picture(hass: HomeAssistant, setup_integration: MockConfigEntry, mock_api, hass_client) -> None:
    hass.http.register_view(TandoorImageView())
    setup_integration.runtime_data.images[7] = f"{URL}/media/recipes/x.jpg"
    mock_api.clear_requests()
    mock_api.get(f"{URL}/media/recipes/x.jpg", text="<html>", headers={"Content-Type": "text/html"})
    client = await hass_client()
    assert (await client.get(f"/api/tandoor/image/{setup_integration.entry_id}/7")).status == 404


async def test_card_registration(hass: HomeAssistant) -> None:
    """The card's file is served and loaded in every dashboard, with the version in its URL."""
    assert CARD_FILE.is_file()
    hass.config.components.add("frontend")
    hass.http = type("Http", (), {})()
    registered = []

    async def register_static(paths):
        registered.extend(paths)

    hass.http.async_register_static_paths = register_static
    hass.http.register_view = lambda view: registered.append(view)
    with patch("homeassistant.components.frontend.add_extra_js_url") as add_js:
        await async_register_frontend(hass)
    urls = [call[0][1] for call in add_js.call_args_list]
    assert any(url.startswith("/tandoor/tandoor-recipes-card.js?v=") for url in urls)
    assert any(url.startswith("/tandoor/tandoor-icons.js?v=") for url in urls)
    assert any(url.startswith("/tandoor/tandoor-meals-card.js?v=") for url in urls)
    assert any(url.startswith("/tandoor/tandoor-card.js?v=") for url in urls)
    assert "window.customIcons.tandoor" in ICONS_FILE.read_text(encoding="utf-8")
    assert any(isinstance(item, TandoorImageView) for item in registered)
    served = {item.url_path: item.path for item in registered if hasattr(item, "url_path")}
    assert served["/tandoor/logo.png"].endswith("icon@2x.png")


async def test_card_not_registered_without_frontend(hass: HomeAssistant) -> None:
    assert "frontend" not in hass.config.components
    with patch("homeassistant.components.frontend.add_extra_js_url") as add_js:
        await async_register_frontend(hass)
    add_js.assert_not_called()
