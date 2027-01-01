"""A small client for Tandoor Recipes' REST API (/api/, token auth; written for Tandoor 2.7).

Copyright (c) 2026 Cassar & Son Industries L.L.C.
SPDX-License-Identifier: GPL-3.0-or-later
"""

from __future__ import annotations

import asyncio
from datetime import date
import json
import re
from typing import Any
from urllib.parse import urlsplit

import aiohttp

TIMEOUT = aiohttp.ClientTimeout(total=30)
# A recipe import fetches the page from Tandoor's side, which can take a while.
IMPORT_TIMEOUT = aiohttp.ClientTimeout(total=90)
MAX_PAGES = 50
# A recipe picture larger than this is refused (Tandoor keeps them well under).
IMAGE_MAX = 15 * 1024 * 1024
PAGE_SIZE = 100


class TandoorError(Exception):
    """Something went wrong talking to Tandoor."""


class TandoorConnectionError(TandoorError):
    """Tandoor could not be reached."""


class TandoorAuthError(TandoorError):
    """Tandoor refused the token (401 or 403)."""


class TandoorResponseError(TandoorError):
    """Tandoor answered with an error."""

    def __init__(self, status: int, detail: str) -> None:
        super().__init__(f"HTTP {status}: {detail}" if detail else f"HTTP {status}")
        self.status = status
        self.detail = detail


def normalize_url(url: str) -> str:
    """The site's base URL: http:// added when missing; no trailing slash, /api or /openapi."""
    url = url.strip()
    if url and "://" not in url:
        url = f"http://{url}"
    url = url.rstrip("/")
    for tail in ("/api", "/openapi"):
        if url.lower().endswith(tail):
            url = url[: -len(tail)]
    return url.rstrip("/")


def _detail(body: Any) -> str:
    """Tandoor's error message, from DRF's {"detail": ...} or a field: [errors] mapping."""
    if isinstance(body, dict):
        if "detail" in body:
            return str(body["detail"])
        if body.get("msg"):
            return str(body["msg"])
        parts = [f"{key}: {value}" for key, value in body.items()]
        return "; ".join(parts)[:300]
    if isinstance(body, list):
        return "; ".join(str(item) for item in body)[:300]
    return str(body or "")[:300]


def _form(fields: dict[str, str]) -> aiohttp.FormData:
    """A multipart/form-data body (Tandoor's image endpoint takes nothing else)."""
    # Multipart even with no file: Tandoor answers url-encoded text fields with 415.
    form = aiohttp.FormData(default_to_multipart=True)
    for key, value in fields.items():
        form.add_field(key, value)
    return form


