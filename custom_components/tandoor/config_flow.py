"""Config flow: Tandoor's address and an API token (Tandoor: Settings > API).

Copyright (c) 2026 Cassar & Son Industries L.L.C.
SPDX-License-Identifier: GPL-3.0-or-later
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any
from urllib.parse import urlsplit

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_API_TOKEN, CONF_URL
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import TextSelector, TextSelectorConfig, TextSelectorType

from .api import TandoorAuthError, TandoorClient, TandoorConnectionError, TandoorError, normalize_url
from .const import DEFAULT_URL, DOMAIN, LOGGER

TOKEN_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))
URL_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.URL))


async def validate(
    hass: HomeAssistant, raw_url: str, token: str
) -> tuple[dict[str, str], dict[str, Any], dict[str, Any]]:
    """(errors, data, space): signs in to the space with the token."""
    url = normalize_url(raw_url)
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        return {CONF_URL: "invalid_url"}, {}, {}
    client = TandoorClient(async_get_clientsession(hass), url, token)
    try:
        space = await client.async_get_space()
    except TandoorAuthError:
        return {CONF_API_TOKEN: "invalid_auth"}, {}, {}
    except TandoorConnectionError:
        return {"base": "cannot_connect"}, {}, {}
    except TandoorError:
        return {"base": "not_tandoor"}, {}, {}
    except Exception:  # noqa: BLE001
        LOGGER.exception("Unexpected error checking Tandoor")
        return {"base": "unknown"}, {}, {}
    return {}, {CONF_URL: url, CONF_API_TOKEN: token.strip()}, space


def _unique_id(url: str, space: Mapping[str, Any]) -> str:
    return f"{url.lower()}#{space.get('id')}"


def _title(space: Mapping[str, Any], url: str) -> str:
    name = str(space.get("name") or "").strip()
    return f"Tandoor ({name})" if name else f"Tandoor ({urlsplit(url).hostname})"


class TandoorConfigFlow(ConfigFlow, domain=DOMAIN):
    """Sets up a Tandoor space."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """The address and the token."""
        errors: dict[str, str] = {}
        if user_input is not None:
            errors, data, space = await validate(
                self.hass, user_input[CONF_URL], user_input[CONF_API_TOKEN]
            )
            if not errors:
                await self.async_set_unique_id(_unique_id(data[CONF_URL], space))
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title=_title(space, data[CONF_URL]), data=data)
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_URL, default=user_input[CONF_URL] if user_input else DEFAULT_URL
                ): URL_SELECTOR,
                vol.Required(CONF_API_TOKEN): TOKEN_SELECTOR,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        """Tandoor refused the token."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """A new token for the same space."""
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            errors, data, space = await validate(
                self.hass, entry.data[CONF_URL], user_input[CONF_API_TOKEN]
            )
            if not errors:
                await self.async_set_unique_id(_unique_id(data[CONF_URL], space))
                self._abort_if_unique_id_mismatch(reason="wrong_space")
                return self.async_update_reload_and_abort(entry, data_updates=data)
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema({vol.Required(CONF_API_TOKEN): TOKEN_SELECTOR}),
            description_placeholders={"url": entry.data[CONF_URL]},
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """A new address or token for the same space."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            errors, data, space = await validate(
                self.hass, user_input[CONF_URL], user_input[CONF_API_TOKEN]
            )
            if not errors:
                # The address may change (a new host name, https); the space must stay the same.
                if (entry.unique_id or "").rsplit("#", 1)[-1] != str(space.get("id")):
                    return self.async_abort(reason="wrong_space")
                return self.async_update_reload_and_abort(
                    entry, unique_id=_unique_id(data[CONF_URL], space), data_updates=data
                )
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_URL, default=(user_input or entry.data)[CONF_URL]
                ): URL_SELECTOR,
                vol.Required(CONF_API_TOKEN, default=entry.data[CONF_API_TOKEN]): TOKEN_SELECTOR,
            }
        )
        return self.async_show_form(step_id="reconfigure", data_schema=schema, errors=errors)
