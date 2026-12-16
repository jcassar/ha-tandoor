<!-- Copyright (c) 2026 Cassar & Son Industries L.L.C. SPDX-License-Identifier: GPL-3.0-or-later -->
# Dashboard cards

The integration brings its cards with it: no resource to add, no other download. After installing or updating it,
restart Home Assistant and reload the page. Then edit a dashboard → **Add card** → search for **Tandoor**.

For the dashboard itself, the Tandoor icon is there for the sidebar: Settings → Dashboards → the dashboard → Icon
`tandoor:logo`. It works in any icon field.

## Today's meals

<p align="center">
  <img width="640" alt="The meals card: the day strip from Sunday 13 to Saturday 19 with Wednesday 16 chosen, and today's breakfast (Apricot Jam, past and dimmed), lunch (Quiche au poulet et champignons, marked NEXT) and dinner (Poulet à la crème), each with its picture, meal type, time, description, times, servings, keywords and note." src="https://raw.githubusercontent.com/jcassar/ha-tandoor/main/images/screenshot_meals.png">
</p>

What is planned today, with the recipes' pictures: each meal with its meal type and time, the recipe's name,
description, times and servings, and the meal's note. Today's next meal is marked **NEXT**, and the meals already
past are dimmed. A tap on a meal opens its recipe in Tandoor.

Any other day is a tap away: the strip of days (a dot marks the days with meals), the arrows, and **Today** to come
back. A meal planned over several days shows on each of them, with "until" or "since". A day with nothing planned
says so, with a button to Tandoor's meal plan.

On a phone, the card fits itself: the strip does the arrows' job, and the date is said once, shorter.

### Plan a meal

Drag a recipe from the **Recipes to Joomla** card onto a day of the strip, or onto the day shown: while you drag,
the days light up to show where it can go. Or press **+** (on a phone, where nothing drags) and search for a recipe
by its name or keywords. A short form then asks:

- the **day** (the one you dropped it on; the arrows move it),
- the **meal**: Breakfast, Lunch, Dinner, or your own meal types, with their times; on today, the next one still
  ahead is chosen for you, on another day Dinner,
- the **servings** (the recipe's own to start with),
- a **note**, if you want one,
- whether its **ingredients go on the shopping list**.

**Plan it** adds it to Tandoor's meal plan, the same as the `tandoor.add_to_meal_plan` action, and the card shows
that day with the new meal. The sensors and the shopping list follow at their next update.

### Add to my calendar

The calendar button in the card's header gives the meal plan as a calendar feed: your phone's calendar subscribes
to it and keeps it up to date, every meal at its time ([Meal times](entities.md#meal-times)), with its note,
servings and the recipe's link.

- **Subscribe on this device**: on an iPhone, iPad, Mac or with Outlook, the calendar app opens and asks to
  subscribe.
- **Google Calendar**: opens Google Calendar to add it, for Android phones and the web. Google reads the feed from
  its own servers, so Home Assistant must be reachable from the internet (Home Assistant Cloud, or your own external
  URL).
- **Copy**: the address, for any other calendar app (look for "subscribe" or "add calendar from URL").

The feed covers 30 days back and 90 ahead. Calendar apps check it on their own schedule: about every hour on an
iPhone (Settings → Calendar → Accounts → Fetch), every few hours with Google Calendar.

The address is secret, and works without signing in, as calendar apps cannot sign in to Home Assistant: keep it to
yourself. It goes through Home Assistant Cloud when you have it, so it works away from home; without an address
outside, it works only at home. If it gets out, make a new one: **Configure** → **New calendar feed address**. The
old one stops working, and you subscribe again with the new one.

### The shopping list

When the shopping list has something left to buy, a cart shows in the card's header with how many items. A tap
lists them, with the recipe each comes from; **Open the list** goes to its To-do list (Settings → the Tandoor
shopping list), where they are checked off, here or in the Home Assistant app on a phone.

```yaml
type: custom:tandoor-meals-card
title: Meals        # optional: "Today's meals" on today, "Meals" on the other days otherwise
space: Home         # optional: with more than one Tandoor space, its title or config entry ID
```

The card reads three weeks of the meal plan at a time (one back, two ahead), with the meal types and the shopping
list, and again every 10 minutes and on the reload button. It needs nothing else: no entity, no helper. Planning
needs a Home Assistant user allowed to call actions (an administrator, or a user without the read-only limit).

## Recipes to Joomla

The recipe picker, to push recipes to a Joomla site: see [Tandoor and Joomla](joomla.md#choose-recipes-on-a-dashboard).
