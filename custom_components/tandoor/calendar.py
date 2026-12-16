"""The meal plan as a calendar: a meal is an all-day event, or a timed one when its meal type has a time (Tandoor's,
else the options'), as long as the options say (an hour by default).

Copyright (c) 2026 Cassar & Son Industries L.L.C.
SPDX-License-Identifier: GPL-3.0-or-later
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .api import TandoorError
from .const import CONF_MEAL_LENGTH, DEFAULT_MEAL_LENGTH, DOMAIN
from .coordinator import Meal, TandoorConfigEntry, TandoorCoordinator, meal_times, to_meal
from .entity import TandoorEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant, entry: TandoorConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """The meal plan."""
    async_add_entities([TandoorMealPlanCalendar(entry.runtime_data.coordinator)])


def to_event(meal: Meal, coordinator: TandoorCoordinator) -> CalendarEvent:
    """A meal as a calendar event."""
    summary = f"{meal.meal_type}: {meal.name}" if meal.meal_type and meal.name != meal.meal_type else meal.name
    lines = [meal.note] if meal.note else []
    if meal.servings:
        lines.append(f"Servings: {meal.servings:g}")
    if meal.recipe_id is not None:
        lines.append(coordinator.client.recipe_url(meal.recipe_id))
    description = "\n".join(lines) or None
    if meal.meal_time is not None and meal.start == meal.end:
        start = datetime.combine(meal.start, meal.meal_time, dt_util.get_default_time_zone())
        length = timedelta(minutes=coordinator.config_entry.options.get(CONF_MEAL_LENGTH, DEFAULT_MEAL_LENGTH))
        return CalendarEvent(
            start=start, end=start + length, summary=summary, description=description, uid=str(meal.id)
        )
    return CalendarEvent(
        start=meal.start,
        end=meal.end + timedelta(days=1),
        summary=summary,
        description=description,
        uid=str(meal.id),
    )


class TandoorMealPlanCalendar(TandoorEntity, CalendarEntity):
    """Tandoor's meal plan."""

    def __init__(self, coordinator: TandoorCoordinator) -> None:
        super().__init__(coordinator, "meal_plan")

    @property
    def event(self) -> CalendarEvent | None:
        """The meal going on now, or the next one."""
        now = dt_util.now()
        for meal in self.data.meals:
            event = to_event(meal, self.coordinator)
            end = event.end_datetime_local
            if end > now:
                return event
        return None

    async def async_get_events(
        self, hass: HomeAssistant, start_date: datetime, end_date: datetime
    ) -> list[CalendarEvent]:
        """The meals between two moments, read from Tandoor (the calendar can show any month)."""
        first: date = dt_util.as_local(start_date).date()
        last: date = dt_util.as_local(end_date).date()
        try:
            raw = await self.coordinator.client.async_meal_plans(first, last)
        except TandoorError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="request_failed",
                translation_placeholders={"error": str(err)},
            ) from err
        times = meal_times(self.coordinator.config_entry)
        meals = sorted((m for m in (to_meal(r, times) for r in raw) if m is not None), key=Meal.sort_key)
        events = [to_event(meal, self.coordinator) for meal in meals]
        return [
            event
            for event in events
            if event.end_datetime_local > start_date and event.start_datetime_local < end_date
        ]
