<!-- Copyright (c) 2026 Cassar & Son Industries L.L.C. SPDX-License-Identifier: GPL-3.0-or-later -->
# From Tandoor to Joomla

With the [Joomla integration](https://github.com/jcassar/ha-joomla) (1.10 or newer), a Tandoor recipe becomes an
article on your Joomla site. `tandoor.get_recipe` reads the recipe and writes it as an article's HTML;
`joomla.create_article` publishes it.

## What the article looks like

- the recipe's picture, then its description;
- "Serves 6", "Prep time: 30 min", "Waiting time: 1 h 15 min";
- **Ingredients**: a list, as a cook writes them ("1 1/2 cans tomatoes, crushed"), with Tandoor's ingredient
  headers in bold;
- **Directions**: the steps, numbered, as Tandoor shows them (its Markdown, bold, lists and links included);
- the recipe's source, and a link to the recipe in Tandoor.

The picture is also the article's intro picture, the one blog and category lists show. Home Assistant copies it
from Tandoor to the Joomla site (`images/recipes/<alias>.jpg`), so visitors never need to reach Tandoor. In
Joomla, the **Web Services - Media** plugin must be enabled (System → Plugins), and the API token's user allowed
in Media.

## Find the category ID

In Joomla's administrator: **Content → Categories**. The ID is the last column. Make a **Recipes** category if
you have none.

## A script: send one recipe

Settings → Automations & scenes → Scripts → Add script → ⋮ → Edit in YAML. Change the `category_id` default
to your Recipes category's ID.

```yaml
alias: "Tandoor recipe to Joomla"
icon: mdi:book-arrow-right
fields:
  recipe:
    name: Recipe
    description: The recipe's name, as in Tandoor
    required: true
    selector:
      text:
  category_id:
    name: Joomla category ID
    default: 8
    selector:
      number:
        min: 1
        max: 100000
        mode: box
  publish:
    name: Publish now
    description: Off, the article waits unpublished for you to check it
    default: false
    selector:
      boolean:
  recipe_id:
    name: Recipe ID
    description: Instead of the name (the recipe card sends it)
    selector:
      number:
        min: 1
        max: 1000000
        mode: box
  article_id:
    name: Joomla article ID
    description: Update this article instead of making a new one (the recipe card sends it)
    selector:
      number:
        min: 1
        max: 100000000
        mode: box
  notify:
    name: Notify
    description: A notification with the article's number
    default: true
    selector:
      boolean:
mode: queued
sequence:
  - action: tandoor.get_recipe
    data: >-
      {{ {'recipe_id': recipe_id | int} if recipe_id | default(0) | int > 0 else {'name': recipe} }}
    response_variable: found
  - variables:
      update: "{{ article_id | default(0) | int > 0 }}"
      fields:
        title: "{{ found.name }}"
        text: "{{ found.html }}"
        image: "{{ found.image_url or '' }}"
        image_folder: recipes
        note: "Tandoor recipe {{ found.recipe_id }} · {{ found.updated_at or '' }}"
      # An update keeps the article's state, unless Publish now; a new article goes to the category, Registered.
      changes: >-
        {{ ({'article_id': article_id | int, 'state': 'published'} if publish | default(false) else {'article_id': article_id | int})
           if update else {'category_id': category_id | default(10) | int,
           'state': 'published' if publish | default(false) else 'unpublished', 'access': 'registered',
           'alias': found.name | slugify | replace('_', '-')} }}
  - action: "joomla.{{ 'update_article' if update else 'create_article' }}"
    data: "{{ dict(fields, **changes) }}"
    response_variable: article
  - if: "{{ notify | default(true) }}"
    then:
      - action: persistent_notification.create
        data:
          title: "Joomla"
          message: >-
            "{{ found.name }}" is article {{ article.article_id }}{{ ', updated' if update else '' }}{{ '' if update and not (publish) else ' (' ~ ('published' if publish else 'unpublished: check it, then publish it') ~ ')' }}.
  - variables:
      result:
        article_id: "{{ article.article_id }}"
        name: "{{ found.name }}"
        updated: "{{ update }}"
  - stop: Sent to Joomla
    response_variable: result
```

Run it from the script's page, a dashboard button, or the voice assistant ("run Tandoor recipe to Joomla").

**Sent twice?** The script gives the article an alias made from the recipe's name, and Joomla refuses a second
article with the same alias in the same category, so a recipe is not posted twice by mistake. To send a recipe again
after changing it in Tandoor, give the script the article's number (`article_id`): it then updates that article (its
title, text, picture and note) instead of making a new one, and leaves it published or not as it was, unless
**Publish now** is on. The recipe card does this by itself.

