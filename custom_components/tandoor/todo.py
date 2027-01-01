"""The shopping list and the pantry as To-do lists: add, check off, rename and remove entries.

Copyright (c) 2026 Cassar & Son Industries L.L.C.
SPDX-License-Identifier: GPL-3.0-or-later
"""

from __future__ import annotations

from datetime import date, datetime

from homeassistant.components.todo import (
    TodoItem,
    TodoItemStatus,
    TodoListEntity,
    TodoListEntityFeature,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .api import TandoorError
from .const import DOMAIN, PANTRY_UNIT
from .coordinator import TandoorConfigEntry, TandoorCoordinator
from .entity import TandoorEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant, entry: TandoorConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """The shopping list, and the pantry when this Tandoor has one."""
    coordinator = entry.runtime_data.coordinator
    async_add_entities([TandoorShoppingList(coordinator)])
    if coordinator.data.pantry is not None:
        async_add_entities([TandoorPantry(coordinator)])


def _error(err: TandoorError) -> HomeAssistantError:
    return HomeAssistantError(
        translation_domain=DOMAIN,
        translation_key="request_failed",
        translation_placeholders={"error": str(err)},
    )


class TandoorShoppingList(TandoorEntity, TodoListEntity):
    """Tandoor's shopping list."""

    _attr_supported_features = (
        TodoListEntityFeature.CREATE_TODO_ITEM
        | TodoListEntityFeature.UPDATE_TODO_ITEM
        | TodoListEntityFeature.DELETE_TODO_ITEM
    )

    def __init__(self, coordinator: TandoorCoordinator) -> None:
        super().__init__(coordinator, "shopping")

    @property
    def todo_items(self) -> list[TodoItem]:
        """What to buy first, then what was checked off."""
        items = sorted(self.data.shopping, key=lambda item: (item.checked, item.food.lower()))
        return [
            TodoItem(
                uid=str(item.id),
                summary=item.summary or "?",
                status=TodoItemStatus.COMPLETED if item.checked else TodoItemStatus.NEEDS_ACTION,
                description=item.recipe,
            )
            for item in items
        ]

    async def async_create_todo_item(self, item: TodoItem) -> None:
        """Adds an entry; Tandoor reads "5 lb potatoes" into amount, unit and food."""
        text = (item.summary or "").strip()
        if not text:
            return
        client = self.coordinator.client
        try:
            amount, unit, food = await _parse(self.coordinator, text)
            created = await client.async_add_shopping_entry(food, amount, unit)
            if item.status == TodoItemStatus.COMPLETED and created and created.get("id"):
                await client.async_update_shopping_entry(int(created["id"]), {"checked": True})
        except TandoorError as err:
            raise _error(err) from err
        await self.coordinator.async_request_refresh()

    async def async_update_todo_item(self, item: TodoItem) -> None:
        """Checks an entry off (or back on), or renames it."""
        current = next((i for i in self.data.shopping if str(i.id) == item.uid), None)
        if current is None:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="item_not_found")
        fields: dict[str, object] = {}
        checked = item.status == TodoItemStatus.COMPLETED
        if checked != current.checked:
            fields["checked"] = checked
        try:
            if item.summary and item.summary.strip() != current.summary:
                amount, unit, food = await _parse(self.coordinator, item.summary.strip())
                fields.update(
                    {"food": {"name": food}, "amount": amount, "unit": {"name": unit} if unit else None}
                )
            if fields:
                await self.coordinator.client.async_update_shopping_entry(current.id, fields)
        except TandoorError as err:
            raise _error(err) from err
        await self.coordinator.async_request_refresh()

    async def async_delete_todo_items(self, uids: list[str]) -> None:
        """Removes entries."""
        try:
            for uid in uids:
                await self.coordinator.client.async_delete_shopping_entry(int(uid))
        except TandoorError as err:
            raise _error(err) from err
        await self.coordinator.async_request_refresh()


