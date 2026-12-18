<!-- Copyright (c) 2026 Cassar & Son Industries L.L.C. SPDX-License-Identifier: GPL-3.0-or-later -->
# Dashboard cards

The integration brings its cards with it: no resource to add, no other download. After installing or updating it,
restart Home Assistant and reload the page. Then edit a dashboard → **Add card** → search for **Tandoor**.

Every card is set up in Home Assistant's visual editor: the card picker shows a preview, and the card's settings
(its title, the Tandoor space, the translation, and each card's own) are a form, with no YAML to write. The YAML
below does the same, for those who prefer it.

<p align="center">
  <img width="560" alt="The Recipes to Joomla card's visual editor: Title, Script run for each recipe (Tandoor recipe to Joomla), Tandoor space, Joomla category ID 10 and List height 520 px, each with its help line." src="https://raw.githubusercontent.com/jcassar/ha-tandoor/main/images/screenshot_editor.png">
</p>

For the dashboard itself, the Tandoor icon is there for the sidebar: Settings → Dashboards → the dashboard → Icon
`tandoor:logo`. It works in any icon field.

## Today's meals

<p align="center">
  <img width="640" alt="The meals card: the day strip from Sunday 13 to Saturday 19 with Wednesday 16 chosen, and today's breakfast (Apricot Jam, past and dimmed), lunch (Chicken and mushroom quiche, marked NEXT) and dinner (Creamy Chicken), both translated from French with a small translate mark, each with its picture, meal type, time, description, times, servings, keywords and note." src="https://raw.githubusercontent.com/jcassar/ha-tandoor/main/images/screenshot_meals.png">
</p>

What is planned today, with the recipes' pictures: each meal with its meal type and time, the recipe's name,
description, times and servings, and the meal's note. Today's next meal is marked **NEXT**, and the meals already
past are dimmed. A tap on a meal opens its recipe the way the [Tandoor card](#tandoor) shows it, over the page and
for the meal's servings: the servings to change, **Cook**, **Shopping list**, and a link to Tandoor. × , Escape or a
tap beside it closes it. (It needs the Tandoor card's script, which the integration loads with the others; without
it, the meal opens in Tandoor.)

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
yourself. It uses Home Assistant's address from outside, so it works away from home: the external URL set in
Settings → System → Network when there is one (your own domain), otherwise Home Assistant Cloud's; without an address
outside, it works only at home. If it gets out, make a new one: **Configure** → **New calendar feed address**. The
old one stops working, and you subscribe again with the new one.

### The shopping list

When the shopping list has something left to buy, a cart shows in the card's header with how many items. A tap
lists them, with the recipe each comes from; **Open the list** goes to its To-do list (Settings → the Tandoor
shopping list), where they are checked off, here or in the Home Assistant app on a phone.

<p align="center">
  <img width="520" alt="The shopping list from the meals card: seven items to buy, each with the recipe it comes from, then Send to a phone: a WhatsApp number and a green WhatsApp button, or as a notification to iPhone or iPad, and Sent to WhatsApp." src="https://raw.githubusercontent.com/jcassar/ha-tandoor/main/images/screenshot_shopping.jpg">
</p>

**Send to a phone** sends what is still to buy (`tandoor.send_shopping_list`). When the WhatsApp integration is
installed, WhatsApp comes first: give the number (with its country code) or the group once, the device remembers
it; the message links to the list at Home Assistant's outside address. Each phone with the Home Assistant app is a
button too, for a notification that opens the list in the app, at home or away; it is the way when WhatsApp is not
installed. Either way the list is also put in Home Assistant's notifications. The card's options can set them:

```yaml
type: custom:tandoor-meals-card
whatsapp: "15125550123"        # the number WhatsApp sends to, until one is typed
send_to:                       # instead of the phones found
  - to: notify.mobile_app_iphone
    name: My iPhone
```

```yaml
type: custom:tandoor-meals-card
title: Meals        # optional: "Today's meals" on today, "Meals" on the other days otherwise
space: Home         # optional: with more than one Tandoor space, its title or config entry ID
```

The card reads three weeks of the meal plan at a time (one back, two ahead), with the meal types and the shopping
list, and again every 10 minutes and on the reload button. It needs nothing else: no entity, no helper. Planning
needs a Home Assistant user allowed to call actions (an administrator, or a user without the read-only limit).

## Tandoor

<p align="center">
  <img width="640" alt="The Tandoor card with Air Fryer Chicken Quarters open: its picture, a French → English translation line with Show the original, its description, times and keywords, a servings stepper at 2 beside the Cook and Shopping list buttons, then the ingredients and the numbered steps." src="https://raw.githubusercontent.com/jcassar/ha-tandoor/main/images/screenshot_tandoor.jpg">
</p>

Tandoor itself, in a dashboard. Folded, it is a bar: the space and how many recipes it has, and shortcuts to
Tandoor's **meal plan**, **shopping list**, **recipe import** and **search** (on a phone, the first two). A tap on
the bar unfolds it, and the card remembers, on that device, whether you left it open.

Unfolded, it searches your recipes by name, keyword or description, accents and case set aside; with nothing
typed, it shows the ones most recently added. A tap on a recipe opens it right in the card:

- its picture, preparation and waiting times, rating, keywords, and a link to the page it was imported from;
- the **servings**: − and + scale every amount (500 g for 6 becomes 250 g for 3), in kitchen fractions (1½, ⅓);
- the **ingredients**: tap one to strike it out once it is in the bowl;
- the **steps**, numbered, with their times, and their own ingredients beside them when a recipe spreads its
  ingredients over several steps;
- **Cook** opens [cook mode](#cook-mode);
- **Shopping list** puts its ingredients on Tandoor's shopping list, for the servings shown;
- **Tandoor** opens the recipe in Tandoor, to edit it.

A recipe of the list drags onto the meals card, like one from the Recipes to Joomla card, to plan it.

```yaml
type: custom:tandoor-card
title: Tandoor        # optional
folded: true          # optional: false to start unfolded
space: Home           # optional: the space's name, when there are several
translate: true       # optional: false to translate only when asked
ai_task: ai_task.google_ai_task   # optional: the AI task that translates
```

### A recipe in another language

A recipe written in another language than yours (your Home Assistant profile's) says so above its title, French →
English, and comes in your language: its name, description, keywords, ingredients and steps, translated by an AI
task of Home Assistant (Settings → AI tasks; Google, OpenAI, Ollama…). Amounts, times and servings stay as they
are, so the servings and cook mode work the same; cook mode reads the recipe as shown. **Show the original** goes
back to the recipe as written, and back again.

A recipe is translated once: Home Assistant keeps the translation, through restarts, until the recipe changes
in Tandoor (the last 50 recipes translated are kept; deleting the integration deletes them). The language is told from the recipe's own words, for English, French, Spanish, Italian,
German, Portuguese and Dutch; a recipe too short to tell is shown as written. Without an AI task that generates
data, the recipe says it could not be translated and is shown as written.

The recipe's texts go to the AI task you set up, so to its service when it is a cloud one. With `translate: false`,
a recipe in another language waits for a tap on **Translate**.

The meals card does the same for its meals: a meal of a recipe in another language shows its name, description and
keywords in yours, with a small translate mark (Translated from French), and opens translated. A meal with its own
title in Tandoor keeps that title. It takes the same `translate` and `ai_task` options; with `translate: false`,
its meals show as written. The Tandoor card's code does the translating, so it must be loaded too, as it is when
the integration is set up.

### Cook mode

<p align="center">
  <img width="640" alt="Cook mode on a tablet: the recipe's picture and name, Algerian Couscous, step 2 of 6, at the top; step 2 in large text, with 20 minutes underlined as a timer to start; three timers, each with a dial that empties as it runs: 13:22 for step 2 and 2:37 for the rice running, 6:05 for the oven paused; Back and Next buttons at the bottom." src="https://raw.githubusercontent.com/jcassar/ha-tandoor/main/images/screenshot_cook.png">
</p>

For the kitchen tablet: the recipe over the whole screen, a step at a time, in text you can read from the stove, with
the recipe's picture at the top.

- **Get ready** first: the times, the servings, and the ingredients for those servings, to tick off as you take
  them out (the same ones are struck out back in the card).
- **Both systems**: an amount in grams, millilitres, ounces, pounds, cups, pints… has the other system's after it
  ("¼ cup ≈ 60 ml", "500 g ≈ 1.1 lb"), and an oven temperature in a step its other scale ("400 degrees F (205 °C)").
  Teaspoons and tablespoons stay as they are.
- Then **one step at a time**: its own ingredients, then its text. **Next** and **Back**, a swipe, or the arrow
  keys and the space bar move from step to step; the bar at the top shows how far along you are.
- **Timers**: a time written in a step ("simmer for 20 minutes", "bake 25-30 min", "1 1/2 hours") is underlined:
  tap it to start a timer (a range starts its shorter end, to check first). A step with a time of its own in Tandoor
  has a **Start a timer** button. Several timers can run at once; they stay at the top from step to step, pause and
  cancel there. Each has a dial that empties as the time runs out; it beats in the last ten seconds, and when one is done it turns red, beeps and vibrates until you tap it, for up to two minutes.
- **A↑ A↓** make the text bigger or smaller; the device remembers.
- **The screen stays on** while cooking, where the browser allows it: the phone icon at the top is blue when it does.
  Browsers allow it only over HTTPS: through Home Assistant Cloud or your own HTTPS address, not
  `http://homeassistant.local:8123`. On a tablet that opens Home Assistant at home over plain HTTP, set its own
  screen timeout longer, or use the Companion app's own keep-screen-on setting where it has one.
- On a tablet the cook view asks for the whole screen; **×** (or Escape) leaves it, after asking if a timer is still
  running.

## A ready-made Recipes dashboard

All of it on one page, the way it is meant to be used: today's meals, with the shopping list and the coming week
beside them (below them on a narrower screen), then Tandoor and the Joomla card. Settings → Dashboards → **Add dashboard** → **New dashboard from scratch**,
name it Recipes with the icon `tandoor:logo`, open it, then ⋮ → **Edit dashboard** → ⋮ → **Raw configuration
editor**, and paste:

```yaml
title: Recipes
views:
  - title: Recipes
    path: recipes
    icon: tandoor:logo
    type: sections
    max_columns: 4
    header:
      card:
        type: markdown
        text_only: true
        content: >-
          <center><img src="/tandoor/logo.png" width="72" /><h1>Recipes</h1>
          {% set h = now().hour %}{{ 'Good morning' if h < 12 else 'Good afternoon' if h < 18 else 'Good evening' }}
          👋 — {{ now().strftime('%A, %B %-d') }}

          *What's cooking today? Drag a recipe onto a day to plan it.* 🍽️</center>
    sections:
      - type: grid
        column_span: 2
        cards:
          - type: custom:tandoor-meals-card
            grid_options:
              columns: full
      - type: grid
        column_span: 2
        cards:
          - type: heading
            heading: Shopping
            icon: mdi:cart
          - type: todo-list
            entity: todo.tandoor_home_shopping_list
          - type: heading
            heading: This week
            icon: mdi:calendar-week
          - type: calendar
            initial_view: listWeek
            entities:
              - calendar.tandoor_home_meal_plan
      - type: grid
        column_span: 4
        cards:
          - type: custom:tandoor-card
            grid_options:
              columns: full
      # With the Joomla integration and the script of the Joomla guide; leave this section out otherwise.
      - type: grid
        column_span: 4
        cards:
          - type: custom:tandoor-recipes-card
            title: Recipes to Joomla
            script: script.tandoor_recipe_to_joomla
            grid_options:
              columns: full
```

The shopping list and the meal plan are named after your space: `todo.tandoor_home_shopping_list` and
`calendar.tandoor_home_meal_plan` for a space called Home. Settings → Devices & services → Tandoor recipes → the space's
entities has yours; change the two lines to match.

## Recipes to Joomla

The recipe picker, to push recipes to a Joomla site: see [Tandoor and Joomla](joomla.md#choose-recipes-on-a-dashboard).
