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

```yaml
type: custom:tandoor-meals-card
title: Meals        # optional: "Today's meals" on today, "Meals" on the other days otherwise
space: Home         # optional: with more than one Tandoor space, its title or config entry ID
```

The card reads three weeks of the meal plan at a time (one back, two ahead), and again every 10 minutes and on the
reload button. It needs nothing else: no entity, no helper.

## Recipes to Joomla

The recipe picker, to push recipes to a Joomla site: see [Tandoor and Joomla](joomla.md#choose-recipes-on-a-dashboard).
