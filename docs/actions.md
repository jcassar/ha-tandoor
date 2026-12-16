<!-- Copyright (c) 2026 Cassar & Son Industries L.L.C. SPDX-License-Identifier: GPL-3.0-or-later -->
# Actions

Every action takes `config_entry_id` when more than one Tandoor space is set up.

| Action | What it does | Returns |
|---|---|---|
| `tandoor.import_recipe` | Adds a recipe (below) | `recipe_id`, `name`, `url`, `created`, `duplicate`, `method`, `steps`, `ingredients`, `image` |
| `tandoor.add_to_meal_plan` | Plans a recipe (`recipe_id`) or a titled meal (`title`) on `date` (today when left out), optionally to `to_date`, as `meal_type` (a name such as Dinner, or an ID; Tandoor's first meal type when left out), with `servings` (the recipe's own when left out) and a `note`. `add_to_shopping_list: true` puts the recipe's ingredients on the shopping list too. | The new meal |
| `tandoor.add_to_shopping_list` | Puts a recipe's ingredients (`recipe_id`, for `servings`) and/or `items` ("5 lb potatoes") on the shopping list | `items_added` |
| `tandoor.send_shopping_list` | Sends what is still to buy to a phone, `to`: a notify entity (`notify.iphone`), a notify action (`notify.mobile_app_iphone`; a tap on the notification opens the shopping list in the Home Assistant app, at home or away), or `whatsapp.send_message` with the number or group in `target` (the WhatsApp integration). A notify entity or WhatsApp gets a link to the list at Home Assistant's outside address. The list is also put in Home Assistant's notifications (`notification: false` leaves it out). `title` is "Shopping list" when left out. | `items`, `sent_to` |
| `tandoor.get_recipe` | Reads one recipe, by `recipe_id` or `name` (the exact name, else the first found); `include_image` (on) puts its picture at the top of the HTML | `recipe_id`, `name`, `description`, `url`, `source_url`, `image_url`, `servings`, `servings_text`, `working_time`, `waiting_time`, `keywords`, `ingredients` (lines), `steps` (text), and `html`: the whole recipe as an article ([to Joomla](joomla.md)) |
| `tandoor.whats_for` | Says what is planned, for a `question` as said after "what's for": `dinner`, `tonight`, `lunch tomorrow`, `breakfast on Saturday`, `yesterday`; the next meal when left out ([Voice](voice.md)) | `speech` ("Tonight's dinner is Lasagna, at 6 PM."), `day`, `meal_type`, `meals`, `meal_plan_url` |
| `tandoor.get_recipes` | Finds recipes: `query` (every recipe when left out), `limit` (10) | `recipes`: `id`, `name`, `description`, `url`, `keywords`, `rating`, `last_cooked`, `working_time`, `waiting_time` |

## Importing a recipe

Give one of:

| Field | Read by |
|---|---|
| `url` | Tandoor, which opens the page and reads its recipe markup, as its own import page does |
| `html` | Tandoor first. When it finds no ingredients (a page without schema.org markup, such as a Joomla article), the integration reads the page itself: the list or lines under an **Ingredients** heading, and the steps under **Directions** (or Instructions, Method, Preparation, Steps). Text before them is the description; "Serves 4", "Prep time: 20 min" and "Cook time: 1 h" are picked up too. |
| `json` | Tandoor: a schema.org Recipe object |
| `name`, `ingredients`, `steps` | The integration writes them as a schema.org Recipe, and Tandoor reads it |

In every case Tandoor itself splits "2 cups flour, sifted" into amount, unit, food and note.

The other fields:

- `name` replaces the name found; `description` and `servings` fill in what is missing.
- `image_url`: a picture Tandoor downloads for the recipe; else the one found in the page.
- `source_url`: where the recipe comes from, kept on the recipe; also the base for the HTML's own pictures.
- `keywords`: added to the recipe, with those found.
- `skip_duplicates` (on): when Tandoor says it already has the recipe, nothing is added, and the existing recipe
  is returned with `created: false`.

An empty `url`, `image_url` or `source_url` (from a template) counts as none.

## Examples

A recipe from a web page, then on the meal plan for Sunday's dinner:

```yaml
actions:
  - action: tandoor.import_recipe
    data:
      url: "https://www.example.com/best-lasagna"
    response_variable: recipe
  - action: tandoor.add_to_meal_plan
    data:
      recipe_id: "{{ recipe.recipe_id }}"
      date: "{{ (now() + timedelta(days=(6 - now().weekday()) % 7)).date() }}"
      meal_type: Dinner
      add_to_shopping_list: true
```

Tonight's dinner, said in the kitchen at 5 pm:

```yaml
triggers:
  - trigger: time
    at: "17:00:00"
actions:
  - action: tts.speak
    target:
      entity_id: tts.home_assistant_cloud
    data:
      media_player_entity_id: media_player.kitchen
      message: "Tonight: {{ states('sensor.tandoor_home_next_meal') }}."
```

[← Back to the README](../README.md)

The shopping list on WhatsApp every Saturday morning, else on the phone:

```yaml
triggers:
  - trigger: time
    at: "08:00:00"
conditions:
  - condition: time
    weekday: sat
actions:
  - if:
      - "{{ integration_entities('whatsapp') | count > 0 }}"  # WhatsApp installed
    then:
      - action: tandoor.send_shopping_list
        data:
          to: whatsapp.send_message
          target: "15125550123"
    else:
      - action: tandoor.send_shopping_list
        data:
          to: notify.mobile_app_iphone
```
