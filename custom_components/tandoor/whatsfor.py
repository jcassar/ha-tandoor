"""What's for dinner: the meal plan, said in a sentence, for a question in plain words.

The question is the part after "what's for": "dinner", "tonight", "lunch tomorrow", "tomorrow's breakfast",
"breakfast on Saturday", "yesterday", or nothing at all (the next meal). parse() reads the day and the meal type
from it (the space's own meal types, by name; "supper" and "tonight" find Dinner); answer() reads the meal plan
and says it: "Tonight's dinner is Lasagna, at 6 PM."

The action tandoor.whats_for (services.py), the voice intent TandoorWhatsFor (intent.py) and the blueprints
(blueprints/) all answer through here.

Copyright (c) 2026 Cassar & Son Industries L.L.C.
SPDX-License-Identifier: GPL-3.0-or-later
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
import re
from typing import Any

from homeassistant.util import dt as dt_util

from .api import TandoorClient
from .coordinator import Meal, TandoorConfigEntry, meal_times, to_meal

WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
EVENING_MEALS = ("dinner", "supper", "evening meal", "tea")
# Words that name a meal type by another name: the meal type whose name is one of the values.
ALIASES = {"supper": EVENING_MEALS, "dinner": EVENING_MEALS, "tea": EVENING_MEALS, "brunch": ("brunch", "lunch")}
EVENING = time(16, 0)  # a meal at or after this time, today, is tonight's


@dataclass
class Question:
    """What was asked: a day (None: the next meal), a meal type (None: every meal of the day)."""

    day: date | None
    meal_type: dict[str, Any] | None
    tonight: bool = False


def _words(text: str) -> str:
    """Lower case, the possessive and punctuation gone: "Tomorrow's breakfast?" -> "tomorrow breakfast"."""
    text = text.casefold().replace("’", "'")
    text = re.sub(r"'s\b", "", text)
    return " " + re.sub(r"[^\w\s]", " ", text).strip() + " "


def _has(words: str, word: str) -> bool:
    return f" {word} " in words or f" {word}s " in words


def parse(text: str | None, types: list[dict[str, Any]], today: date) -> Question:
    """The day and the meal type a question names."""
    words = _words(text or "")
    day: date | None = None
    tonight = _has(words, "tonight")
    if tonight or _has(words, "today"):
        day = today
    elif _has(words, "tomorrow"):
        day = today + timedelta(days=1)
    elif _has(words, "yesterday"):
        day = today - timedelta(days=1)
    else:
        for index, name in enumerate(WEEKDAYS):
            if _has(words, name):
                ahead = (index - today.weekday()) % 7
                # "last Monday" is behind; otherwise the next one (today, when today is that day).
                day = today - timedelta(days=(7 - ahead) % 7 or 7) if _has(words, "last") else today + timedelta(days=ahead)
                break
    named = [t for t in types if t.get("name")]
    meal_type = next((t for t in named if _has(words, _words(str(t["name"])).strip())), None)
    if meal_type is None:
        for word, names in ALIASES.items():
            if _has(words, word):
                meal_type = next((t for t in named if _words(str(t["name"])).strip() in names), None)
                if meal_type:
                    break
    if meal_type is None and tonight:
        meal_type = next((t for t in named if _words(str(t["name"])).strip() in EVENING_MEALS), None)
    if meal_type is not None and day is None:
        day = today  # "what's for dinner": today's
    return Question(day=day, meal_type=meal_type, tonight=tonight)


def _clock(value: time) -> str:
    """6 PM, 6:30 AM: as said aloud."""
    hour = value.hour % 12 or 12
    suffix = "AM" if value.hour < 12 else "PM"
    return f"{hour} {suffix}" if value.minute == 0 else f"{hour}:{value.minute:02d} {suffix}"


def _join(names: list[str]) -> str:
    if len(names) < 3:
        return " and ".join(names)
    return ", ".join(names[:-1]) + ", and " + names[-1]


def _when(day: date, today: date, meal: str | None, meal_time: time | None) -> tuple[str, str]:
    """(possessive, adverb) for a day: ("Tonight's", "tonight"), ("Saturday's", "on Saturday")."""
    if day == today:
        evening = (meal or "").casefold() in EVENING_MEALS or (meal_time is not None and meal_time >= EVENING)
        return ("Tonight's", "tonight") if evening and meal else ("Today's", "today")
    if day == today + timedelta(days=1):
        return "Tomorrow's", "tomorrow"
    if day == today - timedelta(days=1):
        return "Yesterday's", "yesterday"
    name = WEEKDAYS[day.weekday()].capitalize()
    if abs((day - today).days) >= 7:
        name = f"{name} {day.strftime('%B')} {day.day}"
    return f"{name}'s", f"on {name}"


def _dishes(meals: list[Meal]) -> str:
    seen: list[str] = []
    for meal in meals:
        if meal.name not in seen:
            seen.append(meal.name)
    return _join(seen)


def say(question: Question, meals: list[Meal], today: date, now: datetime) -> str:
    """The answer, for the meals of the day asked (or, without a day, the meals still to come)."""
    if question.day is None:
        meal = next_meal(meals, now)
        if meal is None:
            return "Nothing is planned in the next two weeks."
        same = [m for m in meals if m.start <= meal.start <= m.end and m.meal_type == meal.meal_type]
        _, adverb = _when(meal.start, today, meal.meal_type, meal.meal_time)
        at = f" at {_clock(meal.meal_time)}" if meal.meal_time else ""
        return f"Next is {meal.meal_type.lower() or 'a meal'} {adverb}{at}: {_dishes(same)}."
    day = question.day
    of_day = [m for m in meals if m.start <= day <= m.end]
    past = day < today
    if question.meal_type is not None:
        name = str(question.meal_type["name"])
        chosen = [m for m in of_day if m.meal_type.casefold() == name.casefold()]
        meal_time = next((m.meal_time for m in chosen if m.meal_time), None)
        possessive, adverb = _when(day, today, name, meal_time)
        if not chosen:
            return f"Nothing {'was' if past else 'is'} planned for {name.lower()} {adverb}."
        at = f", at {_clock(meal_time)}" if meal_time and not past else ""
        return f"{possessive} {name.lower()} {'was' if past else 'is'} {_dishes(chosen)}{at}."
    possessive, adverb = _when(day, today, None, None)
    if not of_day:
        return f"Nothing {'was' if past else 'is'} planned {adverb}."
    parts: list[str] = []
    for meal_type in dict.fromkeys(m.meal_type for m in of_day):
        group = [m for m in of_day if m.meal_type == meal_type]
        meal_time = next((m.meal_time for m in group if m.meal_time), None)
        at = f" at {_clock(meal_time)}" if meal_time and not past else ""
        parts.append(f"{(meal_type or 'a meal').lower()}{at}, {_dishes(group)}")
    head = adverb.capitalize() if adverb.startswith(("today", "tomorrow", "yesterday")) else adverb[3:]
    return f"{head}: " + "; ".join(parts) + "."


def next_meal(meals: list[Meal], now: datetime) -> Meal | None:
    """The next meal from now: today's still to come (by its time, when it has one), else a later day's."""
    today = now.date()
    for meal in meals:
        if meal.end < today:
            continue
        if meal.start <= today <= meal.end and meal.meal_time is not None and meal.meal_time < now.time():
            continue
        return meal
    return None


async def answer(entry: TandoorConfigEntry, text: str | None) -> dict[str, Any]:
    """The question answered: {speech, day, meal_type, meals, meal_plan_url}."""
    client: TandoorClient = entry.runtime_data.client
    now = dt_util.now()
    today = now.date()
    types = await client.async_meal_types()
    times = meal_times(entry)
    timed = [{**t, "time": t.get("time") or times.get(str(t.get("id")))} for t in types]
    question = parse(text, timed, today)
    first, last = (question.day, question.day) if question.day else (today, today + timedelta(days=14))
    raw = await client.async_meal_plans(first, last)
    meals = sorted((m for m in (to_meal(r, times) for r in raw) if m is not None), key=Meal.sort_key)
    speech = say(question, meals, today, now)
    if question.day is not None:
        meals = [m for m in meals if m.start <= question.day <= m.end]
        if question.meal_type is not None:
            meals = [m for m in meals if m.meal_type.casefold() == str(question.meal_type["name"]).casefold()]
    else:
        meal = next_meal(meals, now)
        meals = [m for m in meals if meal and m.start <= meal.start <= m.end and m.meal_type == meal.meal_type]
    return {
        "speech": speech,
        "day": question.day.isoformat() if question.day else None,
        "meal_type": question.meal_type.get("name") if question.meal_type else None,
        "meals": [m.as_dict(client) for m in meals],
        "meal_plan_url": client.meal_plan_url,
    }
