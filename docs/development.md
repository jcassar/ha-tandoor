<!-- Copyright (c) 2026 Cassar & Son Industries L.L.C. SPDX-License-Identifier: GPL-3.0-or-later -->
# Development

```bash
python -m venv .venv
.venv/bin/pip install -r requirements_test.txt
.venv/bin/pytest --cov
```

The tests use `pytest-homeassistant-custom-component` against a mocked Tandoor. Its answers are in
`tests/fixtures/`; the meal plan is made around the test's day in `tests/conftest.py`. They are made up.

GitHub Actions runs the tests on every push, on the oldest Home Assistant this integration supports and on the
newest, with `hassfest` and the HACS validation.

## How it works

- `api.py` talks to Tandoor's REST API (`/api/`, `Authorization: Bearer <token>`), page after page for lists.
  Tandoor's version comes from `/openapi/`, which answers without a token.
- `coordinator.py` reads the recipe count, the meal plan from yesterday to two weeks ahead, the shopping list and the
  pantry, once a minute.
- `recipe.py` reads recipes from pages with no markup (by their headings) and turns Tandoor's importer's answer
  into a recipe to save: `/api/recipe-from-source/` reads a recipe but doesn't save it, so the integration then
  posts it to `/api/recipe/` and sets its picture with `/api/recipe/{id}/image/`, as Tandoor's own import page
  does.
- `sensor.py`, `todo.py` and `calendar.py` are the entities; `services.py` the actions.
- `tools/gen_logo.py` draws the icon and the README's banners.

[← Back to the README](../README.md)
