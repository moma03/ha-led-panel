"""LED Panel: gallery card + services for an MQTT-controlled LED wall."""

from __future__ import annotations

import logging
from pathlib import Path

import voluptuous as vol
from homeassistant.components.frontend import add_extra_js_url, remove_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv

from . import catalog, websocket_api
from .const import CARD_FILENAME, CARD_URL, CONF_BASE_TOPIC, DEFAULT_BASE_TOPIC, DOMAIN, VERSION
from .coordinator import LedPanelCoordinator
from .http_view import PreviewView

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

_STATIC_KEY = f"{DOMAIN}_static_registered"
SERVICES = ("start", "stop", "power_on", "power_off", "shuffle")


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    coordinator = LedPanelCoordinator(hass, entry.data.get(CONF_BASE_TOPIC, DEFAULT_BASE_TOPIC))
    hass.data[DOMAIN] = coordinator
    await coordinator.async_start()

    # Registered once per HA run: routes/views cannot be removed again.
    if not hass.data.get(_STATIC_KEY):
        www = Path(__file__).parent / "www" / CARD_FILENAME
        await hass.http.async_register_static_paths([StaticPathConfig(CARD_URL, str(www), False)])
        hass.http.register_view(PreviewView())
        websocket_api.async_register(hass)
        hass.data[_STATIC_KEY] = True
    add_extra_js_url(hass, f"{CARD_URL}?v={VERSION}")

    _register_services(hass)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    remove_extra_js_url(hass, f"{CARD_URL}?v={VERSION}")
    for name in SERVICES:
        hass.services.async_remove(DOMAIN, name)
    coordinator: LedPanelCoordinator | None = hass.data.pop(DOMAIN, None)
    if coordinator:
        coordinator.async_shutdown()
    return True


def _register_services(hass: HomeAssistant) -> None:
    def coord() -> LedPanelCoordinator:
        c = hass.data.get(DOMAIN)
        if c is None:
            raise ServiceValidationError("LED Panel is not set up")
        return c

    async def start(call: ServiceCall) -> None:
        c = coord()
        program, sub = call.data["program"], call.data.get("subprogram")
        tile = catalog.find_tile(c.tiles, program, sub)
        if c.tiles and tile is None:
            raise ServiceValidationError(f"Unknown program {program}/{sub or ''}")
        if sub is None and tile is not None:
            sub = catalog.default_subprogram(tile)
        await c.async_start_program(program, sub)

    async def stop(call: ServiceCall) -> None:
        await coord().async_stop_program()

    async def power_on(call: ServiceCall) -> None:
        await coord().async_power_on()

    async def power_off(call: ServiceCall) -> None:
        await coord().async_power_off()

    async def shuffle(call: ServiceCall) -> None:
        await coord().async_shuffle(call.data.get("topic"))

    hass.services.async_register(
        DOMAIN, "start", start,
        vol.Schema({vol.Required("program"): cv.string, vol.Optional("subprogram"): cv.string}),
    )
    hass.services.async_register(DOMAIN, "stop", stop)
    hass.services.async_register(DOMAIN, "power_on", power_on)
    hass.services.async_register(DOMAIN, "power_off", power_off)
    hass.services.async_register(DOMAIN, "shuffle", shuffle, vol.Schema({vol.Optional("topic"): cv.string}))
