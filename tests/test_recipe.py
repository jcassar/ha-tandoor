"""Tests of the recipe reading and conversion (recipe.py).

Copyright (c) 2026 Cassar & Son Industries L.L.C.
SPDX-License-Identifier: GPL-3.0-or-later
"""

from __future__ import annotations

import pytest

from custom_components.tandoor.recipe import (
    build_schema,
    format_quantity,
    html_to_schema,
    ingredient_count,
    recipe_summary,
    recipe_to_html,
    to_recipe_payload,
)

from .conftest import load

ARTICLE = """
<p>My grandmother's recipe, perfect for Sunday.</p>
<p><img src="/images/recipes/lasagna.jpg" alt=""></p>
<p>Serves 6</p>
<p>Prep time: 30 min</p>
<p>Cook time: 1 h 15 min</p>
<h3>Ingredients</h3>
<ul>
  <li>500 g ground beef</li>
  <li>&nbsp;1 onion, chopped</li>
</ul>
<p><strong>For the sauce</strong></p>
<ul><li>2 cans tomatoes</li></ul>
<h3>Directions</h3>
<ol>
  <li>1. Brown the beef with the onion.</li>
  <li>Step 2: Add the tomatoes.</li>
</ol>
<p>Bake 45 minutes.</p>
<h3>Notes</h3>
<p>Freezes well.</p>
<script>var x = "<li>not an ingredient</li>";</script>
"""


def test_article_with_headings() -> None:
    """Ingredients and steps under their headings; servings, times and the picture found."""
    schema = html_to_schema(ARTICLE, name="Lasagna", base_url="http://intranet.test/index.php/recipes/1")
    assert schema is not None
    assert schema["name"] == "Lasagna"
    assert schema["description"] == "My grandmother's recipe, perfect for Sunday."
    assert schema["recipeIngredient"] == ["500 g ground beef", "1 onion, chopped", "2 cans tomatoes"]
    assert [s["text"] for s in schema["recipeInstructions"]] == [
        "Brown the beef with the onion.",
        "Add the tomatoes.",
        "Bake 45 minutes.",
    ]
    assert schema["recipeYield"] == "6"
    assert schema["prepTime"] == "PT30M"
    assert schema["cookTime"] == "PT75M"
    assert schema["image"] == "http://intranet.test/images/recipes/lasagna.jpg"


def test_bold_and_colon_headings_and_br_lines() -> None:
    """Headings written as bold paragraphs or with a colon; ingredients as lines split by <br>."""
    html = (
        "<h2>Quick bread</h2><p>Easy.</p>"
        "<p><b>Ingredients:</b></p><p>2 cups flour<br>1 tsp salt<br>- 1 cup water</p>"
        "<p>Method:</p><p>Mix.</p><p>Bake.</p><p>Total time: 50 minutes</p>"
    )
    schema = html_to_schema(html, image_url="https://img.test/bread.jpg")
    assert schema is not None
    assert schema["name"] == "Quick bread"
    assert schema["recipeIngredient"] == ["2 cups flour", "1 tsp salt", "1 cup water"]
    assert [s["text"] for s in schema["recipeInstructions"]] == ["Mix.", "Bake."]
    assert schema["totalTime"] == "PT50M"
    assert schema["image"] == "https://img.test/bread.jpg"
    assert "recipeYield" not in schema


def test_no_recipe_in_the_page() -> None:
    """A page with no Ingredients or Directions heading is no recipe."""
    assert html_to_schema("<h1>News</h1><p>The power is back.</p>") is None
    assert html_to_schema("") is None


def test_relative_image_without_base_is_left_out() -> None:
    """A relative picture with no base URL can't be fetched by Tandoor."""
    schema = html_to_schema('<img src="data:x"><img src="/a.jpg"><h2>Ingredients</h2><ul><li>salt</li></ul>')
    assert schema is not None
    assert "image" not in schema
    assert schema["name"] == "Recipe"


def test_build_schema() -> None:
    """A schema.org Recipe from plain fields; blank lines dropped."""
    schema = build_schema(
        name="Tea",
        ingredients=["1 tea bag", " "],
        steps=["Boil water.", ""],
        description="Hot",
        servings=1,
        image_url="https://img.test/tea.jpg",
        source_url="https://intranet.test/tea",
    )
    assert schema["recipeIngredient"] == ["1 tea bag"]
    assert schema["recipeInstructions"] == [{"@type": "HowToStep", "text": "Boil water."}]
    assert schema["recipeYield"] == "1"
    assert schema["image"] == "https://img.test/tea.jpg"
    assert schema["url"] == "https://intranet.test/tea"
    bare = build_schema(name="Water", ingredients=[], steps=["Pour."])
    assert "recipeYield" not in bare and "image" not in bare and "url" not in bare