## Choose recipes on a dashboard

The **Tandoor recipes to Joomla** card lists every recipe with its picture, description, times and keywords. Tick
the ones you want on the left (or search, then **Select all**), choose **Publish now** or not, and press **Push to
Joomla**: the card runs the script above for each one, in turn, and shows each one's article number, or why Joomla
refused it (an article with that name already there, say).

It comes with the integration: edit a dashboard → Add card → search for **Tandoor**. Give its dashboard the
Tandoor icon in the sidebar with `tandoor:logo` (Settings → Dashboards → the dashboard → Icon); it works in any
icon field. Or in YAML:

```yaml
type: custom:tandoor-recipes-card
title: Recipes to Joomla                  # optional
script: script.tandoor_recipe_to_joomla   # the script above
height: 520                               # optional: the list's height before it scrolls
space: Tandoor (Cassar Kitchen)           # optional: with more than one Tandoor space
joomla_category: 10                       # optional: the Recipes category, for each recipe's status
```

**Is it on Joomla, and still the same?** With `joomla_category` (and the Joomla integration 1.10 or newer), each
recipe shows where it stands: **Not on Joomla**, **On Joomla** or **Unpublished** with the article's number (a
click opens it), or **Changed in Tandoor** when the recipe was edited in Tandoor after it was sent. The filters
above the list show only the recipes of one status: tick **Not on Joomla**, **Select all**, and push the rest in
one go. **Unpublished** shows the recipes whose article waits unpublished in Joomla, changed or not: select them,
turn **Publish now** on, and push them to publish them all at once. A recipe already on Joomla, **Changed** ones above all, is updated in place when you push it: the same
article, with Tandoor's new text and picture (a picture that has not changed keeps its file). The script writes the recipe's number and when it last changed in the article's note ("Tandoor recipe 14 ·
2026-12-16T10:12:13-06:00"); that is how the card knows. For an article sent before the note had that time, the
card compares the recipe's last change with the day the article was made.

The pictures come through Home Assistant, as small thumbnails, so they show on the phone away from home too;
Tandoor itself is not opened by the browser. The script needs the `recipe_id`, `notify` and `stop` parts shown
above: an older copy of it still works from the card, but shows "Sent to Joomla" instead of the article's number.

## Only for family members

`access: registered` in the script makes each recipe readable only by signed-in users. Give the **Recipes**
category the same access (Content → Categories → Recipes → Access: Registered), so its list is hidden too.

## A Recipes menu with a carousel

The recipes as a slideshow, one slide per recipe (its picture, its name and the start of its description), each
opening the recipe. Joomla has no carousel of its own, but its Cassiopeia template carries Bootstrap's, so two
files in your template do it, with no extension to install:

1. System → Site Templates → your template (best a child template, which a Joomla update leaves alone) →
   **Manage Folders**: make `html/com_content/category`.
2. **New File** → that folder → upload [carousel.php](joomla/carousel.php) and [carousel.xml](joomla/carousel.xml).
3. Menus → Main Menu → **New**: title *Recipes*, type **Articles → Category Carousel**, category *Recipes*,
   access *Registered*. Its **Carousel** tab sets how many slides (20), their order (newest first) and the seconds
   per slide (10). The slides stop turning once the visitor clicks previous, next, a dot or a recipe.

New recipes join the carousel as they are published.

## The other way: a Joomla article into Tandoor

`joomla.get_article` reads an article, and `tandoor.import_recipe` reads the recipe in it: the list under an
**Ingredients** heading and the steps under **Directions** (or Instructions, Method, Preparation, Steps), with
"Serves 4" and "Prep time: 20 min" lines. An article written by the script above reads back whole.

```yaml
sequence:
  - action: joomla.get_article
    data:
      article_id: 12
    response_variable: article
  - action: tandoor.import_recipe
    data:
      name: "{{ article.title }}"
      html: "{{ article.text }}"
      image_url: "{{ article.image or '' }}"
      source_url: "{{ article.link }}"
      keywords: [Joomla]
```

[← Back to the README](../README.md)
