"""The base entity: every entity belongs to the Tandoor space's one device.

Copyright (c) 2026 Cassar & Son Industries L.L.C.
SPDX-License-Identifier: GPL-3.0-or-later
"""

from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import TandoorConfigEntry, TandoorCoordinator, TandoorData


def space_device(entry: TandoorConfigEntry) -> DeviceInfo:
    """The Tandoor space, as a service device."""
    runtime = entry.runtime_data
    return DeviceInfo(
        identifiers={(DOMAIN, entry.entry_id)},
        name=entry.title,
        manufacturer="Tandoor Recipes",
        model="Space",
        sw_version=runtime.version,
        entry_type=DeviceEntryType.SERVICE,
        configuration_url=runtime.client.url,
    )


def shopping_list_entity(hass: HomeAssistant, entry: TandoorConfigEntry) -> str | None:
    """The entity ID of the space's shopping list (the pantry is a To-do list too)."""
    return er.async_get(hass).async_get_entity_id("todo", DOMAIN, f"{entry.entry_id}_shopping")


class TandoorEntity(CoordinatorEntity[TandoorCoordinator]):
    """An entity fed by the coordinator."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: TandoorCoordinator, key: str) -> None:
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = space_device(entry)

    @property
    def data(self) -> TandoorData:
        """The coordinator's latest reading."""
        return self.coordinator.data
