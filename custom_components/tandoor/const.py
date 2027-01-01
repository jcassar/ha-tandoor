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

# Tandoor's pantry takes no entry without a unit: the one for an item written without ("2 limes").
PANTRY_UNIT = "piece"

ATTR_CONFIG_ENTRY_ID = "config_entry_id"

# The recipe picker card (frontend/tandoor-recipes-card.js) and the pictures it shows.
CARD_URL = "/tandoor/tandoor-recipes-card.js"
MEALS_CARD_URL = "/tandoor/tandoor-meals-card.js"  # the meals card (frontend/tandoor-meals-card.js)
TANDOOR_CARD_URL = "/tandoor/tandoor-card.js"  # the Tandoor card (frontend/tandoor-card.js)
ICONS_URL = "/tandoor/tandoor-icons.js"  # the icon set: tandoor:logo, for a dashboard's icon in the sidebar
LOGO_URL = "/tandoor/logo.png"  # the integration's icon (brand/icon@2x.png), in the card's header
IMAGE_URL = "/api/tandoor/image/{entry_id}/{recipe_id}"

# Options: a time for each meal type that has none in Tandoor ({meal type ID: "18:30"}), and how long a meal lasts.
CONF_MEAL_TIMES = "meal_times"
CONF_MEAL_LENGTH = "meal_length"
DEFAULT_MEAL_LENGTH = 60  # minutes
# The times the options suggest, by the meal type's name.
SUGGESTED_TIMES = {"breakfast": "07:30", "brunch": "10:30", "lunch": "12:00", "dinner": "18:30", "supper": "18:30"}

# The meal plan as an iCalendar feed, for a phone or Google Calendar to subscribe to: at a secret address (the token is
# in the config entry's data), without signing in, from this many days back to this many ahead.
CONF_FEED_TOKEN = "feed_token"
FEED_URL = "/api/tandoor/calendar/{entry_id}/{token}/meals.ics"
FEED_DAYS_BACK = 30
FEED_DAYS_AHEAD = 90
