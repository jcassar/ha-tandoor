"""The coordinator: Tandoor's recipe count, meal plan, shopping list and pantry, read once a minute.

Copyright (c) 2026 Cassar & Son Industries L.L.C.
SPDX-License-Identifier: GPL-3.0-or-later
"""

from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from collections.abc import Mapping
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import TandoorAuthError, TandoorClient, TandoorError
from .const import CONF_MEAL_TIMES, DOMAIN, LOGGER, MEAL_PLAN_DAYS, UPDATE_INTERVAL


def parse_day(value: Any) -> date | None:
    """The day of a Tandoor date or date-time ("2026-12-16" or "2026-12-16T00:00:00+01:00")."""
    if not isinstance(value, str) or not value:
        return None
    parsed = dt_util.parse_datetime(value)
    if parsed is not None:
        return parsed.date()
    return dt_util.parse_date(value[:10])


def parse_time(value: Any) -> time | None:
    """A meal type's time ("18:30:00"), or None."""
    if not isinstance(value, str) or not value:
        return None
    return dt_util.parse_time(value)


@dataclass
class Meal:
    """One meal plan entry."""

    id: int
    title: str
    start: date
    end: date
    meal_type: str
    meal_type_order: int
    meal_time: time | None
    recipe_id: int | None
    recipe_name: str | None
    servings: float | None
    note: str

    @property
    def name(self) -> str:
        """What to show: the entry's title, else its recipe's name."""
        return self.title or self.recipe_name or self.meal_type or "Meal"

    def as_dict(self, client: TandoorClient | None = None) -> dict[str, Any]:
        """The entry as attributes and action results show it."""
        out: dict[str, Any] = {
            "id": self.id,
            "name": self.name,
            "date": self.start.isoformat(),
            "meal_type": self.meal_type,
            "recipe_id": self.recipe_id,
            "recipe": self.recipe_name,
            "servings": self.servings,
        }
        if self.end != self.start:
            out["to_date"] = self.end.isoformat()
        if self.meal_time is not None:
            out["time"] = self.meal_time.strftime("%H:%M")
        if self.note:
            out["note"] = self.note
        if client is not None and self.recipe_id is not None:
            out["url"] = client.recipe_url(self.recipe_id)
        return out

    def sort_key(self) -> tuple[date, int, time, int]:
        """By day, then by meal type (Breakfast before Dinner), then by entry."""
        return (self.start, self.meal_type_order, self.meal_time or time.max, self.id)


def meal_times(entry: ConfigEntry) -> dict[str, str]:
    """The times the options give the meal types that have none in Tandoor: {meal type ID: "18:30"}."""
    return dict(entry.options.get(CONF_MEAL_TIMES) or {})


def to_meal(raw: dict[str, Any], times: Mapping[str, str] | None = None) -> Meal | None:
    """A meal plan entry from Tandoor's JSON, or None when it has no date. A meal type without a time in Tandoor
    takes the one times gives it (the options), if any."""
    start = parse_day(raw.get("from_date"))
    if start is None:
        return None
    end = parse_day(raw.get("to_date")) or start
    meal_type = raw.get("meal_type") if isinstance(raw.get("meal_type"), dict) else {}
    recipe = raw.get("recipe") if isinstance(raw.get("recipe"), dict) else None
    servings = raw.get("servings")
    return Meal(
        id=int(raw.get("id") or 0),
        title=str(raw.get("title") or "").strip(),
        start=start,
        end=max(end, start),
        meal_type=str(meal_type.get("name") or raw.get("meal_type_name") or ""),
        meal_type_order=int(meal_type.get("order") or 0),
        meal_time=parse_time(meal_type.get("time")) or parse_time((times or {}).get(str(meal_type.get("id")))),
        recipe_id=int(recipe["id"]) if recipe and recipe.get("id") is not None else None,
        recipe_name=(recipe.get("name") if recipe else None) or raw.get("recipe_name") or None,
        servings=float(servings) if isinstance(servings, (int, float)) else None,
        note=str(raw.get("note") or "").strip(),
    )


def format_amount(amount: Any) -> str:
    """1.0 -> "1", 0.5 -> "0.5", 0 -> ""."""
    try:
        value = float(amount)
    except (TypeError, ValueError):
        return ""
    if value <= 0:
        return ""
    return f"{value:g}"


@dataclass
class ShoppingItem:
    """One shopping list entry."""

    id: int
    food: str
    amount: float
    unit: str
    checked: bool
    recipe: str | None

    @property
    def summary(self) -> str:
        """"5 lb potatoes", "milk"."""
        return " ".join(part for part in (format_amount(self.amount), self.unit, self.food) if part)


def to_item(raw: dict[str, Any]) -> ShoppingItem:
    """A shopping list entry from Tandoor's JSON."""
    food = raw.get("food") if isinstance(raw.get("food"), dict) else {}
    unit = raw.get("unit") if isinstance(raw.get("unit"), dict) else {}
    recipe = raw.get("list_recipe_data") if isinstance(raw.get("list_recipe_data"), dict) else {}
    try:
        amount = float(raw.get("amount") or 0)
    except (TypeError, ValueError):
        amount = 0.0
    return ShoppingItem(
        id=int(raw.get("id") or 0),
        food=str(food.get("name") or ""),
        amount=amount,
        unit=str(unit.get("name") or ""),
        checked=bool(raw.get("checked")),
        recipe=recipe.get("recipe_name") or None,
    )


