"""Tests of the config flow: set-up, new token, new address.

Copyright (c) 2026 Cassar & Son Industries L.L.C.
SPDX-License-Identifier: GPL-3.0-or-later
"""

from __future__ import annotations

from unittest.mock import patch

import aiohttp
import pytest

from homeassistant.config_entries import SOURCE_USER
from homeassistant.const import CONF_API_TOKEN, CONF_URL
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.tandoor.const import DOMAIN

from .conftest import API, TOKEN, URL, load, mock_tandoor, page


async def test_user_flow(hass: HomeAssistant, mock_api: AiohttpClientMocker) -> None:
    """The address (written loosely) and the token make an entry named after the space."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_URL: "http://tandoor.test/api/", CONF_API_TOKEN: f" {TOKEN} "}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Tandoor (Cassar Kitchen)"
    assert result["data"] == {CONF_URL: URL, CONF_API_TOKEN: TOKEN}
    assert result["result"].unique_id == f"{URL}#1"


async def test_user_flow_unnamed_space(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    """A space with no name is named after the host."""
    mock_tandoor(aioclient_mock, json=page([{"id": 4, "name": ""}]))
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}, data={CONF_URL: URL, CONF_API_TOKEN: TOKEN}
    )
    assert result["title"] == "Tandoor (tandoor.test)"


@pytest.mark.parametrize(
    ("answer", "url", "errors"),
    [
        ({"status": 401, "json": {"detail": "Invalid token."}}, URL, {CONF_API_TOKEN: "invalid_auth"}),
        ({"exc": aiohttp.ClientError()}, URL, {"base": "cannot_connect"}),
        ({"status": 404, "text": "Not found"}, URL, {"base": "not_tandoor"}),
        ({}, "ftp://tandoor.test", {CONF_URL: "invalid_url"}),
    ],
)
async def test_user_flow_errors(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, answer: dict, url: str, errors: dict
) -> None:
    """Each failure shows the form again with its error, and a retry works."""
    mock_tandoor(aioclient_mock, **answer)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_URL: url, CONF_API_TOKEN: TOKEN}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == errors
    mock_tandoor(aioclient_mock)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_URL: URL, CONF_API_TOKEN: TOKEN}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_user_flow_unexpected(hass: HomeAssistant, mock_api: AiohttpClientMocker) -> None:
    """An unexpected error is "unknown"."""
    with patch(
        "custom_components.tandoor.config_flow.TandoorClient.async_get_space", side_effect=ValueError
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": SOURCE_USER}, data={CONF_URL: URL, CONF_API_TOKEN: TOKEN}
        )
    assert result["errors"] == {"base": "unknown"}


async def test_already_configured(
    hass: HomeAssistant, mock_api: AiohttpClientMocker, config_entry: MockConfigEntry
) -> None:
    """The same space twice is refused."""
    config_entry.add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}, data={CONF_URL: URL, CONF_API_TOKEN: TOKEN}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_reauth(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, setup_integration: MockConfigEntry
) -> None:
    """A refused token asks for a new one; a wrong one is refused; the right one is saved."""
    entry = setup_integration
    result = await entry.start_reauth_flow(hass)
    assert result["step_id"] == "reauth_confirm"
    mock_tandoor(aioclient_mock, status=401, json={"detail": "Invalid token."})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_API_TOKEN: "bad"})
    assert result["errors"] == {CONF_API_TOKEN: "invalid_auth"}
    mock_tandoor(aioclient_mock)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_API_TOKEN: "new"})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert entry.data[CONF_API_TOKEN] == "new"


async def test_reauth_other_space(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, setup_integration: MockConfigEntry
) -> None:
    """A token for another space is refused."""
    result = await setup_integration.start_reauth_flow(hass)
    mock_tandoor(aioclient_mock, json=page([{"id": 2, "name": "Other"}]))
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_API_TOKEN: "x"})
    assert result["reason"] == "wrong_space"


async def test_reconfigure(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, setup_integration: MockConfigEntry
) -> None:
    """A new address for the same space is saved, with its new unique ID; an error shows the form."""
    entry = setup_integration
    result = await entry.start_reconfigure_flow(hass)
    assert result["step_id"] == "reconfigure"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_URL: "nope://x", CONF_API_TOKEN: TOKEN}
    )
    assert result["errors"] == {CONF_URL: "invalid_url"}
    new = "http://kitchen.test"
    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{new}/api/space/", json=page([load("space.json")]))
    mock_api_new = aioclient_mock
    for path, body in (("recipe/", load("recipes.json")), ("meal-plan/", page([])), ("shopping-list-entry/", page([]))):
        mock_api_new.get(f"{new}/api/{path}", json=body)
    mock_api_new.get(f"{new}/openapi/", status=404)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_URL: new, CONF_API_TOKEN: TOKEN}
    )
    assert result["reason"] == "reconfigure_successful"
    assert entry.data[CONF_URL] == new
    assert entry.unique_id == f"{new}#1"


async def test_reconfigure_other_space(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, setup_integration: MockConfigEntry
) -> None:
    """An address that leads to another space is refused."""
    result = await setup_integration.start_reconfigure_flow(hass)
    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{API}/space/", json=page([{"id": 9, "name": "Other"}]))
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_URL: URL, CONF_API_TOKEN: TOKEN}
    )
    assert result["reason"] == "wrong_space"
