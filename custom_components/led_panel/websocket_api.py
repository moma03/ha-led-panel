"""Websocket API for the gallery card."""

from __future__ import annotations

from datetime import timedelta

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.components.http.auth import async_sign_path
from homeassistant.core import HomeAssistant, callback

from .const import DOMAIN


@callback
def async_register(hass: HomeAssistant) -> None:
    websocket_api.async_register_command(hass, ws_subscribe)


@websocket_api.websocket_command({vol.Required("type"): "led_panel/subscribe"})
@callback
def ws_subscribe(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict) -> None:
    coordinator = hass.data.get(DOMAIN)
    if coordinator is None:
        connection.send_error(msg["id"], "not_loaded", "LED Panel is not set up")
        return

    def sign(path: str) -> str:
        return async_sign_path(
            hass, path, timedelta(days=1), refresh_token_id=connection.refresh_token_id
        )

    @callback
    def send_snapshot() -> None:
        connection.send_message(websocket_api.event_message(msg["id"], coordinator.snapshot(sign)))

    remove = coordinator.add_listener(send_snapshot)

    @callback
    def unsub() -> None:
        remove()

    connection.subscriptions[msg["id"]] = unsub
    connection.send_result(msg["id"])
    send_snapshot()
