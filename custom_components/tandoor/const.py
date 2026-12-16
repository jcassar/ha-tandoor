"""Constants for the Tandoor Recipes integration.

Copyright (c) 2026 Cassar & Son Industries L.L.C.
SPDX-License-Identifier: GPL-3.0-or-later
"""

from datetime import timedelta
import logging

DOMAIN = "tandoor"
LOGGER = logging.getLogger(__package__)

DEFAULT_URL = "http://tandoor.local:8080"
UPDATE_INTERVAL = timedelta(seconds=60)

# The meal plan the coordinator keeps: from yesterday to this many days ahead.
MEAL_PLAN_DAYS = 14

ATTR_CONFIG_ENTRY_ID = "config_entry_id"

# The recipe picker card (frontend/tandoor-recipes-card.js) and the pictures it shows.
CARD_URL = "/tandoor/tandoor-recipes-card.js"
MEALS_CARD_URL = "/tandoor/tandoor-meals-card.js"  # the meals card (frontend/tandoor-meals-card.js)
ICONS_URL = "/tandoor/tandoor-icons.js"  # the icon set: tandoor:logo, for a dashboard's icon in the sidebar
LOGO_URL = "/tandoor/logo.png"  # the integration's icon (brand/icon@2x.png), in the card's header
IMAGE_URL = "/api/tandoor/image/{entry_id}/{recipe_id}"
