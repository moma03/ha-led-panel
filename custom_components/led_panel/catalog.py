"""Pure logic for the LED Panel catalog (no Home Assistant imports)."""

from __future__ import annotations

import hashlib
import json
import random
from collections.abc import Iterable
from typing import Any

DEFAULT_TOPIC_ORDER = ["nature", "patterns", "motion", "info", "tools"]
TOPIC_LABELS = {"motion": "Space"}
OTHER_TOPIC = "other"
# Hub program option `gallery: picker`: one tile, its subprograms picked on it.
GALLERY_PICKER = "picker"

# Hub states (led_controller/commands.py)
OFF_STATES = {"OFF", "SHUTTING_DOWN"}
BUSY_STATES = {"POWERING_ON", "STARTING", "STOPPING"}


def tile_key(program: str, subprogram: str | None) -> str:
    return f"{program}/{subprogram}" if subprogram else program


def split_key(key: str) -> tuple[str, str | None]:
    program, _, sub = key.partition("/")
    return program, (sub or None)


def preview_key_from_topic(topic: str, base_topic: str) -> str | None:
    """`display/preview/a/b` -> `a/b`; None if not a preview topic."""
    prefix = f"{base_topic.strip('/')}/preview/"
    if not topic.startswith(prefix):
        return None
    key = topic[len(prefix):].strip("/")
    return key or None


def _opt_str(value: Any) -> str | None:
    return value if isinstance(value, str) and value else None


def parse_catalog(payload: str | bytes | None) -> list[dict[str, Any]]:
    """Normalize the hub's `programs` JSON into gallery tiles.

    Older hubs omit topic/preview fields: those become None.
    Returns [] on invalid input.
    """
    if payload is None or payload == "" or payload == b"":
        return []
    try:
        data = json.loads(payload)
    except (ValueError, TypeError):
        return []
    if not isinstance(data, list):
        return []

    tiles: list[dict[str, Any]] = []
    for prog in data:
        if not isinstance(prog, dict) or not _opt_str(prog.get("id")):
            continue
        pid = prog["id"]
        subs = [s for s in (prog.get("subprograms") or []) if isinstance(s, dict) and _opt_str(s.get("id"))]
        if subs and prog.get("gallery") == GALLERY_PICKER:
            tile = _tile(pid, None, prog, prog)
            tile["options"] = [{"id": s["id"], "name": _opt_str(s.get("name")) or s["id"]} for s in subs]
            tiles.append(tile)
        elif subs:
            for sub in subs:
                tiles.append(_tile(pid, sub["id"], sub, prog))
        else:
            tiles.append(_tile(pid, None, prog, prog))
    return tiles


def find_tile(tiles: Iterable[dict], program: str, subprogram: str | None) -> dict | None:
    """The tile that starts program/subprogram: a picker tile covers all its options."""
    for tile in tiles:
        if tile["program"] != program:
            continue
        options = tile.get("options")
        if options is not None:
            if subprogram is None or any(o["id"] == subprogram for o in options):
                return tile
        elif tile["subprogram"] == subprogram:
            return tile
    return None


def default_subprogram(tile: dict, rng: random.Random | None = None, pick_random: bool = False) -> str | None:
    """Subprogram to start a tile with: its own, else the first (or a random) option."""
    options = tile.get("options")
    if not options:
        return tile["subprogram"]
    return (rng or random).choice(options)["id"] if pick_random else options[0]["id"]


def current_tile_key(tiles: Iterable[dict], program: str | None, subprogram: str | None) -> str | None:
    if not program:
        return None
    tile = find_tile(tiles, program, subprogram)
    return tile["key"] if tile else tile_key(program, subprogram)


def _tile(pid: str, sid: str | None, item: dict, parent: dict) -> dict[str, Any]:
    return {
        "key": tile_key(pid, sid),
        "program": pid,
        "subprogram": sid,
        "name": _opt_str(item.get("name")) or sid or pid,
        "topic": _opt_str(item.get("topic")) or _opt_str(parent.get("topic")),
        "preview": _opt_str(item.get("preview")),
        "preview_hash": _opt_str(item.get("preview_hash")),
        "preview_type": _opt_str(item.get("preview_type")),
    }


def order_topics(topics: Iterable[str | None]) -> list[str]:
    """Default tab order: known topics, other topics alphabetically, then 'other'."""
    present = {t for t in topics if t}
    has_other = any(t is None for t in topics)
    ordered = [t for t in DEFAULT_TOPIC_ORDER if t in present]
    ordered += sorted(present - set(DEFAULT_TOPIC_ORDER))
    if has_other:
        ordered.append(OTHER_TOPIC)
    return ordered


def topic_label(topic: str) -> str:
    return TOPIC_LABELS.get(topic) or topic.replace("_", " ").capitalize()


def sniff_mime(data: bytes) -> str:
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    return "application/octet-stream"


def content_hash(data: bytes) -> str:
    return hashlib.sha1(data).hexdigest()[:10]  # noqa: S324 - cache key only


def parse_status(payload: str | bytes | None) -> str | None:
    if not payload:
        return None
    try:
        data = json.loads(payload)
    except (ValueError, TypeError):
        return None
    state = data.get("state") if isinstance(data, dict) else None
    return state if isinstance(state, str) else None


def parse_current(payload: str | bytes | None) -> dict[str, str | None]:
    empty = {"program": None, "subprogram": None}
    if not payload:
        return empty
    try:
        data = json.loads(payload)
    except (ValueError, TypeError):
        return empty
    if not isinstance(data, dict):
        return empty
    return {"program": _opt_str(data.get("program")), "subprogram": _opt_str(data.get("subprogram"))}


def is_powered(status: str | None) -> bool:
    return status is not None and status not in OFF_STATES


def pick_shuffle(tiles: list[dict], topic: str | None, current_key: str | None = None,
                 rng: random.Random | None = None) -> dict | None:
    """Random tile (optionally restricted to a topic), avoiding the current one if possible."""
    pool = [t for t in tiles if topic is None or (t.get("topic") or OTHER_TOPIC) == topic]
    if len(pool) > 1:
        pool = [t for t in pool if t["key"] != current_key]
    if not pool:
        return None
    return (rng or random).choice(pool)


def find_program_device(program_id: str, devices: Iterable[tuple[str, Iterable[str]]]) -> str | None:
    """Pick the HA device (registry id) holding a program's own controls.

    `devices` = (registry_id, mqtt identifier strings). Identifiers are the
    program's manifest `device.id`: either equal to the program id or related to it
    by a `_` boundary prefix (program `hvv` <-> device `hvv_display`).
    """
    best: tuple[int, str] | None = None
    for reg_id, idents in devices:
        for ident in idents:
            if ident == program_id:
                return reg_id
            if ident.startswith(program_id + "_") or program_id.startswith(ident + "_"):
                score = min(len(ident), len(program_id))
                if best is None or score > best[0]:
                    best = (score, reg_id)
    return best[1] if best else None
