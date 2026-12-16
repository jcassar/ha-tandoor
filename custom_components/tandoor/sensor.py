"""Sensors: recipes, today's meals, the next meal and what is left to buy.

Copyright (c) 2026 Cassar & Son Industries L.L.C.
SPDX-License-Identifier: GPL-3.0-or-later
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorEntityDescription, SensorStateClass
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .coordinator import TandoorConfigEntry, TandoorCoordinator, TandoorData
from .entity import TandoorEntity

PARALLEL_UPDATES = 0
ATTR_LIMIT = 50  # items listed in an attribute, to keep the state small


@dataclass(frozen=True, kw_only=True)
class TandoorSensorDescription(SensorEntityDescription):
    """A sensor: its value and its attributes, from the coordinator's data."""

    value: Callable[[TandoorData, TandoorCoordinator], Any]
    attrs: Callable[[TandoorData, TandoorCoordinator], dict[str, Any]] | None = None


def _today_attrs(data: TandoorData, coordinator: TandoorCoordinator) -> dict[str, Any]:
    meals = data.meals_on(dt_util.now().date())
    return {"meals": [meal.as_dict(coordinator.client) for meal in meals]}


def _next_value(data: TandoorData, coordinator: TandoorCoordinator) -> str | None:
    meal = data.next_meal(dt_util.now())
    return meal.name[:255] if meal else None


def _next_attrs(data: TandoorData, coordinator: TandoorCoordinator) -> dict[str, Any]:
    meal = data.next_meal(dt_util.now())
    return meal.as_dict(coordinator.client) if meal else {}


def _shopping_attrs(data: TandoorData, coordinator: TandoorCoordinator) -> dict[str, Any]:
    return {"items": [item.summary for item in data.to_buy[:ATTR_LIMIT]]}


SENSORS: tuple[TandoorSensorDescription, ...] = (
    TandoorSensorDescription(
        key="recipes",
        state_class=SensorStateClass.MEASUREMENT,
        value=lambda data, _: data.recipe_count,
    ),
    TandoorSensorDescription(
        key="meals_today",
        value=lambda data, _: len(data.meals_on(dt_util.now().date())),
        attrs=_today_attrs,
    ),
    TandoorSensorDescription(key="next_meal", value=_next_value, attrs=_next_attrs),
    TandoorSensorDescription(
        key="shopping_list",
        state_class=SensorStateClass.MEASUREMENT,
        value=lambda data, _: len(data.to_buy),
        attrs=_shopping_attrs,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: TandoorConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """The space's sensors."""
    coordinator = entry.runtime_data.coordinator
    async_add_entities(TandoorSensor(coordinator, description) for description in SENSORS)


class TandoorSensor(TandoorEntity, SensorEntity):
    """One of the space's figures."""

    entity_description: TandoorSensorDescription

    def __init__(self, coordinator: TandoorCoordinator, description: TandoorSensorDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> Any:
        return self.entity_description.value(self.data, self.coordinator)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        attrs = self.entity_description.attrs
        return attrs(self.data, self.coordinator) if attrs else None