@dataclass
class PantryItem:
    """One pantry entry."""

    id: int
    food: str
    amount: float
    unit: str
    expires: date | None
    location: str
    note: str

    @property
    def summary(self) -> str:
        """"500 g lentils"."""
        return " ".join(part for part in (format_amount(self.amount), self.unit, self.food) if part)


def to_pantry_item(raw: dict[str, Any]) -> PantryItem:
    """A pantry entry from Tandoor's JSON."""
    food = raw.get("food") if isinstance(raw.get("food"), dict) else {}
    unit = raw.get("unit") if isinstance(raw.get("unit"), dict) else {}
    location = raw.get("inventory_location") if isinstance(raw.get("inventory_location"), dict) else {}
    try:
        amount = float(raw.get("amount") or 0)
    except (TypeError, ValueError):
        amount = 0.0
    return PantryItem(
        id=int(raw.get("id") or 0),
        food=str(food.get("name") or ""),
        amount=amount,
        unit=str(unit.get("name") or ""),
        expires=parse_day(raw.get("expires")),
        location=", ".join(str(part) for part in (location.get("name"), raw.get("sub_location")) if part),
        note=str(raw.get("note") or "").strip(),
    )


@dataclass
class TandoorData:
    """What the coordinator read."""

    recipe_count: int
    meals: list[Meal] = field(default_factory=list)
    shopping: list[ShoppingItem] = field(default_factory=list)
    pantry: list[PantryItem] | None = None  # None: this Tandoor has no pantry

    def meals_on(self, day: date) -> list[Meal]:
        """The meals planned on a day (an entry over several days counts on each)."""
        return [meal for meal in self.meals if meal.start <= day <= meal.end]

    def next_meal(self, now: datetime) -> Meal | None:
        """The next meal: today's still to come (by its meal type's time, when it has one), else a later day's."""
        today = now.date()
        # Today's meals that are over: those whose time has passed, and those planned before one that has
        # (lunch, with no time, is over once dinner's 18:30 has passed).
        over: set[int] = set()
        passed = False
        for meal in reversed([m for m in self.meals if m.end == today]):
            passed = passed or (meal.meal_time is not None and meal.meal_time < now.time())
            if passed:
                over.add(meal.id)
        return next((m for m in self.meals if m.end >= today and m.id not in over), None)

    @property
    def to_buy(self) -> list[ShoppingItem]:
        """The entries not checked off yet."""
        return [item for item in self.shopping if not item.checked]


@dataclass
class TandoorRuntime:
    """What one config entry keeps."""

    client: TandoorClient
    space: dict[str, Any]
    version: str | None
    coordinator: TandoorCoordinator
    # Recipe ID -> its picture's address, as the last recipe list gave it (for the card's pictures).
    images: dict[int, str | None] = field(default_factory=dict)
    # (recipe ID, size) -> a thumbnail (bytes, content type), the most recent last.
    thumbnails: OrderedDict[tuple[int, int], tuple[bytes, str]] = field(default_factory=OrderedDict)
    # (recipe ID, its last change, language) -> the recipe translated (translate.py), the most recent last.
    translations: OrderedDict[tuple[Any, ...], dict[str, Any]] = field(default_factory=OrderedDict)
    # Where the translations are saved, to be there after a restart (translate.py).
    translations_store: Store[dict[str, Any]] | None = None


type TandoorConfigEntry = ConfigEntry[TandoorRuntime]


class TandoorCoordinator(DataUpdateCoordinator[TandoorData]):
    """Reads the recipe count, the meal plan (yesterday to two weeks ahead), the shopping list and the pantry."""

    config_entry: TandoorConfigEntry

    def __init__(self, hass: HomeAssistant, entry: TandoorConfigEntry, client: TandoorClient) -> None:
        super().__init__(
            hass,
            LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=UPDATE_INTERVAL,
        )
        self.client = client

    async def _async_update_data(self) -> TandoorData:
        today = dt_util.now().date()
        try:
            count = await self.client.async_recipe_count()
            plans = await self.client.async_meal_plans(
                today - timedelta(days=1), today + timedelta(days=MEAL_PLAN_DAYS)
            )
            entries = await self.client.async_shopping_entries()
            stock = await self.client.async_pantry_entries()
        except TandoorAuthError as err:
            raise ConfigEntryAuthFailed(
                translation_domain=DOMAIN, translation_key="auth_failed"
            ) from err
        except TandoorError as err:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="update_failed",
                translation_placeholders={"error": str(err)},
            ) from err
        meals = sorted(
            (meal for meal in (to_meal(raw, meal_times(self.config_entry)) for raw in plans) if meal is not None),
            key=Meal.sort_key,
        )
        shopping = [to_item(raw) for raw in entries]
        pantry = None if stock is None else [to_pantry_item(raw) for raw in stock]
        return TandoorData(recipe_count=count, meals=meals, shopping=shopping, pantry=pantry)
