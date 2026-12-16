<!-- Copyright (c) 2026 Cassar & Son Industries L.L.C. SPDX-License-Identifier: GPL-3.0-or-later -->
# Voice: what's for dinner, and meal announcements

Ask what's for dinner, have meals announced before their time, get a reminder when nothing is planned, and ask
Alexa too. Everything answers from Tandoor's meal plan, at the meal times Tandoor or the integration's options give
([Meal times](entities.md#meal-times)).

## Ask your voice assistant

**An AI voice assistant** (Google AI, OpenAI, Anthropic, Ollama ..., with control of Home Assistant through
**Assist**) needs nothing more: the integration gives it a tool, *TandoorWhatsFor*, and it uses it for any
question about meals. "What's for dinner?", "What are we eating Saturday?", "Did we have chicken yesterday?"

**Home Assistant's own assistant** matches sentences. Import this blueprint and make an automation from it (no
settings):

[![Import the blueprint into Home Assistant](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fjcassar%2Fha-tandoor%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fjcassar%2Ftandoor_whats_for.yaml)

It understands "What's for dinner?", "What's for lunch tomorrow?", "What's for breakfast on Saturday?", "What are we
having tonight?", "What's on the menu tomorrow?" and "What's the next meal?". With an AI assistant set to
**Prefer handling commands locally**, these sentences answer first, without asking the AI.

The answers:

| You ask | It says |
|---|---|
| What's for dinner? | Tonight's dinner is Pork steak and Green beans, at 6 PM. |
| What's for breakfast tomorrow? | Tomorrow's breakfast is Pancakes, at 6:30 AM. |
| What's on the menu Saturday? | Saturday: breakfast at 6:30 AM, Waffles; dinner at 6 PM, Shrimp scampi. |
| What's the next meal? | Next is dinner tonight at 6 PM: Pork steak and Green beans. |
| What's for lunch? | Nothing is planned for lunch today. |

## Meals announced before their time

[![Import the blueprint into Home Assistant](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fjcassar%2Fha-tandoor%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fjcassar%2Ftandoor_announce_meals.yaml)

"Dinner in 15 minutes: Pork steak and Green beans." Choose:

- **When**: at the meal's time, or 5 minutes to 2 hours before.
- **Meals to announce**: Dinner only, for example; empty for every meal.
- **Voice satellites**: announced with their chime, in their voice assistant's voice.
- **Speakers** and a **text-to-speech engine**: any other speaker.
- **Amazon Echo devices**: with the [Alexa Media Player](https://github.com/alandtse/alexa_media_player)
  integration (HACS).
- **Message**: your own words, with `{meal}`, `{dishes}` and `{minutes}`.

Only meals with a time are announced; all-day meals are not. Several dishes of the same meal are said together.

## Nothing planned tomorrow

[![Import the blueprint into Home Assistant](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fjcassar%2Fha-tandoor%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fjcassar%2Ftandoor_nothing_planned.yaml)

At the time you choose (7 PM by default), if tomorrow has nothing planned (or nothing for the meal you choose), a
notification goes to the phones you pick, and a tap opens Tandoor's meal plan.

## Alexa

Alexa reaches Home Assistant through **Home Assistant Cloud** (or the Alexa smart home skill), which runs scripts
but cannot read the meal plan by itself. So each question is a script:

[![Import the blueprint into Home Assistant](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fjcassar%2Fha-tandoor%2Fblob%2Fmain%2Fblueprints%2Fscript%2Fjcassar%2Ftandoor_alexa_whats_for.yaml)

1. Make a script from the blueprint for each question: **Question** `dinner` for "What's for dinner",
   `breakfast tomorrow` for "What's for breakfast tomorrow", and so on.
2. Expose it to Alexa: Settings → Voice assistants → **Expose** → the script → Amazon Alexa.
3. In the Alexa app: **Routines** → **+** → *When this happens*: **Voice**, "what's for dinner"; *Add action*:
   **Smart Home** → the script.

For the Echo to say the answer, set up [Alexa Media Player](https://github.com/alandtse/alexa_media_player)
(HACS): it lets Home Assistant speak on your Echos, and tells which Echo heard you, so that one answers. Until
then, or as well, the script can answer on voice satellites.

## In your own automations

The action `tandoor.whats_for` answers any of these questions, for your own scripts and automations:

```yaml
action: tandoor.whats_for
data:
  question: dinner tomorrow   # empty: the next meal
response_variable: answer
# answer.speech: "Tomorrow's dinner is Tacos, at 6 PM."
# answer.meals: the meals, with their names, times, notes and recipe links
```

[← Back to the README](../README.md)
