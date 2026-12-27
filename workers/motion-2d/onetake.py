#!/usr/bin/env python3
"""Virtual world-canvas single-camera path: pan / dolly / world-zoom."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Sequence, Tuple

from PIL import Image

MIN_HOLD_SEC = 0.55


def clamp01(t: float) -> float:
    if t <= 0.0:
        return 0.0
    if t >= 1.0:
        return 1.0
    return t


def cubic_bezier(t: float, p1: float = 0.22, p2: float = 0.78) -> float:
    """Smooth cubic-bezier easing (approx ease-in-out)."""
    t = clamp01(t)
    # De Casteljau on 1D control values with endpoints 0,1.
    u = 1.0 - t
    return 3 * u * u * t * p1 + 3 * u * t * t * p2 + t * t * t


def _xy_zoom(wp: Dict[str, Any]) -> Tuple[float, float, float]:
    return (
        float(wp.get("x") or 0.0),
        float(wp.get("y") or 0.0),
        float(wp.get("zoom") or wp.get("world_zoom") or 1.0),
    )


def waypoints_from_timeline(timeline: Dict[str, Any]) -> List[Dict[str, Any]]:
    cam = timeline.get("camera") or {}
    raw = (
        timeline.get("onetake")
        or cam.get("waypoints")
        or cam.get("onetake")
        or timeline.get("camera_waypoints")
        or []
    )
    if isinstance(raw, dict):
        raw = raw.get("waypoints") or []
    points: List[Dict[str, Any]] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        points.append(
            {
                "t": float(item.get("t") or item.get("start") or 0.0),
                "x": float(item.get("x") or 0.0),
                "y": float(item.get("y") or 0.0),
                "zoom": float(item.get("zoom") or item.get("world_zoom") or 1.0),
                "hold_sec": float(item.get("hold_sec") or item.get("hold") or MIN_HOLD_SEC),
                "move": str(item.get("move") or item.get("kind") or "pan"),
            }
        )
    points.sort(key=lambda p: p["t"])
    return points


def default_waypoints(timeline: Dict[str, Any]) -> List[Dict[str, Any]]:
    width = float(timeline.get("width") or 640)
    height = float(timeline.get("height") or 360)
    duration = float(timeline.get("duration") or 6.0)
    beats = []
    for scene in timeline.get("scenes") or []:
        beats.extend(scene.get("beats") or [])
    if not beats:
        return [
            {"t": 0.0, "x": 0.0, "y": 0.0, "zoom": 1.0, "hold_sec": MIN_HOLD_SEC, "move": "pan"},
            {
                "t": duration,
                "x": width * 0.08,
                "y": height * 0.02,
                "zoom": 1.06,
                "hold_sec": MIN_HOLD_SEC,
                "move": "dolly",
            },
        ]
    points = []
    n = max(len(beats), 1)
    for i, beat in enumerate(beats):
        start = float(beat.get("start") or 0.0)
        end = float(beat.get("end") or start + 2.0)
        hold = max(MIN_HOLD_SEC, min(end - start, MIN_HOLD_SEC + 0.2))
        # Forward-only pan/dolly across beats.
        points.append(
            {
                "t": start,
                "x": (width * 0.10) * (i / max(n - 1, 1)),
                "y": (height * 0.04) * (i / max(n - 1, 1)),
                "zoom": 1.0 + 0.05 * i,
                "hold_sec": hold,
                "move": "pan" if i % 2 == 0 else "dolly",
            }
        )
    return points


def camera_at(waypoints: Sequence[Dict[str, Any]], t: float) -> Dict[str, float]:
    if not waypoints:
        return {"x": 0.0, "y": 0.0, "zoom": 1.0}
    if t <= float(waypoints[0]["t"]):
        x, y, z = _xy_zoom(waypoints[0])
        return {"x": x, "y": y, "zoom": z}
    if t >= float(waypoints[-1]["t"]):
        x, y, z = _xy_zoom(waypoints[-1])
        return {"x": x, "y": y, "zoom": z}
    for i in range(len(waypoints) - 1):
        a, b = waypoints[i], waypoints[i + 1]
        t0, t1 = float(a["t"]), float(b["t"])
        hold = float(a.get("hold_sec") or MIN_HOLD_SEC)
        hold_end = min(t1, t0 + hold)
        if t0 <= t <= hold_end:
            x, y, z = _xy_zoom(a)
            return {"x": x, "y": y, "zoom": z}
        if hold_end < t <= t1:
            span = max(t1 - hold_end, 1e-6)
            u = cubic_bezier((t - hold_end) / span)
            ax, ay, az = _xy_zoom(a)
            bx, by, bz = _xy_zoom(b)
            return {
                "x": ax + (bx - ax) * u,
                "y": ay + (by - ay) * u,
                "zoom": az + (bz - az) * u,
            }
    x, y, z = _xy_zoom(waypoints[-1])
    return {"x": x, "y": y, "zoom": z}


def apply_camera(img: Image.Image, cam: Dict[str, float], world_scale: float = 1.18) -> Image.Image:
    """Crop a virtual world canvas with pan + world-zoom. No hard cuts."""
    w, h = img.size
    zoom = max(1.0, float(cam.get("zoom") or 1.0))
    canvas_w = max(w + 2, int(round(w * world_scale)))
    canvas_h = max(h + 2, int(round(h * world_scale)))
    world = img.resize((canvas_w, canvas_h), Image.Resampling.BICUBIC)
    view_w = max(8, int(round(w / zoom)))
    view_h = max(8, int(round(h / zoom)))
    max_x = max(0, canvas_w - view_w)
    max_y = max(0, canvas_h - view_h)
    x = int(round(min(max(float(cam.get("x") or 0.0), 0.0), max_x)))
    y = int(round(min(max(float(cam.get("y") or 0.0), 0.0), max_y)))
    crop = world.crop((x, y, x + view_w, y + view_h))
    out = crop.resize((w, h), Image.Resampling.BICUBIC)
    world.close()
    crop.close()
    return out


def path_progress(waypoints: Sequence[Dict[str, Any]]) -> List[float]:
    prog = [0.0]
    for i in range(1, len(waypoints)):
        ax, ay, _ = _xy_zoom(waypoints[i - 1])
        bx, by, _ = _xy_zoom(waypoints[i])
        prog.append(prog[-1] + math.hypot(bx - ax, by - ay))
    return prog


def is_monotonic(waypoints: Sequence[Dict[str, Any]]) -> bool:
    if len(waypoints) < 2:
        return True
    last_t = float(waypoints[0]["t"])
    last_x = float(waypoints[0]["x"])
    last_y = float(waypoints[0]["y"])
    last_z = float(waypoints[0].get("zoom") or 1.0)
    # Dominant axis must not reverse (no ping-pong bounce-back).
    dx_dir = 0
    dy_dir = 0
    dz_dir = 0
    for wp in waypoints[1:]:
        t = float(wp["t"])
        if t + 1e-9 < last_t:
            return False
        x, y, z = float(wp["x"]), float(wp["y"]), float(wp.get("zoom") or 1.0)
        dx, dy, dz = x - last_x, y - last_y, z - last_z
        if abs(dx) > 1e-6:
            step = 1 if dx > 0 else -1
            if dx_dir == 0:
                dx_dir = step
            elif step != dx_dir:
                return False
        if abs(dy) > 1e-6:
            step = 1 if dy > 0 else -1
            if dy_dir == 0:
                dy_dir = step
            elif step != dy_dir:
                return False
        if abs(dz) > 1e-6:
            step = 1 if dz > 0 else -1
            if dz_dir == 0:
                dz_dir = step
            elif step != dz_dir:
                return False
        last_t, last_x, last_y, last_z = t, x, y, z
    # A-B-A positional rewind
    for i in range(len(waypoints) - 2):
        a = (round(float(waypoints[i]["x"]), 3), round(float(waypoints[i]["y"]), 3))
        b = (round(float(waypoints[i + 1]["x"]), 3), round(float(waypoints[i + 1]["y"]), 3))
        c = (round(float(waypoints[i + 2]["x"]), 3), round(float(waypoints[i + 2]["y"]), 3))
        if a == c and a != b:
            return False
    return True


def holds_ok(waypoints: Sequence[Dict[str, Any]], min_hold: float = MIN_HOLD_SEC) -> bool:
    for wp in waypoints:
        if float(wp.get("hold_sec") or 0.0) + 1e-9 < min_hold:
            return False
    return True
