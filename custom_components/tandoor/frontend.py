"""Serves the recipe picker card (frontend/tandoor-recipes-card.js) and the icon set (frontend/tandoor-icons.js:
tandoor:logo), and loads both in every dashboard: no resource to add by hand.

Copyright (c) 2026 Cassar & Son Industries L.L.C.
SPDX-License-Identifier: GPL-3.0-or-later
"""

from __future__ import annotations

from pathlib import Path

from homeassistant.core import HomeAssistant

from .const import CARD_URL, DOMAIN, ICONS_URL, LOGGER, LOGO_URL

CARD_FILE = Path(__file__).parent / "frontend" / "tandoor-recipes-card.js"
ICONS_FILE = Path(__file__).parent / "frontend" / "tandoor-icons.js"
LOGO_FILE = Path(__file__).parent / "brand" / "icon@2x.png"


async def async_register_frontend(hass: HomeAssistant) -> None:
    """Registers the pictures' view, the card's file and the logo in its header; the card's file is added to the frontend's extra modules with the version in
    its URL so a new version is fetched after an update. Does nothing without the web server or the frontend."""
    if getattr(hass, "http", None) is None or "frontend" not in hass.config.components:
        LOGGER.debug("No web server or frontend: the recipe picker card is not registered")
        return
    # Imported here: both are after_dependencies, absent in setups without a frontend.
    from homeassistant.components.frontend import add_extra_js_url  # noqa: PLC0415
    from homeassistant.components.http import StaticPathConfig  # noqa: PLC0415
    from homeassistant.loader import async_get_integration  # noqa: PLC0415

    from .views import TandoorImageView  # noqa: PLC0415

    hass.http.register_view(TandoorImageView())
    version = (await async_get_integration(hass, DOMAIN)).version
    await hass.http.async_register_static_paths(
        [
            StaticPathConfig(CARD_URL, str(CARD_FILE), True),
            StaticPathConfig(ICONS_URL, str(ICONS_FILE), True),
            StaticPathConfig(LOGO_URL, str(LOGO_FILE), True),
        ]
    )
    add_extra_js_url(hass, f"{CARD_URL}?v={version}")
    add_extra_js_url(hass, f"{ICONS_URL}?v={version}")
