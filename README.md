<!-- Copyright (c) 2026 Cassar & Son Industries L.L.C. SPDX-License-Identifier: GPL-3.0-or-later -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jcassar/ha-tandoor/main/images/logo_wordmark_dark.png">
  <img alt="Tandoor Recipes for Home Assistant" src="https://raw.githubusercontent.com/jcassar/ha-tandoor/main/images/logo_wordmark.png">
</picture>

# What's for dinner, in Home Assistant 🍲

Your recipes, your meal plan and your shopping list live in Tandoor Recipes. This brings them into Home Assistant:
tonight's dinner on the kitchen tablet, the shopping list on your phone's To-do list, and any recipe, from a web
page or from your own intranet, sent to Tandoor by an automation.

Talks straight to your own Tandoor. No cloud, no YAML.

[![Latest release](https://img.shields.io/github/release/jcassar/ha-tandoor.svg)](https://github.com/jcassar/ha-tandoor/releases)
[![Validate](https://github.com/jcassar/ha-tandoor/actions/workflows/validate.yaml/badge.svg)](https://github.com/jcassar/ha-tandoor/actions/workflows/validate.yaml)
[![Tests](https://github.com/jcassar/ha-tandoor/actions/workflows/tests.yaml/badge.svg)](https://github.com/jcassar/ha-tandoor/actions/workflows/tests.yaml)
[![Home Assistant 2026.2 or newer](https://img.shields.io/badge/Home%20Assistant-2026.2%2B-41bdf5.svg)](https://github.com/jcassar/ha-tandoor/blob/main/docs/installation.md)
[![License: GPL-3.0](https://img.shields.io/badge/license-GPL--3.0-blue.svg)](https://github.com/jcassar/ha-tandoor/blob/main/LICENSE)

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jcassar/ha-tandoor/main/images/screenshot_card_dark.png">
    <img width="640" alt="The Recipes to Joomla card in a Home Assistant dashboard: a search box, filters by status (All, Not on Joomla, Changed, On Joomla, Unpublished), and the recipes with their picture, description, times, servings and keywords, three of them ticked, above the Publish now switch and the Push 3 to Joomla button." src="https://raw.githubusercontent.com/jcassar/ha-tandoor/main/images/screenshot_card.png">
  </picture>
</p>
<p align="center"><sub>The recipe card: tick your recipes, push them to your Joomla site. Each one says whether it is
already there, and whether it changed in Tandoor since.</sub></p>

## Sound familiar?

- It's 5 pm and nobody remembers what the meal plan said.
- The shopping list is in Tandoor, but at the store you open the phone's list, and it's not there.
- The family wants the recipes on the family site. Copying them from Tandoor means typing them all again.

## What you get

**🍽️ Today's meals and the next one.** A dashboard card with today's meals and their recipes' pictures, the next
one marked, and any other day a tap away. Tap a meal to open its recipe, ready to cook. Drag a recipe onto a day to
plan it in Tandoor, and a cart shows what is left to buy. Sensors too: the meals planned today, and the next meal (tonight's dinner
until its time has passed, then tomorrow's breakfast), for automations, or to have Home Assistant say it at 5 pm.
[Cards](https://github.com/jcassar/ha-tandoor/blob/main/docs/cards.md) ·
[Devices and entities](https://github.com/jcassar/ha-tandoor/blob/main/docs/entities.md)

<p align="center">
  <img width="640" alt="The meals card: a strip of days with Wednesday 16 chosen, and that day's meals, each with its recipe's picture, meal type, time, description and note: breakfast, already past and dimmed, lunch marked NEXT, and dinner, the last two translated from French." src="https://raw.githubusercontent.com/jcassar/ha-tandoor/main/images/screenshot_meals.png">
</p>

**📖 Tandoor, in a dashboard.** A card that folds into a bar of shortcuts to Tandoor's meal plan, shopping list and
recipe import; unfolded, it searches your recipes and opens one to cook from: ingredients scaled to the servings you
want, struck out as you go, and the steps, numbered. Cook mode puts a recipe over a kitchen tablet's whole screen, a
step at a time in large text, with timers to start with a tap, amounts in cups and grams alike, and the screen kept
on. A recipe in another language comes in yours, translated by your Home Assistant's AI task (French → English),
the original a tap away, and so do the meals planned with it. And a ready-made Recipes dashboard to paste in.
[Cards](https://github.com/jcassar/ha-tandoor/blob/main/docs/cards.md#tandoor)

<p align="center">
  <img width="300" alt="The Tandoor card with Air Fryer Chicken Quarters open: its picture, a French → English translation line with Show the original, its description, times and keywords, a servings stepper at 2 beside the Cook and Shopping list buttons, then the ingredients and the numbered steps." src="https://raw.githubusercontent.com/jcassar/ha-tandoor/main/images/screenshot_tandoor.jpg">
  &nbsp;
  <img width="500" alt="Cook mode on a tablet: Algerian Couscous, step 2 of 6, in large text, with 20 minutes underlined as a timer to start; three timers at the top, each with a dial that empties as it runs." src="https://raw.githubusercontent.com/jcassar/ha-tandoor/main/images/screenshot_cook.png">
</p>
<p align="center"><sub>A recipe in the Tandoor card, and in cook mode on the kitchen tablet.</sub></p>

**🗓️ The meal plan as a calendar, on your phone too.** Every planned meal in Home Assistant's calendar, at its
meal's time (Dinner at 18:30) or all day, any month. Subscribe from your phone or Google Calendar, and the meal plan
stays in sync there, away from home too (through your own address or Home Assistant Cloud).

**🗣️ "What's for dinner?"** Ask your voice assistant (an AI one finds the answer by itself), or Alexa: "Tonight's
dinner is Lasagna, at 6 PM." Meals announced on your speakers before their time, and a reminder on your phone when
nothing is planned for tomorrow. Ready-made blueprints, one click to import.
[Voice](https://github.com/jcassar/ha-tandoor/blob/main/docs/voice.md)

**🛒 The shopping list as a To-do list, and on your phone.** Tick items off from the phone, the watch or a voice
assistant, and Tandoor knows. Add "5 lb potatoes" and Tandoor files it as 5 lb of potatoes. Going to the store?
Send the list to WhatsApp, or as a notification that opens it in the Home Assistant app.
[Actions](https://github.com/jcassar/ha-tandoor/blob/main/docs/actions.md)

<p align="center">
  <img width="420" alt="The shopping list from the meals card: seven items to buy, each with the recipe it comes from, then Send to a phone: a WhatsApp number and a green WhatsApp button, or as a notification to iPhone or iPad." src="{R}screenshot_shopping.jpg">
</p>

**🥫 The pantry as a To-do list.** What is in Tandoor's pantry and when it expires. Add what you bought, and check
off what is used up.
[Devices and entities](https://github.com/jcassar/ha-tandoor/blob/main/docs/entities.md#the-pantry)

**📥 Recipes in, from anywhere.** `tandoor.import_recipe` takes a web page's address, a page's HTML, schema.org
recipe data, or just a name, ingredients and steps. A page with no recipe markup, such as an article on your own
site, is read by its **Ingredients** and **Directions** headings. The picture comes too. A recipe Tandoor already
has is not added twice.
[Actions](https://github.com/jcassar/ha-tandoor/blob/main/docs/actions.md)

**📰 Your recipes on your Joomla site.** With the [Joomla integration](https://github.com/jcassar/ha-joomla), one
script turns a Tandoor recipe into an article: picture, ingredients, numbered directions, and a link back to
Tandoor. The dashboard card above lists your recipes, with their pictures, to tick and push several at once; push
one again and its article is updated, not copied. A ready-made carousel layout shows them on the site. And the
other way: an article with Ingredients and Directions headings into Tandoor.
[Tandoor and Joomla](https://github.com/jcassar/ha-tandoor/blob/main/docs/joomla.md)

<p align="center">
  <img width="640" alt="The Recipes page of a Joomla site: a carousel slide with the picture of Poulet à la crème, its title and description, and the dots of the other recipes." src="https://raw.githubusercontent.com/jcassar/ha-tandoor/main/images/screenshot_carousel.jpg">
</p>
<p align="center"><sub>The same recipes on the Joomla site, in the carousel layout of the
<a href="https://github.com/jcassar/ha-tandoor/blob/main/docs/joomla.md">Joomla guide</a>.</sub></p>

**🧑‍🍳 Plan and shop from automations.** Put a recipe on the meal plan, its ingredients on the shopping list, or
find recipes by name, all from automations, scripts and the voice assistant.

## Safe to try

- **Free and open source.** GPL-3.0 licensed, no account, nothing leaves your network but the shopping lists you
  send to a phone, and the recipes you have translated by a cloud AI task.
- **Your token, your rights.** It uses a Tandoor API token you make, and can do only what that token's user can.
- **Easy to remove.** Delete the integration, and its device and entities go with it. Delete the token in Tandoor.

> **This is not part of the Home Assistant project, and it is not made by the Tandoor Recipes project.** It is a
> community project, not made, endorsed or supported by either, and it comes as-is, without warranty. Tandoor is
> the Tandoor Recipes project's name; it is used only to say which application this works with.

## Get it

You need Home Assistant 2026.2 or newer, and Tandoor Recipes 2.x on your network.

[![Open this repository in the Marketplace of your Home Assistant.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=jcassar&repository=ha-tandoor&category=integration)

1. **Make a token in Tandoor**: your name at the top right → **Settings → API → New**, scope **read write**.
2. **Install** Tandoor Recipes from the Marketplace of your Home Assistant.
3. **Add the integration**: Settings → Devices & services → Add integration → **Tandoor Recipes**. Enter Tandoor's
   address, for example `http://192.168.1.10:8080`, and paste the token.

Done. Your Tandoor space is in Settings → Devices & services → Tandoor Recipes.
[Installation and setup, step by step](https://github.com/jcassar/ha-tandoor/blob/main/docs/installation.md)

## More

- **Something not working?** The [troubleshooting page](https://github.com/jcassar/ha-tandoor/blob/main/docs/troubleshooting.md)
  covers the usual suspects; for the rest, [open an issue](https://github.com/jcassar/ha-tandoor/issues).
- **Documentation:** [cards](https://github.com/jcassar/ha-tandoor/blob/main/docs/cards.md),
  [entities](https://github.com/jcassar/ha-tandoor/blob/main/docs/entities.md),
  [actions](https://github.com/jcassar/ha-tandoor/blob/main/docs/actions.md),
  [voice](https://github.com/jcassar/ha-tandoor/blob/main/docs/voice.md),
  [Tandoor and Joomla](https://github.com/jcassar/ha-tandoor/blob/main/docs/joomla.md),
  [installation](https://github.com/jcassar/ha-tandoor/blob/main/docs/installation.md),
  [troubleshooting](https://github.com/jcassar/ha-tandoor/blob/main/docs/troubleshooting.md).
- **Privacy:** the diagnostics download leaves out the token and the space owner's details.
- **Contributing:** start with the [development guide](https://github.com/jcassar/ha-tandoor/blob/main/docs/development.md).
- **License:** Copyright (C) JP Cassar, Cassar & Son Industries L.L.C. This program is free software: you can
  redistribute it and/or modify it under the terms of the
  [GNU General Public License](https://github.com/jcassar/ha-tandoor/blob/main/LICENSE) as published by the Free
  Software Foundation, either version 3 of the License, or (at your option) any later version. It is distributed
  in the hope that it will be useful, but WITHOUT ANY WARRANTY.
