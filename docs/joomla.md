<!-- Copyright (c) 2026 Cassar & Son Industries L.L.C. SPDX-License-Identifier: GPL-3.0-or-later -->
# From Tandoor to Joomla

With the [Joomla integration](https://github.com/jcassar/ha-joomla) (1.7 or newer), a Tandoor recipe becomes an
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
sequence:
  - action: tandoor.get_recipe
    data:
      name: "{{ recipe }}"
    response_variable: found
  - action: joomla.create_article
    data:
      title: "{{ found.name }}"
      text: "{{ found.html }}"
      category_id: "{{ category_id }}"
      state: "{{ 'published' if publish else 'unpublished' }}"
      image: "{{ found.image_url or '' }}"
      image_folder: recipes
      alias: "{{ found.name | slugify | replace('_', '-') }}"
      note: "Tandoor recipe {{ found.recipe_id }}"
    response_variable: article
  - action: persistent_notification.create
    data:
      title: "Joomla"
      message: >-
        "{{ found.name }}" is article {{ article.article_id }}
        ({{ 'published' if publish else 'unpublished: check it, then publish it' }}).
```

Run it from the script's page, a dashboard button, or the voice assistant ("run Tandoor recipe to Joomla").

**Sent twice?** The script gives the article an alias made from the recipe's name, and Joomla refuses a second
article with the same alias in the same category, so a recipe is not posted twice by mistake. To post it again, delete or
rename the first article.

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
