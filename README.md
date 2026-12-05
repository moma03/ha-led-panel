# LED Panel for Home Assistant

A Home Assistant custom integration (`led_panel`) with a **gallery card** for an LED wall driven by
the [LED_Panel_Controller](../LED_Panel_Controller) "hub" over MQTT. Install it once and:

- the integration reads the program catalog and preview images from MQTT,
- serves the card and loads it automatically (no manual Lovelace resource),
- offers services to start, stop, shuffle and power the wall.

## Requirements

- Home Assistant 2024.6 or newer with the **MQTT integration** set up.
- The LED_Panel_Controller hub running against the **same MQTT broker** (branch with gallery previews:
  it publishes topics, `preview_*` fields and `display/preview/#`). Older hubs work, but without
  tabs/previews.

## Installation

### HACS (custom repository)

1. HACS -> three-dot menu -> *Custom repositories* -> add this repository's URL, category *Integration*.
2. Install **LED Panel**, restart Home Assistant.
3. Settings -> Devices & services -> *Add integration* -> **LED Panel** (optional: base topic, default `display`).

### Manual

Copy `custom_components/led_panel` into your HA `config/custom_components/`, restart, add the integration as above.

## Card

No resource setup needed. Add to a dashboard (Sections view recommended):

```yaml
type: custom:led-panel-gallery-card
title: LED Wall        # optional
rows: 2                # optional, visible gallery rows (a peek of the next row hints at scrolling)
topics:                # optional: order and labels of the tabs
  - { id: nature, name: Nature }
  - { id: motion, name: Space }
  - { id: info, name: Info }
```

| Option | Default | Description |
|---|---|---|
| `title` | `LED Wall` | Card title |
| `rows` | `2` | Gallery rows visible before scrolling |
| `topics` | auto | List of `{id, name}`; overrides tab order and labels. Topics not listed are appended |

Default tab order: nature, patterns, motion (labelled "Space"), info, tools, other topics alphabetically, then "Other".

Features: power On/Off, now playing with Stop / Shuffle (current tab) / Settings, tabbed preview gallery,
and a per-program settings view listing the entities of that program's own HA device (sliders, selects,
text, switches, buttons, sensors) with a link to the device page.

A hub program marked `gallery: picker` (e.g. a departure board whose subprograms are stations) is one tile
with a picker on it: choose the station there, tap the tile to start it; changing the station of what is
playing switches to it right away.

## Services

| Service | Fields | Behaviour |
|---|---|---|
| `led_panel.start` | `program`, `subprogram` (optional) | Powers on first if needed (waits up to 90 s for `IDLE`), then starts. A picker program without `subprogram` starts its first option |
| `led_panel.stop` | - | Stops the running program |
| `led_panel.power_on` | - | Powers the wall on |
| `led_panel.power_off` | - | Shuts the wall down (hub `shutdown`) |
| `led_panel.shuffle` | `topic` (optional) | Starts a random tile, optionally only from one topic (`other` = no topic) |

## MQTT topics (base topic `display`)

Read (subscribed): `display/programs`, `display/status`, `display/current`, `display/preview/#`.

Published: `display/control/power_on`, `display/control/start` (JSON `{"program": ..., "subprogram": ...}`),
`display/control/stop`, `display/control/shutdown` (empty payload for all but `start`).

The program's own controls are found via MQTT-discovered HA devices whose identifier equals the program id
(or is related by an `_` prefix, e.g. program `hvv` and device `hvv_display`).

## Development

- `python3 -m http.server 8765` in the repo root, then open `http://localhost:8765/dev/preview.html`
  (fake `hass`, light/dark toggle, no HA required).
- Tests: `python3 -m venv .venv && .venv/bin/pip install pytest-homeassistant-custom-component home-assistant-frontend && .venv/bin/pytest (Python 3.13)`.

## TODO

- Screenshots.
- License: the owner has to choose one (no LICENSE file yet).
