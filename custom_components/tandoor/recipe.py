"""Turning what Home Assistant is given into a Tandoor recipe.

Tandoor's importer (/api/recipe-from-source/) reads a web page, HTML with schema.org markup, or schema.org Recipe
JSON, and gives the recipe back without saving it. Pages with no markup, such as a Joomla article, are read here:
the ingredients are the list under an "Ingredients" heading, the steps the list or paragraphs under "Directions"
(or Instructions, Method, Preparation, Steps). The result is schema.org JSON, which Tandoor's importer then reads,
so Tandoor itself splits "2 cups flour" into amount, unit and food.

Copyright (c) 2026 Cassar & Son Industries L.L.C.
SPDX-License-Identifier: GPL-3.0-or-later
"""

from __future__ import annotations

from html import escape
from html.parser import HTMLParser
import re
from typing import Any
from urllib.parse import urljoin

NAME_MAX = 128
DESCRIPTION_MAX = 512
SERVINGS_TEXT_MAX = 32
SOURCE_URL_MAX = 1024
KEYWORD_MAX = 64
NOTE_MAX = 256
ORIGINAL_TEXT_MAX = 512

INGREDIENTS_RE = re.compile(r"\b(ingredients?|ingr[ée]dients?|you will need|what you need)\b", re.I)
STEPS_RE = re.compile(
    r"\b(directions?|instructions?|method|preparation|pr[ée]paration|steps?|how to make|procedure)\b",
    re.I,
)
END_RE = re.compile(r"\b(notes?|tips?|nutrition|variations?|storage|serving suggestions?)\b", re.I)
SERVINGS_RE = re.compile(r"\b(?:serves|servings?|yield|makes|portions?)\s*:?\s*(\d+)", re.I)
TIME_RE = re.compile(
    r"\b(prep(?:aration)?|cook(?:ing)?|baking|waiting|total)\s*(?:time\s*:?|:)\s*"
    r"(?:(\d+)\s*h(?:ours?|rs?)?)?\s*(?:(\d+)\s*m(?:in(?:utes?|s)?)?)?",
    re.I,
)

BLOCK_TAGS = {"p", "div", "li", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "dt", "dd", "blockquote", "pre"}
HEADING_TAGS = {"h1", "h2", "h3", "h4", "h5", "h6", "dt"}
SKIP_TAGS = {"script", "style", "noscript", "template"}