class TandoorClient:
    """Talks to one Tandoor space with one API token."""

    def __init__(self, session: aiohttp.ClientSession, url: str, token: str) -> None:
        self._session = session
        self.url = normalize_url(url)
        self._token = token.strip()

    def recipe_url(self, recipe_id: int) -> str:
        """The recipe's page in Tandoor's web UI."""
        return f"{self.url}/recipe/{recipe_id}"

    @property
    def meal_plan_url(self) -> str:
        """The meal plan's page in Tandoor's web UI."""
        return f"{self.url}/mealplan"

    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json: Any = None,  # noqa: A002 (aiohttp's name)
        form: dict[str, str] | None = None,
        timeout: aiohttp.ClientTimeout = TIMEOUT,
    ) -> Any:
        headers = {"Authorization": f"Bearer {self._token}", "Accept": "application/json"}
        try:
            async with self._session.request(
                method,
                f"{self.url}{path}",
                params=params,
                json=json,
                data=_form(form) if form is not None else None,
                headers=headers,
                timeout=timeout,
                allow_redirects=False,
            ) as resp:
                if resp.status in (401, 403):
                    body = await self._body(resp)
                    detail = _detail(body) if isinstance(body, dict) else ""
                    raise TandoorAuthError(detail or f"HTTP {resp.status}")
                if resp.status in (301, 302, 303, 307, 308):
                    # The login page: the API is not where the URL says.
                    raise TandoorResponseError(resp.status, "redirected (is the URL Tandoor's?)")
                if resp.status == 204:
                    return None
                body = await self._body(resp)
                if resp.status >= 400:
                    raise TandoorResponseError(resp.status, _detail(body))
                return body
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            raise TandoorConnectionError(str(err) or type(err).__name__) from err

    @staticmethod
    async def _body(resp: aiohttp.ClientResponse) -> Any:
        """The answer as JSON when it is JSON (whatever its content type says), else its text, shortened."""
        text = await resp.text()
        if text.lstrip()[:1] in ("{", "["):
            try:
                return json.loads(text)
            except ValueError:
                pass
        return re.sub(r"\s+", " ", text)[:300]

    async def async_get_version(self) -> str | None:
        """Tandoor's version, from the OpenAPI description (it answers without a token)."""
        try:
            async with self._session.get(
                f"{self.url}/openapi/", timeout=TIMEOUT, allow_redirects=False
            ) as resp:
                if resp.status != 200:
                    return None
                head = (await resp.content.read(2048)).decode("utf-8", "replace")
        except (aiohttp.ClientError, asyncio.TimeoutError):
            return None
        match = re.search(r"version:\s*['\"]?[^\n(]*\(([^)\s]+)\)", head) or re.search(
            r"^\s+version:\s*['\"]?([0-9][^\s'\"]*)", head, re.MULTILINE
        )
        return match.group(1) if match else None

    async def _list(self, path: str, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        """Every item of a list, page after page (or the plain list when it is not paginated)."""
        items: list[dict[str, Any]] = []
        for page in range(1, MAX_PAGES + 1):
            body = await self._request(
                "GET", path, params={**(params or {}), "page": page, "page_size": PAGE_SIZE}
            )
            if isinstance(body, list):
                return body
            if not isinstance(body, dict):
                raise TandoorResponseError(200, "not a list")
            items.extend(body.get("results") or [])
            if not body.get("next"):
                break
        return items

    async def async_get_space(self) -> dict[str, Any]:
        """The token's space (id, name, recipe_count ...): checks the token too."""
        spaces = await self._list("/api/space/")
        if not spaces:
            raise TandoorResponseError(200, "no space for this token")
        return spaces[0]

    async def async_recipe_count(self) -> int:
        """How many recipes the space has."""
        body = await self._request("GET", "/api/recipe/", params={"page_size": 1})
        return int(body.get("count") or 0) if isinstance(body, dict) else 0

    async def async_search_recipes(self, query: str | None, limit: int = 10) -> list[dict[str, Any]]:
        """Recipes whose name (or Tandoor's search fields) match the query."""
        params: dict[str, Any] = {"page_size": limit}
        if query:
            params["query"] = query
        body = await self._request("GET", "/api/recipe/", params=params)
        return list(body.get("results") or []) if isinstance(body, dict) else []

    async def async_all_recipes(self) -> list[dict[str, Any]]:
        """Every recipe of the space, as Tandoor's list gives them (no steps)."""
        return await self._list("/api/recipe/")

    def media_url(self, url: str | None) -> str | None:
        """A Tandoor picture's address on this Tandoor: its /media/ path on the configured URL, whatever host Tandoor
        wrote in it. None for anything that is not under /media/, so no other address is ever fetched."""
        path = urlsplit(str(url or "")).path
        if not path.startswith("/media/") or ".." in path:
            return None
        return f"{self.url}{path}"

    async def async_get_media(self, url: str) -> tuple[bytes, str]:
        """A picture under Tandoor's /media/ (media_url's answer): its bytes and content type."""
        try:
            async with self._session.get(url, timeout=TIMEOUT, allow_redirects=False) as resp:
                if resp.status != 200:
                    raise TandoorResponseError(resp.status, "picture not found")
                content = b""
                async for chunk in resp.content.iter_chunked(65536):
                    content += chunk
                    if len(content) > IMAGE_MAX:
                        raise TandoorResponseError(413, "picture too large")
                return content, resp.content_type
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            raise TandoorConnectionError(str(err) or type(err).__name__) from err

    async def async_get_recipe(self, recipe_id: int) -> dict[str, Any]:
        """One recipe, with its steps and ingredients."""
        return await self._request("GET", f"/api/recipe/{recipe_id}/")

    async def async_meal_plans(self, start: date, end: date) -> list[dict[str, Any]]:
        """The meal plan entries from start to end (both included)."""
        return await self._list(
            "/api/meal-plan/", {"from_date": start.isoformat(), "to_date": end.isoformat()}
        )

    async def async_meal_types(self) -> list[dict[str, Any]]:
        """The meal types (Breakfast, Dinner ...), in Tandoor's order."""
        return await self._list("/api/meal-type/")

    async def async_create_meal_plan(self, payload: dict[str, Any]) -> dict[str, Any]:
        """A new meal plan entry."""
        return await self._request("POST", "/api/meal-plan/", json=payload)

    async def async_delete_meal_plan(self, plan_id: int) -> None:
        """Removes a meal plan entry."""
        await self._request("DELETE", f"/api/meal-plan/{plan_id}/")

    async def async_shopping_entries(self) -> list[dict[str, Any]]:
        """The shopping list: what is still to buy, and what was checked off recently."""
        return await self._list("/api/shopping-list-entry/")

    async def async_add_shopping_entry(
        self, food: str, amount: float = 0, unit: str | None = None
    ) -> dict[str, Any]:
        """A new shopping list entry."""
        payload: dict[str, Any] = {
            "food": {"name": food},
            "amount": amount,
            "unit": {"name": unit} if unit else None,
        }
        return await self._request("POST", "/api/shopping-list-entry/", json=payload)

    async def async_update_shopping_entry(self, entry_id: int, fields: dict[str, Any]) -> None:
        """Changes an entry (checked, food, amount)."""
        await self._request("PATCH", f"/api/shopping-list-entry/{entry_id}/", json=fields)

    async def async_delete_shopping_entry(self, entry_id: int) -> None:
        """Removes an entry."""
        await self._request("DELETE", f"/api/shopping-list-entry/{entry_id}/")

    async def async_pantry_entries(self) -> list[dict[str, Any]] | None:
        """What is in the pantry (Tandoor leaves out what is used up), or None before Tandoor 2.6, which has none."""
        try:
            return await self._list("/api/inventory-entry/")
        except TandoorResponseError as err:
            if err.status == 404:
                return None
            raise

    async def async_pantry_locations(self) -> list[dict[str, Any]]:
        """The pantry's locations (freezer, shelf ...)."""
        return await self._list("/api/inventory-location/")

    async def async_add_pantry_entry(self, payload: dict[str, Any]) -> dict[str, Any]:
        """A new pantry entry."""
        return await self._request("POST", "/api/inventory-entry/", json=payload)

    async def async_update_pantry_entry(self, entry_id: int, fields: dict[str, Any]) -> None:
        """Changes an entry (food, amount, unit, expiry date); an amount of 0 is used up."""
        await self._request("PATCH", f"/api/inventory-entry/{entry_id}/", json=fields)

    async def async_delete_pantry_entry(self, entry_id: int) -> None:
        """Removes an entry, with its history in Tandoor."""
        await self._request("DELETE", f"/api/inventory-entry/{entry_id}/")

    async def async_recipe_to_shopping(self, recipe_id: int, servings: float | None) -> None:
        """Adds a recipe's ingredients to the shopping list."""
        await self._request(
            "PUT",
            f"/api/recipe/{recipe_id}/shopping/",
            json={"ingredients": None, "servings": servings},
        )

    async def async_parse_ingredients(self, lines: list[str]) -> list[dict[str, Any]]:
        """Tandoor's own reading of ingredient lines ("2 cups flour"): amount, unit, food, note."""
        body = await self._request("POST", "/api/ingredient-parser/post/", json={"ingredients": lines})
        return list(body.get("ingredients") or []) if isinstance(body, dict) else []

    async def async_parse_source(
        self, *, url: str | None = None, data: str | None = None
    ) -> dict[str, Any]:
        """Tandoor's importer: reads a recipe from a web page, HTML or schema.org JSON, without saving it."""
        payload = {"url": url} if url else {"data": data}
        body = await self._request(
            "POST", "/api/recipe-from-source/", json=payload, timeout=IMPORT_TIMEOUT
        )
        if not isinstance(body, dict):
            raise TandoorResponseError(200, "the importer gave no recipe")
        if body.get("error"):
            raise TandoorResponseError(200, str(body.get("msg") or "the importer found no recipe"))
        return body

    async def async_create_recipe(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Saves a recipe."""
        return await self._request("POST", "/api/recipe/", json=payload)

    async def async_set_recipe_image(self, recipe_id: int, image_url: str) -> None:
        """Tandoor downloads the picture at image_url and sets it as the recipe's image."""
        await self._request(
            "PUT",
            f"/api/recipe/{recipe_id}/image/",
            form={"image_url": image_url},
            timeout=IMPORT_TIMEOUT,
        )
