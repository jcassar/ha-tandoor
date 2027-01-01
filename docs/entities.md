<!-- Copyright (c) 2026 Cassar & Son Industries L.L.C. SPDX-License-Identifier: GPL-3.0-or-later -->
# Devices and entities

Each Tandoor space is one device (a service), with these entities. They are read once a minute.

| Entity | State | Attributes |
|---|---|---|
| **Recipes** (sensor) | How many recipes the space has | |
| **Meals today** (sensor) | How many meals are planned today | `meals`: each with `id`, `name`, `date`, `meal_type`, `time` (the meal type's), `recipe_id`, `recipe`, `servings`, `note`, `url` |
| **Next meal** (sensor) | The next meal's name: the meal's title, else its recipe's name | The same fields as one meal above |
| **Shopping list** (sensor) | How many items are still to buy | `items`: up to 50, as "5 lb potatoes" |
| **Shopping list** (To-do list) | How many items are still to buy | |
| **Pantry** (To-do list, Tandoor 2.6 or newer) | How many entries the pantry has | |
| **Meal plan** (calendar) | On during a meal | The meal going on, or the next one |

## The next meal

Today's meals are over once their meal type's time has passed. A meal with no time (a meal type without one) is
over once a later meal of the day has passed: Lunch, with no time, is over once Dinner's 18:30 has gone. Then the
next meal is the first of the following days, up to two weeks ahead.

## The shopping list

The To-do list shows what is still to buy, then what was checked off recently (Tandoor keeps those for a few days).

- **Add** an item as you would write it: "5 lb potatoes", "milk". Tandoor's own parser splits it into amount,
  unit and food; what it can't read becomes the food's name.
- **Check off** or uncheck an item: Tandoor's shopping list follows.
- **Rename** an item: it is read again the same way.
- **Remove** an item: it is deleted in Tandoor.

The item's description is the recipe it was added for.

## The pantry

The To-do list shows what is in Tandoor's pantry, what expires first on top. An item's due date is its expiry date,
and its description is its location and note.

- **Add** an item as you would write it: "500 g lentils". Without an amount it is 1, and without a unit it is
  counted in pieces, because Tandoor takes no pantry entry without a unit. It goes into the first location made in
  Tandoor; move it to another one there. Tandoor needs at least one location.
- **Check off** an item when it is used up: its amount becomes 0 in Tandoor, which keeps its history, and it leaves
  the list.
- **Rename** an item to change its amount, unit or food, or change its due date.
- **Remove** an item: it is deleted in Tandoor, with its history.

## The meal plan calendar

A meal whose meal type has a time is an event at that time, an hour long. The others, and meals over several days,
are all-day events. The event's title is "Dinner: Lasagna", and its description has the note, the servings and the
recipe's link. The calendar reads Tandoor for whatever month you look at.

### Meal times

A meal type takes its time from Tandoor's meal types, if it has one there. For those without, give them one in
Home Assistant: Settings → Devices & services → **Tandoor Recipes** → **Configure**. The form lists the meal types
that have no time in Tandoor, with a suggestion by name (Breakfast 7:30, Lunch 12:00, Dinner 18:30); leave one
empty and its meals stay all-day events. **Meal length** sets how long a meal lasts in the calendar (an hour by
default).

The calendar, the phone calendar feed, the meals card and the sensors (the next meal) all use these times.

### On your phone

The meal plan is also a calendar feed your phone's calendar, or Google Calendar, subscribes to: see
[Add to my calendar](cards.md#add-to-my-calendar).

[← Back to the README](../README.md)
