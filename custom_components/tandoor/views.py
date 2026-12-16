"""The recipe pictures the recipe picker card shows, as small thumbnails, through Home Assistant.

The browser gets them from Home Assistant (signed in, as any API call), not from Tandoor: they show wherever Home
Assistant does, even where Tandoor cannot be reached. Only a recipe's own picture is fetched, and only from the
configured Tandoor's /media/ (api.TandoorClient.media_url).

Copyright (c) 2026 Cassar & Son Industries L.L.C.
SPDX-License-Identifier: GPL-3.0-or-later
"""

from __future__ import annotations

from http import HTTPStatus
import io

from aiohttp import web

from homeassistant.components.http import HomeAssistantView
from homeassistant.core import HomeAssistant

from .api import TandoorError
from .const import DOMAIN, IMAGE_URL, LOGGER

THUMBNAILS_KEPT = 200
SIZES = (64, 640)
DEFAULT_SIZE = 160


def _thumbnail(content: bytes, size: int) -> tuple[bytes, str] | None:
    """A JPEG at most size × size (twice that, for sharp pictures on high-density screens); None without Pillow or
    for a picture it cannot read, and the picture is then sent as it is."""
    try:
        from PIL import Image, ImageOps  # noqa: PLC0415 (Home Assistant's own, but not a declared requirement)
    except ImportError:
        return None
    try:
        with Image.open(io.BytesIO(content)) as image:
            image = ImageOps.exif_transpose(image)
            image.thumbnail((size * 2, size * 2))
            out = io.BytesIO()
            image.convert("RGB").save(out, "JPEG", quality=82, optimize=True)
            return out.getvalue(), "image/jpeg"
    except (OSError, ValueError):
        return None


class TandoorImageView(HomeAssistantView):
    """GET /api/tandoor/image/<entry_id>/<recipe_id>?size=160: one recipe's picture."""

    url = IMAGE_URL
    name = "api:tandoor:image"
    requires_auth = True

    async def get(self, request: web.Request, entry_id: str, recipe_id: str) -> web.Response:
        hass: HomeAssistant = request.app["hass"]
        entry = hass.config_entries.async_get_entry(entry_id)
        if entry is None or entry.domain != DOMAIN or not hasattr(entry, "runtime_data") or not recipe_id.isdigit():
            return web.Response(status=HTTPStatus.NOT_FOUND)
        try:
            size = min(max(int(request.query.get("size", DEFAULT_SIZE)), SIZES[0]), SIZES[1])
        except ValueError:
            size = DEFAULT_SIZE
        runtime = entry.runtime_data
        key = (int(recipe_id), size)
        if key in runtime.thumbnails:
            runtime.thumbnails.move_to_end(key)
            content, kind = runtime.thumbnails[key]
            return _picture(content, kind)
        try:
            if key[0] not in runtime.images:
                runtime.images[key[0]] = (await runtime.client.async_get_recipe(key[0])).get("image") or None
            url = runtime.client.media_url(runtime.images[key[0]])
            if url is None:
                return web.Response(status=HTTPStatus.NOT_FOUND)
            content, kind = await runtime.client.async_get_media(url)
        except TandoorError as err:
            LOGGER.debug("No picture for recipe %s: %s", recipe_id, err)
            return web.Response(status=HTTPStatus.NOT_FOUND)
        if not kind.startswith("image/"):
            return web.Response(status=HTTPStatus.NOT_FOUND)
        small = await hass.async_add_executor_job(_thumbnail, content, size)
        content, kind = small or (content, kind)
        runtime.thumbnails[key] = (content, kind)
        while len(runtime.thumbnails) > THUMBNAILS_KEPT:
            runtime.thumbnails.popitem(last=False)
        return _picture(content, kind)


def _picture(content: bytes, kind: str) -> web.Response:
    return web.Response(
        body=content, content_type=kind, headers={"Cache-Control": "private, max-age=86400"}
    )
