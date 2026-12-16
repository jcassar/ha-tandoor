"""Config flow: Tandoor's address and an API token (Tandoor: Settings > API). Options: the meal times, and a new
calendar feed address.

Copyright (c) 2026 Cassar & Son Industries L.L.C.
SPDX-License-Identifier: GPL-3.0-or-later
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any
from urllib.parse import urlsplit

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlowWithReload
from homeassistant.const import CONF_API_TOKEN, CONF_URL
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    BooleanSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
    TimeSelector,
)

from .api import TandoorAuthError, TandoorClient, TandoorConnectionError, TandoorError, normalize_url
from .const import (
    CONF_FEED_TOKEN,
    CONF_MEAL_LENGTH,
    CONF_MEAL_TIMES,
    DEFAULT_MEAL_LENGTH,
    DEFAULT_URL,
    DOMAIN,
    LOGGER,
    SUGGESTED_TIMES,
)
from .feed import new_token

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
    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> TandoorOptionsFlow:
        """The meal times and the calendar feed."""
        return TandoorOptionsFlow()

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


NEW_FEED = "new_feed_address"


class TandoorOptionsFlow(OptionsFlowWithReload):
    """A time for each meal type that has none in Tandoor, how long a meal lasts, and a new calendar feed address.

    The fields are the space's meal types, by name (Tandoor has no fixed list); a meal type that has its time in
    Tandoor keeps it, and is left out. A time left empty: that meal type's meals stay all-day events."""

    _untimed: list[dict[str, Any]] | None = None  # the meal types the form showed

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        entry = self.config_entry
        current: dict[str, str] = dict(entry.options.get(CONF_MEAL_TIMES) or {})
        if user_input is not None and self._untimed is not None:
            untimed = self._untimed
            times = {str(t["id"]): user_input[t["name"]][:5] for t in untimed if user_input.get(t["name"])}
            # Times of meal types not shown (Tandoor down, or a time now set in Tandoor) are kept.
            shown = {str(t["id"]) for t in untimed}
            times |= {k: v for k, v in current.items() if k not in shown}
            if user_input.get(NEW_FEED):
                self.hass.config_entries.async_update_entry(entry, data={**entry.data, CONF_FEED_TOKEN: new_token()})
            return self.async_create_entry(
                data={CONF_MEAL_TIMES: times, CONF_MEAL_LENGTH: int(user_input[CONF_MEAL_LENGTH])}
            )
        try:
            types = await entry.runtime_data.client.async_meal_types()
        except (TandoorError, AttributeError):  # Tandoor down, or the entry not loaded
            types = []
        untimed = self._untimed = [t for t in types if t.get("id") is not None and not t.get("time") and t.get("name")]
        fields: dict[Any, Any] = {}
        for t in sorted(untimed, key=lambda t: t.get("order") or 0):
            value = current.get(str(t["id"])) if CONF_MEAL_TIMES in entry.options else SUGGESTED_TIMES.get(
                str(t["name"]).strip().casefold()
            )
            fields[vol.Optional(t["name"], description={"suggested_value": value} if value else None)] = TimeSelector()
        fields[vol.Required(CONF_MEAL_LENGTH, default=entry.options.get(CONF_MEAL_LENGTH, DEFAULT_MEAL_LENGTH))] = (
            NumberSelector(
                NumberSelectorConfig(min=15, max=240, step=5, mode=NumberSelectorMode.BOX, unit_of_measurement="min")
            )
        )
        fields[vol.Optional(NEW_FEED, default=False)] = BooleanSelector()
        timed = ", ".join(f"{t['name']} {str(t['time'])[:5]}" for t in types if t.get("time") and t.get("name"))
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(fields),
            description_placeholders={"timed": timed or "none", "count": str(len(untimed))},
        )
