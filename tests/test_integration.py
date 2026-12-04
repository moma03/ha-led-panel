"""Config flow + setup tests (need pytest-homeassistant-custom-component)."""

import asyncio
import json

from homeassistant.config_entries import SOURCE_USER
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_mqtt_message

from custom_components.led_panel.const import DOMAIN

CATALOG = [{"id": "art", "name": "Art", "topic": "nature",
            "subprograms": [{"id": "aurora", "name": "Aurora", "topic": "nature"}]}]
WEBP = b"RIFF\x00\x00\x00\x00WEBPVP8 data"


async def test_flow_creates_entry(hass, mqtt_mock):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"base_topic": "wall/"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {"base_topic": "wall"}


async def test_flow_single_instance(hass, mqtt_mock):
    MockConfigEntry(domain=DOMAIN, data={"base_topic": "display"}).add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "single_instance_allowed"


async def test_setup_state_services_unload(hass, mqtt_mock, hass_ws_client):
    entry = MockConfigEntry(domain=DOMAIN, data={"base_topic": "display"})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.services.has_service(DOMAIN, "start")

    async_fire_mqtt_message(hass, "display/programs", json.dumps(CATALOG))
    async_fire_mqtt_message(hass, "display/status", '{"state": "IDLE"}')
    async_fire_mqtt_message(hass, "display/current", '{"program": "art", "subprogram": "aurora"}')
    async_fire_mqtt_message(hass, "display/preview/art/aurora", WEBP)
    await hass.async_block_till_done()

    coordinator = hass.data[DOMAIN]
    assert coordinator.status == "IDLE"
    assert coordinator.previews["art/aurora"][1] == "image/webp"

    client = await hass_ws_client(hass)
    await client.send_json({"id": 1, "type": "led_panel/subscribe"})
    assert (await client.receive_json())["success"]
    snap = (await client.receive_json())["event"]
    assert snap["power"] is True and snap["status"] == "IDLE"
    tile = snap["tiles"][0]
    assert tile["key"] == "art/aurora" and tile["has_preview"] and tile["device_id"] is None
    assert tile["preview_url"].startswith("/api/led_panel/preview/art/aurora?v=")
    assert "authSig=" in tile["preview_url"]

    mqtt_mock.async_publish.reset_mock()
    await hass.services.async_call(DOMAIN, "start", {"program": "art", "subprogram": "aurora"}, blocking=True)
    mqtt_mock.async_publish.assert_called_with(
        "display/control/start", json.dumps({"program": "art", "subprogram": "aurora"}), 0, False)

    assert await hass.config_entries.async_unload(entry.entry_id)
    assert DOMAIN not in hass.data
    assert not hass.services.has_service(DOMAIN, "start")


async def test_start_from_off_powers_on_and_waits(hass, mqtt_mock):
    entry = MockConfigEntry(domain=DOMAIN, data={"base_topic": "display"})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    async_fire_mqtt_message(hass, "display/programs", json.dumps(CATALOG))
    async_fire_mqtt_message(hass, "display/status", '{"state": "OFF"}')
    await hass.async_block_till_done()

    task = hass.async_create_task(
        hass.services.async_call(DOMAIN, "start", {"program": "art", "subprogram": "aurora"}, blocking=True))
    for _ in range(10):  # not async_block_till_done: it would wait for the service task itself
        await asyncio.sleep(0)
    topics = [c.args[0] for c in mqtt_mock.async_publish.call_args_list]
    assert "display/control/power_on" in topics and "display/control/start" not in topics

    async_fire_mqtt_message(hass, "display/status", '{"state": "IDLE"}')
    await asyncio.wait_for(task, 5)
    topics = [c.args[0] for c in mqtt_mock.async_publish.call_args_list]
    assert topics[-1] == "display/control/start"