class _Blocks(HTMLParser):
    """The HTML as a list of (kind, text): kind is heading, item (a list item) or text."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.blocks: list[tuple[str, str]] = []
        self.images: list[str] = []
        self._text: list[str] = []
        self._kind = "text"
        self._skip = 0
        self._bold = 0
        self._bold_chars = 0

    def _flush(self) -> None:
        text = re.sub(r"\s+", " ", "".join(self._text)).strip()
        if text:
            kind = self._kind
            # A short paragraph that is all bold, or that ends with a colon, reads as a heading.
            plain = text.rstrip(":").strip()
            if kind == "text" and len(text) <= 60 and (
                self._bold_chars >= len(plain) * 0.8 or text.endswith(":")
            ):
                kind = "heading"
            self.blocks.append((kind, text))
        self._text = []
        self._bold_chars = 0
        self._kind = "text"

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in SKIP_TAGS:
            self._skip += 1
            return
        if tag == "img":
            src = dict(attrs).get("src")
            if src:
                self.images.append(src)
            return
        if tag == "br":
            self._flush()
            return
        if tag in ("strong", "b"):
            self._bold += 1
            return
        if tag in BLOCK_TAGS:
            self._flush()
            if tag in HEADING_TAGS:
                self._kind = "heading"
            elif tag == "li":
                self._kind = "item"

    def handle_endtag(self, tag: str) -> None:
        if tag in SKIP_TAGS:
            self._skip = max(0, self._skip - 1)
            return
        if tag in ("strong", "b"):
            self._bold = max(0, self._bold - 1)
            return
        if tag in BLOCK_TAGS:
            kind = self._kind
            self._flush()
            self._kind = "text" if kind != "item" or tag == "li" else kind

    def handle_data(self, data: str) -> None:
        if self._skip:
            return
        self._text.append(data)
        if self._bold:
            self._bold_chars += len(data.strip())

    def close(self) -> None:
        super().close()
        self._flush()


def _minutes(match: re.Match[str]) -> int:
    hours, minutes = match.group(2), match.group(3)
    return int(hours or 0) * 60 + int(minutes or 0)


def _strip_number(text: str) -> str:
    """A step without its "1." or "Step 1:" in front."""
    return re.sub(r"^\s*(?:step\s*)?\d+\s*[.):-]\s*", "", text, flags=re.I).strip()


def html_to_schema(
    html: str,
    *,
    name: str | None = None,
    base_url: str | None = None,
    image_url: str | None = None,
) -> dict[str, Any] | None:
    """A schema.org Recipe read from a page with no markup, or None when it has no ingredients or steps."""
    parser = _Blocks()
    parser.feed(html or "")
    parser.close()

    section = "intro"
    description: list[str] = []
    ingredients: list[str] = []
    steps: list[str] = []
    servings: int | None = None
    times: dict[str, int] = {}
    title = name
    for kind, text in parser.blocks:
        if (match := SERVINGS_RE.search(text)) and servings is None and len(text) < 80:
            servings = int(match.group(1))
            if kind != "item" or section == "intro":
                continue
        if len(text) < 80 and (match := TIME_RE.search(text)) and _minutes(match):
            word = match.group(1).lower()
            key = "prep" if word.startswith("prep") else "total" if word == "total" else "cook"
            times.setdefault(key, _minutes(match))
            if kind != "item" or section == "intro":
                continue
        if kind == "heading":
            if INGREDIENTS_RE.search(text) and len(text) < 60:
                section = "ingredients"
            elif STEPS_RE.search(text) and len(text) < 60:
                section = "steps"
            elif END_RE.search(text) and len(text) < 60:
                section = "end"
            elif section == "intro" and title is None:
                title = text
            # Any other heading inside a section ("For the sauce") stays in it.
            continue
        if section == "ingredients":
            # A paragraph of several lines under Ingredients, without a list, is one ingredient per line.
            ingredients.append(text.lstrip("-•*· ").strip())
        elif section == "steps":
            if re.match(r"(source:|this recipe in tandoor)", text, re.I):
                continue  # the links recipe_to_html puts after the steps
            step = _strip_number(text)
            if step:
                steps.append(step)
        elif section == "intro":
            description.append(text)

    if not ingredients and not steps:
        return None
    image = image_url or next((src for src in parser.images if not src.startswith("data:")), None)
    if image and base_url:
        image = urljoin(base_url.rstrip("/") + "/", image)
    recipe: dict[str, Any] = {
        "@context": "https://schema.org",
        "@type": "Recipe",
        "name": (title or "Recipe")[:NAME_MAX],
        "description": " ".join(description)[:DESCRIPTION_MAX],
        "recipeIngredient": ingredients,
        "recipeInstructions": [{"@type": "HowToStep", "text": step} for step in steps],
    }
    if servings:
        recipe["recipeYield"] = str(servings)
    if "prep" in times:
        recipe["prepTime"] = f"PT{times['prep']}M"
    if "cook" in times:
        recipe["cookTime"] = f"PT{times['cook']}M"
    if "total" in times:
        recipe["totalTime"] = f"PT{times['total']}M"
    if image and image.startswith(("http://", "https://")):
        recipe["image"] = image
    return recipe


def build_schema(
    *,
    name: str,
    ingredients: list[str],
    steps: list[str],
    description: str | None = None,
    servings: int | None = None,
    image_url: str | None = None,
    source_url: str | None = None,
) -> dict[str, Any]:
    """A schema.org Recipe from plain fields (an action's name, ingredients and steps)."""
    recipe: dict[str, Any] = {
        "@context": "https://schema.org",
        "@type": "Recipe",
        "name": name[:NAME_MAX],
        "description": (description or "")[:DESCRIPTION_MAX],
        "recipeIngredient": [line.strip() for line in ingredients if line.strip()],
        "recipeInstructions": [
            {"@type": "HowToStep", "text": step.strip()} for step in steps if step.strip()
        ],
    }
    if servings:
        recipe["recipeYield"] = str(servings)
    if image_url:
        recipe["image"] = image_url
    if source_url:
        recipe["url"] = source_url
    return recipe


def ingredient_count(parsed: dict[str, Any]) -> int:
    """How many ingredients a recipe from Tandoor's importer has, over all its steps."""
    return sum(len(step.get("ingredients") or []) for step in parsed.get("steps") or [])


def _named(value: Any, limit: int = NAME_MAX) -> dict[str, str] | None:
    """{"name": ...} for a food or unit, or None when it has no name."""
    name = value.get("name") if isinstance(value, dict) else value
    name = str(name or "").strip()
    return {"name": name[:limit]} if name else None


def _int(value: Any, default: int = 0) -> int:
    try:
        return max(0, int(float(value)))
    except (TypeError, ValueError):
        return default


def to_recipe_payload(
    parsed: dict[str, Any],
    *,
    name: str | None = None,
    keywords: list[str] | None = None,
    source_url: str | None = None,
) -> dict[str, Any]:
    """The body of POST /api/recipe/ from the importer's recipe, as Tandoor's own import page sends it."""
    steps: list[dict[str, Any]] = []
    for step in parsed.get("steps") or []:
        ingredients: list[dict[str, Any]] = []
        for order, ing in enumerate(step.get("ingredients") or []):
            food = _named(ing.get("food"))
            original = str(ing.get("original_text") or "")
            if food is None:
                if not original.strip():
                    continue
                # Tandoor could not find a food: keep the line as the food's name.
                food = {"name": original.strip()[:NAME_MAX]}
            try:
                amount = float(ing.get("amount") or 0)
            except (TypeError, ValueError):
                amount = 0.0
            ingredients.append(
                {
                    "food": food,
                    "unit": _named(ing.get("unit")),
                    "amount": amount,
                    "note": str(ing.get("note") or "")[:NOTE_MAX],
                    "original_text": original[:ORIGINAL_TEXT_MAX],
                    "order": order,
                    "no_amount": amount == 0,
                    "is_header": False,
                }
            )
        steps.append(
            {
                "instruction": str(step.get("instruction") or ""),
                "ingredients": ingredients,
                "show_ingredients_table": bool(step.get("show_ingredients_table", True)),
            }
        )
    words: list[dict[str, str]] = []
    seen: set[str] = set()
    for keyword in parsed.get("keywords") or []:
        if isinstance(keyword, dict) and keyword.get("import_keyword", True) is False:
            continue
        word = str(keyword.get("name") if isinstance(keyword, dict) else keyword).strip()
        if word and word.lower() not in seen:
            seen.add(word.lower())
            words.append({"name": word[:KEYWORD_MAX]})
    for word in keywords or []:
        word = word.strip()
        if word and word.lower() not in seen:
            seen.add(word.lower())
            words.append({"name": word[:KEYWORD_MAX]})

    payload: dict[str, Any] = {
        "name": (name or str(parsed.get("name") or "") or "Recipe")[:NAME_MAX],
        "description": str(parsed.get("description") or "")[:DESCRIPTION_MAX],
        "servings": _int(parsed.get("servings"), 1) or 1,
        "servings_text": str(parsed.get("servings_text") or "")[:SERVINGS_TEXT_MAX],
        "working_time": _int(parsed.get("working_time")),
        "waiting_time": _int(parsed.get("waiting_time")),
        "internal": True,
        "keywords": words,
        "steps": steps,
    }
    url = source_url or parsed.get("source_url")
    if url:
        payload["source_url"] = str(url)[:SOURCE_URL_MAX]
    return payload


# ---- from Tandoor: a recipe as an article ------------------------------------------------------------------------

IMAGE_STYLE = "float: right; width: 40%; max-width: 400px; height: auto; margin: 0 0 1em 1.5em; border-radius: 6px;"

FRACTIONS = {0.125: "1/8", 0.25: "1/4", 1 / 3: "1/3", 0.5: "1/2", 2 / 3: "2/3", 0.75: "3/4"}


def format_quantity(amount: Any) -> str:
    """1.5 -> "1 1/2", 0.25 -> "1/4", 2.0 -> "2", 0.3 -> "0.3"; nothing for zero or none."""
    try:
        value = float(amount)
    except (TypeError, ValueError):
        return ""
    if value <= 0:
        return ""
    whole = int(value)
    rest = value - whole
    if rest < 0.01:
        return str(whole)
    for frac, text in FRACTIONS.items():
        if abs(rest - frac) < 0.01:
            return f"{whole} {text}" if whole else text
    return f"{value:g}"


def ingredient_line(ing: dict[str, Any]) -> str:
    """"2 cups flour, sifted", as a cook writes it."""
    food = ing.get("food") if isinstance(ing.get("food"), dict) else {}
    unit = ing.get("unit") if isinstance(ing.get("unit"), dict) else {}
    amount = "" if ing.get("no_amount") else format_quantity(ing.get("amount"))
    name = str(food.get("name") or "").strip() or str(ing.get("original_text") or "").strip()
    line = " ".join(part for part in (amount, str(unit.get("name") or "").strip(), name) if part)
    note = str(ing.get("note") or "").strip()
    return f"{line}, {note}" if note and line else (line or note)


def _minutes_text(minutes: Any) -> str:
    total = int(minutes or 0)
    hours, mins = divmod(total, 60)
    if hours and mins:
        return f"{hours} h {mins} min"
    return f"{hours} h" if hours else f"{mins} min"


def recipe_summary(recipe: dict[str, Any], *, url: str) -> dict[str, Any]:
    """A Tandoor recipe as plain fields: ingredients as lines, steps as text."""
    ingredients: list[str] = []
    steps: list[str] = []
    for step in recipe.get("steps") or []:
        for ing in step.get("ingredients") or []:
            line = ingredient_line(ing)
            if line:
                ingredients.append(line)
        text = str(step.get("instruction") or "").strip()
        if text:
            steps.append(text)
    keywords = [
        str(k.get("label") or k.get("name"))
        for k in recipe.get("keywords") or []
        if isinstance(k, dict) and (k.get("label") or k.get("name"))
    ]
    return {
        "recipe_id": recipe.get("id"),
        "name": str(recipe.get("name") or ""),
        "description": str(recipe.get("description") or ""),
        "url": url,
        "source_url": recipe.get("source_url") or None,
        "image_url": recipe.get("image") or None,
        "servings": recipe.get("servings"),
        "servings_text": recipe.get("servings_text") or "",
        "working_time": int(recipe.get("working_time") or 0),
        "waiting_time": int(recipe.get("waiting_time") or 0),
        "keywords": keywords,
        "ingredients": ingredients,
        "steps": steps,
        # When the recipe last changed in Tandoor: kept with a copy (a Joomla article's note) to tell if it is
        # still the same.
        "updated_at": recipe.get("updated_at") or None,
    }


def recipe_to_html(recipe: dict[str, Any], *, url: str, image: bool = True) -> str:
    """The recipe as an article's HTML: picture, description, servings and times, then the ingredients under an
    "Ingredients" heading and the steps under "Directions" (the headings import_recipe reads back), the source,
    and a link to the recipe in Tandoor."""
    name = escape(str(recipe.get("name") or ""))
    parts: list[str] = []
    if image and recipe.get("image"):
        # Floated right at about a third of the page, so the description, facts and ingredients wrap around it.
        parts.append(
            f'<p><img src="{escape(str(recipe["image"]), quote=True)}" alt="{name}" style="{IMAGE_STYLE}"></p>'
        )
    if recipe.get("description"):
        parts.append(f"<p>{escape(str(recipe['description']))}</p>")
    facts: list[str] = []
    servings = recipe.get("servings")
    if servings:
        text = str(recipe.get("servings_text") or "").strip()
        if text.casefold() in ("serving", "servings", "portion", "portions"):
            text = ""
        facts.append(f"Serves {format_quantity(servings)}" + (f" ({escape(text)})" if text else ""))
    if recipe.get("working_time"):
        facts.append(f"Prep time: {_minutes_text(recipe['working_time'])}")
    if recipe.get("waiting_time"):
        facts.append(f"Waiting time: {_minutes_text(recipe['waiting_time'])}")
    if facts:
        parts.append("<p>" + "<br>".join(facts) + "</p>")

    items: list[str] = []
    for step in recipe.get("steps") or []:
        for ing in step.get("ingredients") or []:
            line = ingredient_line(ing)
            if not line:
                continue
            if ing.get("is_header"):
                items.append(f"<li><strong>{escape(line)}</strong></li>")
            else:
                items.append(f"<li>{escape(line)}</li>")
    if items:
        parts.append("<h3>Ingredients</h3>\n<ul>\n" + "\n".join(items) + "\n</ul>")

    steps: list[str] = []
    for step in recipe.get("steps") or []:
        # Tandoor's own rendering of the step's Markdown (sanitized by Tandoor), else the plain text.
        body = str(step.get("instructions_markdown") or "").strip()
        if not body:
            text = str(step.get("instruction") or "").strip()
            body = escape(text).replace("\n", "<br>") if text else ""
        if not body:
            continue
        title = str(step.get("name") or "").strip()
        steps.append(f"<li>{f'<strong>{escape(title)}</strong> ' if title else ''}{body}</li>")
    if steps:
        parts.append("<h3>Directions</h3>\n<ol>\n" + "\n".join(steps) + "\n</ol>")

    links: list[str] = []
    if recipe.get("source_url"):
        source = escape(str(recipe["source_url"]), quote=True)
        links.append(f'Source: <a href="{source}">{source}</a>')
    links.append(f'<a href="{escape(url, quote=True)}">This recipe in Tandoor</a>')
    parts.append("<p>" + "<br>".join(links) + "</p>")
    return "\n".join(parts)