class TandoorPantry(TandoorEntity, TodoListEntity):
    """Tandoor's pantry: an item's due date is its expiry date, and checking it off uses it up."""

    _attr_supported_features = (
        TodoListEntityFeature.CREATE_TODO_ITEM
        | TodoListEntityFeature.UPDATE_TODO_ITEM
        | TodoListEntityFeature.DELETE_TODO_ITEM
        | TodoListEntityFeature.SET_DUE_DATE_ON_ITEM
    )

    def __init__(self, coordinator: TandoorCoordinator) -> None:
        super().__init__(coordinator, "pantry")

    @property
    def todo_items(self) -> list[TodoItem] | None:
        """What is in the pantry, what expires first on top."""
        if self.data.pantry is None:
            return None
        items = sorted(self.data.pantry, key=lambda item: (item.expires or date.max, item.food.lower()))
        return [
            TodoItem(
                uid=str(item.id),
                summary=item.summary or "?",
                status=TodoItemStatus.NEEDS_ACTION,
                due=item.expires,
                description="\n".join(part for part in (item.location, item.note) if part) or None,
            )
            for item in items
        ]

    async def async_create_todo_item(self, item: TodoItem) -> None:
        """Adds an entry to Tandoor's first location."""
        text = (item.summary or "").strip()
        if not text:
            return
        client = self.coordinator.client
        try:
            locations = await client.async_pantry_locations()
            if not locations:
                raise HomeAssistantError(translation_domain=DOMAIN, translation_key="no_pantry_location")
            payload = await self._fields(text)
            payload["inventory_location"] = min(locations, key=lambda location: location["id"])
            payload["expires"] = _expires(item.due)
            await client.async_add_pantry_entry(payload)
        except TandoorError as err:
            raise _error(err) from err
        await self.coordinator.async_request_refresh()

    async def async_update_todo_item(self, item: TodoItem) -> None:
        """Uses an entry up (checked off), or changes its food, amount or expiry date."""
        current = next((i for i in self.data.pantry or [] if str(i.id) == item.uid), None)
        if current is None:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="pantry_item_not_found")
        fields: dict[str, object] = {}
        try:
            if item.summary and item.summary.strip() != current.summary:
                fields.update(await self._fields(item.summary.strip()))
            if (expires := _expires(item.due)) != _expires(current.expires):
                fields["expires"] = expires
            if item.status == TodoItemStatus.COMPLETED:
                fields["amount"] = 0
            if fields:
                await self.coordinator.client.async_update_pantry_entry(current.id, fields)
        except TandoorError as err:
            raise _error(err) from err
        await self.coordinator.async_request_refresh()

    async def async_delete_todo_items(self, uids: list[str]) -> None:
        """Removes entries."""
        try:
            for uid in uids:
                await self.coordinator.client.async_delete_pantry_entry(int(uid))
        except TandoorError as err:
            raise _error(err) from err
        await self.coordinator.async_request_refresh()

    async def _fields(self, text: str) -> dict[str, object]:
        """The food, amount and unit in a text. Tandoor hides an entry without an amount, and refuses one without a
        unit: "lentils" is 1 piece."""
        amount, unit, food = await _parse(self.coordinator, text)
        return {"food": {"name": food}, "amount": amount or 1, "unit": {"name": unit or PANTRY_UNIT}}


def _expires(due: date | datetime | None) -> str | None:
    """A due date as Tandoor takes it."""
    if isinstance(due, datetime):
        due = due.date()
    return due.isoformat() if due else None


async def _parse(coordinator: TandoorCoordinator, text: str) -> tuple[float, str | None, str]:
    """(amount, unit, food) as Tandoor's ingredient parser reads the text; the text itself as the food
    when the parser finds none."""
    try:
        parsed = await coordinator.client.async_parse_ingredients([text])
    except TandoorError:
        parsed = []
    if parsed:
        first = parsed[0]
        food = (first.get("food") or {}).get("name") if isinstance(first.get("food"), dict) else None
        unit = (first.get("unit") or {}).get("name") if isinstance(first.get("unit"), dict) else None
        if food:
            try:
                amount = float(first.get("amount") or 0)
            except (TypeError, ValueError):
                amount = 0.0
            return amount, unit or None, str(food)
    return 0.0, None, text
