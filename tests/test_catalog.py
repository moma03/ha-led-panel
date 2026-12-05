"""Tests for the HA-independent catalog logic (loaded without importing homeassistant)."""

import importlib.util
import json
import random
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "catalog", Path(__file__).parent.parent / "custom_components" / "led_panel" / "catalog.py"
)
catalog = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(catalog)

CATALOG = [
    {"id": "art_nature", "name": "Nature", "topic": "nature", "preview": None, "preview_hash": None,
     "preview_type": None,
     "subprograms": [
         {"id": "aurora", "name": "Aurora", "topic": "nature", "preview": "display/preview/art_nature/aurora",
          "preview_hash": "abc", "preview_type": "image/webp"},
         {"id": "dunes", "name": "Dunes", "topic": None, "preview": None, "preview_hash": None,
          "preview_type": None}]},
    {"id": "stellwerk", "name": "Stellwerk", "topic": "info", "subprograms": []},
    {"id": "legacy", "name": "Legacy"},  # older hub: no topic/preview fields
]


def test_parse_catalog_tiles():
    tiles = catalog.parse_catalog(json.dumps(CATALOG))
    assert [t["key"] for t in tiles] == ["art_nature/aurora", "art_nature/dunes", "stellwerk", "legacy"]
    aurora = tiles[0]
    assert aurora["program"] == "art_nature" and aurora["subprogram"] == "aurora"
    assert aurora["preview_hash"] == "abc" and aurora["preview_type"] == "image/webp"
    assert tiles[1]["topic"] == "nature"  # inherits the program's topic
    assert tiles[2]["subprogram"] is None
    legacy = tiles[3]
    assert legacy["topic"] is None and legacy["preview"] is None and legacy["preview_hash"] is None


def test_parse_catalog_invalid():
    for bad in (None, "", b"", "not json", "{}", "[1, 2]", '[{"name": "no id"}]'):
        assert catalog.parse_catalog(bad) == []


def test_keys():
    assert catalog.tile_key("a", "b") == "a/b"
    assert catalog.tile_key("a", None) == "a"
    assert catalog.split_key("a/b") == ("a", "b")
    assert catalog.split_key("a") == ("a", None)


def test_preview_key_from_topic():
    f = catalog.preview_key_from_topic
    assert f("display/preview/art_nature/aurora", "display") == "art_nature/aurora"
    assert f("display/preview/stellwerk", "display") == "stellwerk"
    assert f("display/preview/", "display") is None
    assert f("display/status", "display") is None
    assert f("wall/preview/x", "wall/") == "x"


def test_order_topics():
    assert catalog.order_topics(["tools", None, "nature", "zeta", "motion", "alpha"]) == [
        "nature", "motion", "tools", "alpha", "zeta", "other"]
    assert catalog.order_topics([]) == []


def test_topic_label():
    assert catalog.topic_label("motion") == "Space"
    assert catalog.topic_label("nature") == "Nature"
    assert catalog.topic_label("my_topic") == "My topic"


def test_status_and_current():
    assert catalog.parse_status('{"state": "RUNNING"}') == "RUNNING"
    assert catalog.parse_status("garbage") is None
    assert catalog.parse_status("") is None
    assert catalog.parse_current('{"program": "a", "subprogram": null}') == {"program": "a", "subprogram": None}
    assert catalog.parse_current("") == {"program": None, "subprogram": None}
    assert catalog.is_powered("IDLE") and catalog.is_powered("POWERING_ON")
    assert not catalog.is_powered("OFF") and not catalog.is_powered(None)
    assert not catalog.is_powered("SHUTTING_DOWN")


def test_sniff_mime():
    assert catalog.sniff_mime(b"RIFF\x00\x00\x00\x00WEBPVP8 ") == "image/webp"
    assert catalog.sniff_mime(b"GIF89a....") == "image/gif"
    assert catalog.sniff_mime(b"\x89PNG\r\n\x1a\n") == "image/png"
    assert catalog.sniff_mime(b"\xff\xd8\xff\xe0") == "image/jpeg"
    assert catalog.sniff_mime(b"zzz") == "application/octet-stream"


def test_pick_shuffle():
    tiles = catalog.parse_catalog(json.dumps(CATALOG))
    rng = random.Random(1)
    for _ in range(20):
        assert catalog.pick_shuffle(tiles, "nature", "art_nature/aurora", rng)["key"] == "art_nature/dunes"
        assert catalog.pick_shuffle(tiles, "other", None, rng)["key"] == "legacy"
    assert catalog.pick_shuffle(tiles, "nope") is None
    assert catalog.pick_shuffle(tiles, None) is not None


def test_find_program_device():
    devs = [("r1", ["led_display_controller"]), ("r2", ["hvv_display"]), ("r3", ["aurora"])]
    assert catalog.find_program_device("aurora", devs) == "r3"
    assert catalog.find_program_device("hvv", devs) == "r2"
    assert catalog.find_program_device("hvv_display", devs) == "r2"
    assert catalog.find_program_device("fire", devs) is None
    assert catalog.find_program_device("hv", devs) is None


PICKER = json.dumps([
    {"id": "trains", "name": "Trains", "topic": "info", "gallery": "picker",
     "preview": "display/preview/trains", "preview_hash": "x", "preview_type": "image/webp",
     "subprograms": [{"id": "8000297", "name": "Paderborn Hbf"}, {"id": "8002549", "name": "Hamburg Hbf"}]},
    {"id": "art", "name": "Art", "subprograms": [{"id": "fire", "name": "Fire"}]},
])


def test_picker_program_is_one_tile():
    tiles = catalog.parse_catalog(PICKER)
    assert [t["key"] for t in tiles] == ["trains", "art/fire"]
    trains = tiles[0]
    assert trains["subprogram"] is None and trains["preview"] == "display/preview/trains"
    assert [o["name"] for o in trains["options"]] == ["Paderborn Hbf", "Hamburg Hbf"]
    assert "options" not in tiles[1]


def test_find_tile_and_defaults():
    tiles = catalog.parse_catalog(PICKER)
    assert catalog.find_tile(tiles, "trains", "8002549")["key"] == "trains"
    assert catalog.find_tile(tiles, "trains", None)["key"] == "trains"
    assert catalog.find_tile(tiles, "trains", "nope") is None
    assert catalog.find_tile(tiles, "art", "fire")["key"] == "art/fire"
    assert catalog.find_tile(tiles, "art", None) is None
    assert catalog.default_subprogram(tiles[0]) == "8000297"
    assert catalog.default_subprogram(tiles[1]) == "fire"
    assert catalog.default_subprogram(tiles[0], random.Random(1), pick_random=True) in {"8000297", "8002549"}
    assert catalog.current_tile_key(tiles, "trains", "8002549") == "trains"
    assert catalog.current_tile_key(tiles, None, None) is None