def test_payload_from_the_importer() -> None:
    """The importer's recipe becomes POST /api/recipe/'s body."""
    parsed = load("from_source.json")["recipe"]
    assert ingredient_count(parsed) == 4
    payload = to_recipe_payload(parsed, keywords=["Joomla", "breakfast", " "], source_url=None)
    assert payload["name"] == "Pancakes"
    assert payload["servings"] == 4
    assert payload["servings_text"] == "4 pancakes"
    assert payload["working_time"] == 10 and payload["waiting_time"] == 5
    assert payload["source_url"] == "https://recipes.example/pancakes"
    assert payload["keywords"] == [{"name": "Breakfast"}, {"name": "Joomla"}]
    first, second = payload["steps"]
    assert second == {"instruction": "Fry.", "ingredients": [], "show_ingredients_table": True}
    flour, salt, mystery = first["ingredients"]
    assert flour["food"] == {"name": "flour"} and flour["unit"] == {"name": "cup"}
    assert flour["amount"] == 2.0 and flour["note"] == "sifted" and not flour["no_amount"]
    assert salt["unit"] is None and salt["no_amount"]
    assert mystery["food"] == {"name": "1 mystery thing"}


def test_payload_defaults() -> None:
    """Missing or odd values get Tandoor's defaults; a given name and source URL win."""
    payload = to_recipe_payload(
        {"servings": "x", "working_time": None, "keywords": ["soup"], "steps": [
            {"ingredients": [{"amount": "lots", "food": "carrot", "original_text": "carrots"}]}
        ]},
        name="Soup",
        source_url="https://intranet.test/soup",
    )
    assert payload["name"] == "Soup"
    assert payload["servings"] == 1
    assert payload["working_time"] == 0
    assert payload["keywords"] == [{"name": "soup"}]
    assert payload["source_url"] == "https://intranet.test/soup"
    ing = payload["steps"][0]["ingredients"][0]
    assert ing["food"] == {"name": "carrot"} and ing["amount"] == 0.0
    assert to_recipe_payload({})["name"] == "Recipe"
    assert "source_url" not in to_recipe_payload({})


@pytest.mark.parametrize(
    ("amount", "text"),
    [(2, "2"), (2.0, "2"), (0.25, "1/4"), (1.5, "1 1/2"), (0.333, "1/3"), (0.3, "0.3"), (0, ""), (None, ""), ("x", "")],
)
def test_format_quantity(amount: object, text: str) -> None:
    assert format_quantity(amount) == text


def test_recipe_to_html_and_summary() -> None:
    """A Tandoor recipe as an article: picture, facts, ingredients and directions under their headings, links;
    and the HTML read back by import_recipe's reader."""
    recipe = load("recipe.json")
    url = "http://tandoor.test/recipe/7"
    html = recipe_to_html(recipe, url=url)
    assert html.startswith('<p><img src="http://tandoor.test/media/recipes/lasagna.jpg" alt="Lasagna" style="float: right;')
    assert "<p>Layers of pasta, sauce &amp; cheese</p>" in html
    assert "<p>Serves 6<br>Prep time: 30 min<br>Waiting time: 1 h 15 min</p>" in html
    assert "<li>500 g ground beef</li>" in html
    assert "<li><strong>For the sauce</strong></li>" in html
    assert "<li>1 1/2 can tomatoes, crushed</li>" in html
    assert "<li>salt, to taste</li>" in html
    assert "<li><p>Brown the beef.</p></li>" in html
    assert "<li><strong>Bake</strong> Layer &lt;it&gt;<br>and bake.</li>" in html
    assert 'Source: <a href="https://recipes.example/lasagna">' in html
    assert f'<a href="{url}">This recipe in Tandoor</a>' in html
    assert "<img" not in recipe_to_html(recipe, url=url, image=False)

    schema = html_to_schema(html, name="Lasagna")
    assert schema["recipeIngredient"][0] == "500 g ground beef"
    assert [s["text"] for s in schema["recipeInstructions"]] == ["Brown the beef.", "Bake Layer <it>", "and bake."]
    assert schema["recipeYield"] == "6" and schema["prepTime"] == "PT30M" and schema["cookTime"] == "PT75M"

    summary = recipe_summary(recipe, url=url)
    assert summary["ingredients"] == [
        "500 g ground beef", "For the sauce", "1 1/2 can tomatoes, crushed", "salt, to taste"
    ]
    assert summary["steps"] == ["Brown the beef.", "Layer <it>\nand bake."]
    assert summary["keywords"] == ["Dinner", "italian"]
    assert summary["image_url"] == "http://tandoor.test/media/recipes/lasagna.jpg"
    assert summary["updated_at"] == (recipe.get("updated_at") or None)


def test_recipe_to_html_minimal() -> None:
    """A recipe with nothing but a name and a step with an odd serving text."""
    html = recipe_to_html(
        {"name": "Tea", "servings": 2, "servings_text": "cups", "waiting_time": 5, "steps": [{"instruction": "Steep."}]},
        url="http://t/recipe/1",
    )
    assert "<p>Serves 2 (cups)<br>Waiting time: 5 min</p>" in html
    assert "<h3>Ingredients</h3>" not in html
    assert "Source:" not in html
    assert recipe_to_html({"working_time": 120}, url="u").count("Prep time: 2 h") == 1
