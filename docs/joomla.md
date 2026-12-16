<!-- Copyright (c) 2026 Cassar & Son Industries L.L.C. SPDX-License-Identifier: GPL-3.0-or-later -->
# From Joomla to Tandoor

With the [Joomla integration](https://github.com/jcassar/ha-joomla) (1.5 or newer), an article on your Joomla site
becomes a Tandoor recipe. `joomla.get_article` reads the article; `tandoor.import_recipe` reads the recipe in it.

## How to write the article

Tandoor needs to find the ingredients and the steps:

- a heading **Ingredients** (an `h2`/`h3`, or a bold line, or a line ending with a colon), then the ingredients
  as a list, or one per line;
- a heading **Directions** (or Instructions, Method, Preparation, Steps), then the steps as a list or paragraphs;
- optionally, before them, a short description, and lines such as "Serves 6", "Prep time: 30 min",
  "Cook time: 1 h 15 min";
- sub-headings inside a section ("For the sauce") are fine; a **Notes** or **Tips** heading ends the recipe.

The article's intro or full-text image becomes the recipe's picture, and the article's link is kept as its source.

## A script: send one article

Settings → Automations & scenes → Scripts → Add script → ⋮ → Edit in YAML:

```yaml
alias: "Joomla article to Tandoor"
fields:
  article_id:
    name: Article ID
    required: true
    selector:
      number:
        min: 1
        max: 100000000
        mode: box
sequence:
  - action: joomla.get_article
    data:
      article_id: "{{ article_id }}"
    response_variable: article
  - action: tandoor.import_recipe
    data:
      name: "{{ article.title }}"
      html: "{{ article.text }}"
      image_url: "{{ article.image or '' }}"
      source_url: "{{ article.link }}"
      keywords: [Joomla]
    response_variable: recipe
  - action: persistent_notification.create
    data:
      title: "Tandoor"
      message: >-
        {{ 'Added' if recipe.created else 'Already there:' }}
        [{{ recipe.name }}]({{ recipe.url }})
```

## An automation: every new recipe article

Each article published in the **Recipes** category goes to Tandoor. The Joomla plugin sends `article_published`
(turn it on in the plugin's settings); the category is checked on the article itself.

```yaml
alias: "New recipe article to Tandoor"
mode: queued
triggers:
  - trigger: event
    event_type: joomla_event
    event_data:
      type: article_published
actions:
  - action: joomla.get_article
    data:
      article_id: "{{ trigger.event.data.article_id }}"
    response_variable: article
  - condition: template
    value_template: "{{ article.category == 'Recipes' }}"
  - action: tandoor.import_recipe
    data:
      name: "{{ article.title }}"
      html: "{{ article.text }}"
      image_url: "{{ article.image or '' }}"
      source_url: "{{ article.link }}"
      keywords: [Joomla]
```

An article published again (after an edit) is not added twice: Tandoor finds the recipe it already has.

[← Back to the README](../README.md)
