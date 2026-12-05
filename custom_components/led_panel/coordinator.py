"""Holds hub state read from MQTT and sends hub commands."""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Callable
from typing import Any

from homeassistant.components import mqtt
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import device_registry as dr

from . import catalog
from .const import START_TIMEOUT

_LOGGER = logging.getLogger(__name__)

SNAPSHOT_DEBOUNCE = 0.2  # seconds; previews arrive in bursts


class LedPanelCoordinator:
    """Subscribes to the hub's retained topics and keeps their latest values."""

    def __init__(self, hass: HomeAssistant, base_topic: str) -> None:
        self.hass = hass
        self.base = base_topic.strip("/")
        self.tiles: list[dict[str, Any]] = []
        self.status: str | None = None
        self.current: dict[str, str | None] = {"program": None, "subprogram": None}
        self.previews: dict[str, tuple[bytes, str, str]] = {}  # key -> (bytes, mime, hash)
        self._listeners: list[Callable[[], None]] = []
        self._unsubs: list[CALLBACK_TYPE] = []
        self._status_waiters: list[tuple[Callable[[str | None], bool], asyncio.Future]] = []
        self._debounce: asyncio.TimerHandle | None = None

    # -- lifecycle ---------------------------------------------------------

    async def async_start(self) -> None:
        b = self.base
        subs = [
            (f"{b}/programs", self._on_programs, "utf-8"),
            (f"{b}/status", self._on_status, "utf-8"),
            (f"{b}/current", self._on_current, "utf-8"),
            (f"{b}/preview/#", self._on_preview, None),
        ]
        for topic, handler, encoding in subs:
            self._unsubs.append(await mqtt.async_subscribe(self.hass, topic, handler, 0, encoding=encoding))

    @callback
    def async_shutdown(self) -> None:
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()
        if self._debounce:
            self._debounce.cancel()
        for _, fut in self._status_waiters:
            if not fut.done():
                fut.cancel()
        self._status_waiters.clear()
        self._listeners.clear()

    # -- message handlers --------------------------------------------------

    @callback
    def _on_programs(self, msg) -> None:
        self.tiles = catalog.parse_catalog(msg.payload)
        self._changed()

    @callback
    def _on_status(self, msg) -> None:
        self.status = catalog.parse_status(msg.payload)
        for pred, fut in list(self._status_waiters):
            if not fut.done() and pred(self.status):
                fut.set_result(self.status)
        self._changed()

    @callback
    def _on_current(self, msg) -> None:
        self.current = catalog.parse_current(msg.payload)
        self._changed()

    @callback
    def _on_preview(self, msg) -> None:
        key = catalog.preview_key_from_topic(msg.topic, self.base)
        if key is None:
            return
        data = msg.payload
        if isinstance(data, str):
            data = data.encode()
        if not data:
            self.previews.pop(key, None)
        else:
            self.previews[key] = (bytes(data), catalog.sniff_mime(data), catalog.content_hash(data))
        self._changed()

    # -- listeners / snapshot ----------------------------------------------

    @callback
    def add_listener(self, listener: Callable[[], None]) -> CALLBACK_TYPE:
        self._listeners.append(listener)

        @callback
        def remove() -> None:
            if listener in self._listeners:
                self._listeners.remove(listener)

        return remove

    @callback
    def _changed(self) -> None:
        if self._debounce is not None:
            return
        self._debounce = self.hass.loop.call_later(SNAPSHOT_DEBOUNCE, self._flush)

    @callback
    def _flush(self) -> None:
        self._debounce = None
        for listener in list(self._listeners):
            listener()

    def preview_for(self, tile: dict[str, Any]) -> tuple[bytes, str, str] | None:
        """(bytes, mime, hash) for a tile if its image has arrived."""
        entry = self.previews.get(tile["key"])
        if entry is None:
            return None
        data, mime, h = entry
        return data, tile.get("preview_type") or mime, tile.get("preview_hash") or h

    def _device_ids(self) -> dict[str, str | None]:
        """program id -> registry id of the program's own controls device."""
        registry = dr.async_get(self.hass)
        devices = []
        for device in registry.devices.values():
            idents = [i[1] for i in device.identifiers if i[0] == "mqtt"]
            if not idents or "led_display_controller" in idents:
                continue
            devices.append((device.id, idents))
        return {
            pid: catalog.find_program_device(pid, devices)
            for pid in {t["program"] for t in self.tiles}
        }

    @callback
    def snapshot(self, sign: Callable[[str], str]) -> dict[str, Any]:
        """The websocket payload. `sign` maps a preview path to a signed URL."""
        device_ids = self._device_ids() if self.tiles else {}
        out = []
        for tile in self.tiles:
            preview = self.preview_for(tile)
            out.append({
                "key": tile["key"],
                "program": tile["program"],
                "subprogram": tile["subprogram"],
                "name": tile["name"],
                "topic": tile["topic"],
                "has_preview": preview is not None,
                "preview_hash": preview[2] if preview else None,
                "preview_url": sign(f"/api/led_panel/preview/{tile['key']}?v={preview[2]}") if preview else None,
                "device_id": device_ids.get(tile["program"]),
                "options": tile.get("options"),
            })
        return {
            "tiles": out,
            "status": self.status,
            "current": dict(self.current),
            "power": catalog.is_powered(self.status),
        }

    # -- commands ----------------------------------------------------------

    async def _publish(self, name: str, payload: dict | None = None) -> None:
        body = json.dumps(payload) if payload is not None else ""
        await mqtt.async_publish(self.hass, f"{self.base}/control/{name}", body, 0, False)

    async def _wait_status(self, predicate: Callable[[str | None], bool], timeout: float) -> None:
        if predicate(self.status):
            return
        fut: asyncio.Future = self.hass.loop.create_future()
        entry = (predicate, fut)
        self._status_waiters.append(entry)
        try:
            await asyncio.wait_for(fut, timeout)
        except TimeoutError as err:
            raise HomeAssistantError(
                f"LED panel did not become ready within {timeout:.0f}s (status: {self.status})"
            ) from err
        finally:
            if entry in self._status_waiters:
                self._status_waiters.remove(entry)

    async def async_power_on(self) -> None:
        await self._publish("power_on")

    async def async_power_off(self) -> None:
        await self._publish("shutdown")

    async def async_stop_program(self) -> None:
        await self._publish("stop")

    async def async_start_program(self, program: str, subprogram: str | None = None) -> None:
        """Start a program; powers on and waits for IDLE first when needed."""
        ready = {"IDLE", "RUNNING", "ERROR"}
        if self.status == "SHUTTING_DOWN":
            await self._wait_status(lambda s: s == "OFF", START_TIMEOUT)
        if self.status in (None, "OFF"):
            await self.async_power_on()
        if self.status in (None, "OFF", "POWERING_ON", "STARTING", "STOPPING"):
            await self._wait_status(lambda s: s in ready, START_TIMEOUT)
        await self._publish("start", {"program": program, "subprogram": subprogram})

    async def async_shuffle(self, topic: str | None = None) -> None:
        cur = catalog.current_tile_key(self.tiles, self.current["program"], self.current["subprogram"])
        tile = catalog.pick_shuffle(self.tiles, topic, cur)
        if tile is None:
            raise ServiceValidationError("No program available to shuffle")
        await self.async_start_program(tile["program"], catalog.default_subprogram(tile, pick_random=True))
