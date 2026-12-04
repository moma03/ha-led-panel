"""Config flow for LED Panel."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.components import mqtt
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult

from .const import CONF_BASE_TOPIC, DEFAULT_BASE_TOPIC, DOMAIN


class LedPanelConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")
        if not await mqtt.async_wait_for_mqtt_client(self.hass):
            return self.async_abort(reason="mqtt_required")
        if user_input is not None:
            base = user_input.get(CONF_BASE_TOPIC, DEFAULT_BASE_TOPIC).strip().strip("/") or DEFAULT_BASE_TOPIC
            return self.async_create_entry(title="LED Panel", data={CONF_BASE_TOPIC: base})
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Optional(CONF_BASE_TOPIC, default=DEFAULT_BASE_TOPIC): str}),
        )
