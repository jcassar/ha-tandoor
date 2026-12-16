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
