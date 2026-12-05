"""Constants for LED Panel."""

DOMAIN = "led_panel"
VERSION = "0.2.1"

CONF_BASE_TOPIC = "base_topic"
DEFAULT_BASE_TOPIC = "display"

CARD_FILENAME = "led-panel-gallery-card.js"
CARD_URL = f"/{DOMAIN}/{CARD_FILENAME}"
PREVIEW_URL_PREFIX = f"/api/{DOMAIN}/preview/"

START_TIMEOUT = 90  # seconds to wait for the hub to become IDLE before start
