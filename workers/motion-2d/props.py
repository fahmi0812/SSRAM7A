#!/usr/bin/env python3
"""Reusable vector props for the 2D / 2.5D studio."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROPS_PATH = ROOT / "props.json"


def load_props(path: Path | None = None) -> dict:
    raw = json.loads((path or PROPS_PATH).read_text(encoding="utf-8"))
    items = raw.get("props") or raw
    if isinstance(items, list):
        by_id = {p["id"]: p for p in items}
    else:
        by_id = dict(items)
    return {"version": raw.get("version", 1), "props": by_id, "count": len(by_id)}


def prop_ids(path: Path | None = None) -> set[str]:
    return set(load_props(path)["props"])


def svg_for(prop_id: str, x: float = 0, y: float = 0, scale: float = 1.0) -> str:
    lib = load_props()["props"]
    if prop_id not in lib:
        raise KeyError(prop_id)
    body = lib[prop_id]["svg"]
    return f'<g id="prop-{prop_id}" transform="translate({x},{y}) scale({scale})">{body}</g>'


def draw_prop(draw, prop_id: str, x: float, y: float, scale: float = 1.0, fill=(30, 41, 59)) -> None:
    """Rasterize a prop with Pillow ImageDraw primitives."""
    s = scale
    ink = fill
    accent = (37, 99, 235)
    warn = (220, 38, 38)
    gold = (202, 138, 4)
    green = (22, 163, 74)

    def r(v):
        return v * s

    if prop_id == "laptop":
        draw.rounded_rectangle([x, y, x + r(54), y + r(34)], radius=3, outline=ink, width=2)
        draw.rectangle([x - r(4), y + r(34), x + r(58), y + r(40)], outline=ink, width=2)
    elif prop_id == "phone":
        draw.rounded_rectangle([x, y, x + r(18), y + r(32)], radius=3, outline=ink, width=2)
        draw.ellipse([x + r(7), y + r(26), x + r(11), y + r(30)], outline=ink)
    elif prop_id == "whiteboard":
        draw.rectangle([x, y, x + r(70), y + r(44)], outline=ink, width=2)
        draw.line([x + r(8), y + r(12), x + r(50), y + r(12)], fill=accent, width=2)
        draw.line([x + r(8), y + r(22), x + r(40), y + r(22)], fill=ink, width=2)
    elif prop_id == "chart":
        draw.line([x, y + r(40), x, y, x + r(50), y + r(40), x, y + r(40)], fill=ink, width=2)
        draw.rectangle([x + r(8), y + r(22), x + r(16), y + r(40)], fill=accent)
        draw.rectangle([x + r(20), y + r(12), x + r(28), y + r(40)], fill=green)
        draw.rectangle([x + r(32), y + r(18), x + r(40), y + r(40)], fill=gold)
    elif prop_id == "lightbulb":
        draw.ellipse([x, y, x + r(22), y + r(22)], outline=gold, width=2)
        draw.rectangle([x + r(7), y + r(22), x + r(15), y + r(28)], outline=ink, width=2)
    elif prop_id == "coffee":
        draw.rectangle([x, y + r(8), x + r(20), y + r(26)], outline=ink, width=2)
        draw.arc([x + r(18), y + r(12), x + r(28), y + r(24)], 270, 90, fill=ink, width=2)
    elif prop_id == "megaphone":
        draw.polygon([(x, y + r(10)), (x + r(18), y), (x + r(18), y + r(24)), (x, y + r(16))], outline=ink)
        draw.rectangle([x - r(6), y + r(10), x, y + r(16)], outline=ink, width=2)
    elif prop_id == "rocket":
        draw.polygon([(x + r(10), y), (x + r(20), y + r(28)), (x, y + r(28))], outline=ink)
        draw.polygon([(x, y + r(28)), (x + r(6), y + r(36)), (x + r(10), y + r(28))], fill=warn)
    elif prop_id == "coin":
        draw.ellipse([x, y, x + r(22), y + r(22)], outline=gold, width=2)
        draw.ellipse([x + r(5), y + r(5), x + r(17), y + r(17)], outline=gold, width=1)
    elif prop_id == "trophy":
        draw.rectangle([x + r(6), y, x + r(22), y + r(16)], outline=gold, width=2)
        draw.rectangle([x + r(11), y + r(16), x + r(17), y + r(24)], fill=gold)
        draw.rectangle([x + r(6), y + r(24), x + r(22), y + r(28)], fill=gold)
    elif prop_id == "clock":
        draw.ellipse([x, y, x + r(26), y + r(26)], outline=ink, width=2)
        draw.line([x + r(13), y + r(13), x + r(13), y + r(6)], fill=ink, width=2)
        draw.line([x + r(13), y + r(13), x + r(20), y + r(13)], fill=ink, width=2)
    elif prop_id == "calendar":
        draw.rectangle([x, y, x + r(28), y + r(26)], outline=ink, width=2)
        draw.rectangle([x, y, x + r(28), y + r(8)], fill=warn)
    elif prop_id == "speech_bubble":
        draw.rounded_rectangle([x, y, x + r(46), y + r(24)], radius=6, outline=ink, width=2)
        draw.polygon([(x + r(10), y + r(24)), (x + r(16), y + r(24)), (x + r(8), y + r(32))], fill=ink)
    elif prop_id == "thought_bubble":
        draw.ellipse([x, y, x + r(36), y + r(22)], outline=ink, width=2)
        draw.ellipse([x + r(4), y + r(24), x + r(12), y + r(32)], outline=ink, width=2)
        draw.ellipse([x, y + r(34), x + r(6), y + r(40)], outline=ink, width=1)
    elif prop_id == "arrow":
        draw.line([x, y + r(8), x + r(28), y + r(8)], fill=accent, width=3)
        draw.polygon([(x + r(28), y + r(2)), (x + r(38), y + r(8)), (x + r(28), y + r(14))], fill=accent)
    elif prop_id == "checkmark":
        draw.line([x, y + r(12), x + r(8), y + r(20), x + r(22), y], fill=green, width=3)
    elif prop_id == "warning":
        draw.polygon([(x + r(12), y), (x + r(24), y + r(22)), (x, y + r(22))], outline=warn)
        draw.line([x + r(12), y + r(8), x + r(12), y + r(14)], fill=warn, width=2)
    elif prop_id == "camera":
        draw.rectangle([x, y + r(6), x + r(32), y + r(24)], outline=ink, width=2)
        draw.ellipse([x + r(10), y + r(9), x + r(22), y + r(21)], outline=ink, width=2)
    elif prop_id == "mic":
        draw.rounded_rectangle([x + r(6), y, x + r(16), y + r(18)], radius=4, outline=ink, width=2)
        draw.arc([x + r(2), y + r(10), x + r(20), y + r(26)], 0, 180, fill=ink, width=2)
        draw.line([x + r(11), y + r(26), x + r(11), y + r(32)], fill=ink, width=2)
    elif prop_id == "book":
        draw.rectangle([x, y, x + r(28), y + r(22)], outline=ink, width=2)
        draw.line([x + r(14), y, x + r(14), y + r(22)], fill=ink, width=2)
    elif prop_id == "desk":
        draw.rectangle([x, y, x + r(64), y + r(8)], fill=ink)
        draw.rectangle([x + r(4), y + r(8), x + r(10), y + r(28)], fill=ink)
        draw.rectangle([x + r(54), y + r(8), x + r(60), y + r(28)], fill=ink)
    elif prop_id == "chair":
        draw.rectangle([x, y, x + r(22), y + r(8)], outline=ink, width=2)
        draw.rectangle([x, y - r(16), x + r(6), y], outline=ink, width=2)
        draw.line([x + r(4), y + r(8), x + r(4), y + r(22)], fill=ink, width=2)
        draw.line([x + r(18), y + r(8), x + r(18), y + r(22)], fill=ink, width=2)
    elif prop_id == "car":
        draw.rounded_rectangle([x, y + r(10), x + r(48), y + r(24)], radius=3, outline=ink, width=2)
        draw.polygon([(x + r(10), y + r(10)), (x + r(16), y), (x + r(32), y), (x + r(38), y + r(10))], outline=ink)
        draw.ellipse([x + r(6), y + r(20), x + r(16), y + r(30)], outline=ink, width=2)
        draw.ellipse([x + r(32), y + r(20), x + r(42), y + r(30)], outline=ink, width=2)
    elif prop_id == "house":
        draw.polygon([(x, y + r(16)), (x + r(18), y), (x + r(36), y + r(16))], outline=ink)
        draw.rectangle([x + r(4), y + r(16), x + r(32), y + r(36)], outline=ink, width=2)
    elif prop_id == "cloud":
        draw.ellipse([x, y + r(8), x + r(22), y + r(24)], outline=ink, width=2)
        draw.ellipse([x + r(12), y, x + r(34), y + r(20)], outline=ink, width=2)
        draw.ellipse([x + r(24), y + r(8), x + r(44), y + r(24)], outline=ink, width=2)
    elif prop_id == "sun":
        draw.ellipse([x + r(8), y + r(8), x + r(24), y + r(24)], outline=gold, width=2)
        for dx, dy in ((16, 0), (16, 32), (0, 16), (32, 16), (4, 4), (28, 4), (4, 28), (28, 28)):
            draw.line([x + r(16), y + r(16), x + r(dx), y + r(dy)], fill=gold, width=2)
    elif prop_id == "moon":
        draw.ellipse([x, y, x + r(24), y + r(24)], outline=ink, width=2)
        draw.ellipse([x + r(8), y, x + r(28), y + r(22)], fill=(248, 250, 252), outline=None)
    elif prop_id == "fire":
        draw.polygon([(x + r(10), y), (x + r(20), y + r(16)), (x + r(14), y + r(28)), (x + r(4), y + r(18))], fill=warn)
        draw.polygon([(x + r(10), y + r(10)), (x + r(14), y + r(20)), (x + r(8), y + r(26))], fill=gold)
    elif prop_id == "heart":
        draw.ellipse([x, y, x + r(12), y + r(12)], fill=warn)
        draw.ellipse([x + r(10), y, x + r(22), y + r(12)], fill=warn)
        draw.polygon([(x, y + r(8)), (x + r(11), y + r(22)), (x + r(22), y + r(8))], fill=warn)
    elif prop_id == "star":
        draw.regular_polygon((x + r(12), y + r(12), r(12)), 5, rotation=90, outline=gold)
    elif prop_id == "plant":
        draw.rectangle([x + r(8), y + r(18), x + r(16), y + r(28)], outline=ink, width=2)
        draw.ellipse([x, y, x + r(14), y + r(16)], outline=green, width=2)
        draw.ellipse([x + r(10), y + r(2), x + r(24), y + r(18)], outline=green, width=2)
    elif prop_id == "lock":
        draw.rectangle([x, y + r(12), x + r(20), y + r(28)], outline=ink, width=2)
        draw.arc([x + r(4), y, x + r(16), y + r(16)], 180, 0, fill=ink, width=2)
    elif str(prop_id).startswith("ply2d_"):
        _draw_ply2d_prop(draw, prop_id, x, y, s, ink)
    else:
        draw.rectangle([x, y, x + r(20), y + r(20)], outline=ink, width=2)
        draw.text((x + 2, y + 2), prop_id[:6], fill=ink)


def _draw_ply2d_prop(draw, prop_id: str, x: float, y: float, s: float, ink) -> None:
    """Cheap stacked-slice silhouette used when a full turntable frame is absent."""
    layers = 6
    w, h = 28 * s, 6 * s
    colors = {
        "ply2d_vehicle": (196, 92, 64),
        "ply2d_building": (80, 120, 160),
        "ply2d_product": (202, 138, 4),
        "ply2d_prop": (30, 41, 59),
    }
    fill = colors.get(prop_id, ink)
    for i in range(layers):
        yy = y + i * (h * 0.55)
        inset = i * 0.6 * s
        draw.rectangle([x + inset, yy, x + w - inset, yy + h], outline=ink, fill=fill)


def health() -> dict:
    lib = load_props()
    required = [
        "laptop", "phone", "whiteboard", "chart", "lightbulb", "coffee", "megaphone",
        "rocket", "coin", "trophy", "clock", "calendar", "speech_bubble", "thought_bubble",
        "arrow", "checkmark", "warning", "camera", "mic", "book", "desk", "chair", "car",
        "house", "cloud", "sun", "moon", "fire", "heart", "star",
    ]
    missing = [p for p in required if p not in lib["props"]]
    return {
        "ok": lib["count"] >= 30 and not missing,
        "count": lib["count"],
        "missing": missing,
        "ids": sorted(lib["props"]),
    }
