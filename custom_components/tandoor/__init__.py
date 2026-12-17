"""The Tandoor Recipes integration: your recipes, meal plan and shopping list in Home Assistant.

Copyright (c) 2026 Cassar & Son Industries L.L.C.
SPDX-License-Identifier: GPL-3.0-or-later
"""

from __future__ import annotations

from homeassistant.const import CONF_API_TOKEN, CONF_URL, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType

from .api import TandoorAuthError, TandoorClient, TandoorError
from .const import CONF_FEED_TOKEN, DOMAIN
from .coordinator import TandoorConfigEntry, TandoorCoordinator, TandoorRuntime
from .feed import TandoorFeedView, new_token
from .frontend import async_register_frontend
from .services import async_setup_services
from .translate import load_translations, translation_store
from .websocket import async_setup_websocket

PLATFORMS: list[Platform] = [Platform.CALENDAR, Platform.SENSOR, Platform.TODO]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Registers the actions (tandoor.import_recipe and the others) and the recipe picker card."""
    async_setup_services(hass)
    async_setup_websocket(hass)
    await async_register_frontend(hass)
    if getattr(hass, "http", None) is not None:  # the calendar feed, for a phone to subscribe to
        hass.http.register_view(TandoorFeedView(hass))
    return True


async def async_setup_entry(hass: HomeAssistant, entry: TandoorConfigEntry) -> bool:
    """Connects to one Tandoor space."""
    if not entry.data.get(CONF_FEED_TOKEN):  # the calendar feed's secret address, made once
        hass.config_entries.async_update_entry(entry, data={**entry.data, CONF_FEED_TOKEN: new_token()})
    client = TandoorClient(
        async_get_clientsession(hass), entry.data[CONF_URL], entry.data[CONF_API_TOKEN]
    )
    try:
        space = await client.async_get_space()
    except TandoorAuthError as err:
        raise ConfigEntryAuthFailed(translation_domain=DOMAIN, translation_key="auth_failed") from err
    except TandoorError as err:
        raise ConfigEntryNotReady(
            translation_domain=DOMAIN,
            translation_key="cannot_connect",
            translation_placeholders={"error": str(err)},
        ) from err
    version = await client.async_get_version()
    coordinator = TandoorCoordinator(hass, entry, client)
    store = translation_store(hass, entry.entry_id)
    entry.runtime_data = TandoorRuntime(
        client=client,
        space=space,
        version=version,
        coordinator=coordinator,
        translations=await load_translations(store),
        translations_store=store,
    )
    await coordinator.async_config_entry_first_refresh()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: TandoorConfigEntry) -> bool:
    """Disconnects."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: TandoorConfigEntry) -> None:
    """Deletes the translations saved for this Tandoor space."""
    await translation_store(hass, entry.entry_id).async_remove()
