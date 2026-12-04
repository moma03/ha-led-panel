"""HTTP view serving preview images."""

from __future__ import annotations

from aiohttp import web
from homeassistant.components.http import HomeAssistantView

from .const import DOMAIN


class PreviewView(HomeAssistantView):
    url = "/api/led_panel/preview/{key:.+}"
    name = "api:led_panel:preview"
    requires_auth = True

    async def get(self, request: web.Request, key: str) -> web.StreamResponse:
        hass = request.app["hass"]
        coordinator = hass.data.get(DOMAIN)
        entry = coordinator.previews.get(key) if coordinator else None
        if entry is None:
            return web.Response(status=404)
        data, mime, h = entry
        tile = next((t for t in coordinator.tiles if t["key"] == key), None)
        if tile and tile.get("preview_type"):
            mime = tile["preview_type"]
        etag = f'"{h}"'
        if request.headers.get("If-None-Match") == etag:
            return web.Response(status=304, headers={"ETag": etag})
        return web.Response(
            body=data,
            content_type=mime,
            headers={"Cache-Control": "private, max-age=86400", "ETag": etag},
        )
