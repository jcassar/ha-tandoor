"""The meal plan as an iCalendar feed, for a phone's calendar or Google Calendar to subscribe to.

The feed is at a secret address: FEED_URL, with the config entry's ID and a random token kept in its data (made when
the entry is first set up; the options make a new one, and the old address then stops working). It is read without
signing in, as calendar apps cannot sign in to Home Assistant; through Home Assistant Cloud or any address Home
Assistant is reached at from outside, it works away from home too.

Each meal is an event as the calendar entity has it (calendar.to_event): at its meal type's time (Tandoor's, else the
options'), else all day. Times are written in UTC; calendar apps show them in their own time zone.

Copyright (c) 2026 Cassar & Son Industries L.L.C.
SPDX-License-Identifier: GPL-3.0-or-later
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from http import HTTPStatus
import secrets

from aiohttp import web

from homeassistant.components.calendar import CalendarEvent
from homeassistant.components.http import HomeAssistantView
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers.network import NoURLAvailableError, get_url
from homeassistant.util import dt as dt_util

from .api import TandoorError
from .calendar import to_event
from .const import CONF_FEED_TOKEN, DOMAIN, FEED_DAYS_AHEAD, FEED_DAYS_BACK, FEED_URL, LOGGER
from .coordinator import Meal, TandoorConfigEntry, meal_times, to_meal

PRODID = "-//Cassar & Son Industries//ha-tandoor//EN"


def new_token() -> str:
    """A token nobody can guess: 32 random bytes, URL-safe."""
    return secrets.token_urlsafe(32)


def feed_path(entry: TandoorConfigEntry) -> str | None:
    """The feed's path on Home Assistant, or None before the entry has its token."""
    token = entry.data.get(CONF_FEED_TOKEN)
    return FEED_URL.format(entry_id=entry.entry_id, token=token) if token else None


def feed_urls(hass: HomeAssistant, entry: TandoorConfigEntry) -> dict[str, str | None]:
    """The feed's full addresses: from outside and at home. From outside: the external URL set in Home Assistant
    (Settings → System → Network), else Home Assistant Cloud's address; the owner's own address comes first."""
    path = feed_path(entry)
    out: dict[str, str | None] = {"external": None, "internal": None}
    if path is None:
        return out
    for key, kwargs in (
        ("external", {"allow_internal": False, "prefer_external": True}),
        ("internal", {"allow_external": False, "allow_cloud": False}),
    ):
        try:
            out[key] = get_url(hass, **kwargs) + path
        except NoURLAvailableError:
            pass
    return out


def _text(value: str) -> str:
    """Text as iCalendar wants it: backslash, semicolon, comma and line breaks escaped."""
    return (
        value.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\r\n", "\\n").replace("\n", "\\n")
    )


def _fold(line: str) -> str:
    """A content line folded at 75 octets, as RFC 5545 asks (a continuation starts with a space)."""
    raw = line.encode()
    if len(raw) <= 75:
        return line
    parts: list[str] = []
    start = 0
    limit = 75
    while start < len(raw):
        end = min(start + limit, len(raw))
        while end < len(raw) and (raw[end] & 0xC0) == 0x80:  # never inside a UTF-8 character
            end -= 1
        parts.append(raw[start:end].decode())
        start = end
        limit = 74  # the leading space counts
    return "\r\n ".join(parts)


def _when(value: date | datetime) -> str:
    if isinstance(value, datetime):
        return ";VALUE=DATE-TIME:" + dt_util.as_utc(value).strftime("%Y%m%dT%H%M%SZ")
    return ";VALUE=DATE:" + value.strftime("%Y%m%d")


def to_ics(events: list[tuple[CalendarEvent, str | None]], name: str, uid_domain: str) -> str:
    """The events (each with its recipe's address, if any) as an iCalendar document."""
    stamp = dt_util.utcnow().strftime("%Y%m%dT%H%M%SZ")
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        f"PRODID:{PRODID}",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        f"X-WR-CALNAME:{_text(name)}",
        "X-WR-CALDESC:Tandoor's meal plan",
        "REFRESH-INTERVAL;VALUE=DURATION:PT1H",
        "X-PUBLISHED-TTL:PT1H",
    ]
    for event, url in events:
        lines += [
            "BEGIN:VEVENT",
            f"UID:tandoor-meal-{event.uid}@{uid_domain}",
            f"DTSTAMP:{stamp}",
            "DTSTART" + _when(event.start),
            "DTEND" + _when(event.end),
            f"SUMMARY:{_text(event.summary)}",
        ]
        if event.description:
            lines.append(f"DESCRIPTION:{_text(event.description)}")
        if url:
            lines.append(f"URL:{url}")
        lines += ["TRANSP:TRANSPARENT", "END:VEVENT"]  # a meal does not make you busy
    lines.append("END:VCALENDAR")
    return "\r\n".join(_fold(line) for line in lines) + "\r\n"


class TandoorFeedView(HomeAssistantView):
    """GET FEED_URL: the meal plan as iCalendar, for the right token only."""

    url = FEED_URL
    name = "api:tandoor:calendar"
    requires_auth = False  # calendar apps cannot sign in: the token is the key

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass

    async def get(self, request: web.Request, entry_id: str, token: str) -> web.Response:
        entry: TandoorConfigEntry | None = self.hass.config_entries.async_get_entry(entry_id)
        expected = entry.data.get(CONF_FEED_TOKEN) if entry is not None and entry.domain == DOMAIN else None
        # The same answer for an unknown entry and a wrong token, compared in constant time.
        if not expected or not secrets.compare_digest(token.encode(), str(expected).encode()):
            return web.Response(status=HTTPStatus.NOT_FOUND)
        if entry.state is not ConfigEntryState.LOADED:
            return web.Response(status=HTTPStatus.SERVICE_UNAVAILABLE, headers={"Retry-After": "300"})
        runtime = entry.runtime_data
        today = dt_util.now().date()
        try:
            raw = await runtime.client.async_meal_plans(
                today - timedelta(days=FEED_DAYS_BACK), today + timedelta(days=FEED_DAYS_AHEAD)
            )
        except TandoorError as err:
            LOGGER.warning("Calendar feed: cannot read Tandoor's meal plan: %s", err)
            return web.Response(status=HTTPStatus.SERVICE_UNAVAILABLE, headers={"Retry-After": "300"})
        times = meal_times(entry)
        meals = sorted((m for m in (to_meal(r, times) for r in raw) if m is not None), key=Meal.sort_key)
        events = [
            (
                to_event(meal, runtime.coordinator),
                runtime.client.recipe_url(meal.recipe_id) if meal.recipe_id is not None else None,
            )
            for meal in meals
        ]
        space = str(runtime.space.get("name") or "").strip()
        body = to_ics(events, f"Meals · {space}" if space else "Meals", f"{entry.entry_id}.tandoor")
        return web.Response(
            body=body.encode(),
            content_type="text/calendar",
            charset="utf-8",
            headers={
                "Content-Disposition": 'inline; filename="meals.ics"',
                "Cache-Control": "private, max-age=300",
                "X-Robots-Tag": "noindex",
            },
        )
