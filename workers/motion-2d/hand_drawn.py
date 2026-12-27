#!/usr/bin/env python3
"""Procedural stroke-by-stroke whiteboard drawing. Pillow only, RSS-light."""

from __future__ import annotations

import math
from typing import List, Sequence, Tuple

from PIL import Image, ImageDraw

Point = Tuple[float, float]


def _jitter(p: Point, seed: int, amp: float = 0.85) -> Point:
    # Deterministic cheap hash jitter — no RNG state, no extra buffers.
    n = math.sin((p[0] * 12.9898 + p[1] * 78.233 + seed * 0.137) * 0.017) * 43758.5453
    frac = n - math.floor(n)
    n2 = math.sin((p[1] * 19.191 + p[0] * 33.17 + seed * 0.071) * 0.013) * 23421.631
    frac2 = n2 - math.floor(n2)
    return (p[0] + (frac - 0.5) * 2.0 * amp, p[1] + (frac2 - 0.5) * 2.0 * amp)


def polyline_length(points: Sequence[Point]) -> float:
    total = 0.0
    for i in range(1, len(points)):
        total += math.hypot(points[i][0] - points[i - 1][0], points[i][1] - points[i - 1][1])
    return total


def reveal_polyline(points: Sequence[Point], progress: float) -> List[Point]:
    """Progressive stroke-dashoffset analog: keep the prefix of the polyline."""
    if not points:
        return []
    progress = 0.0 if progress < 0 else 1.0 if progress > 1 else progress
    if progress <= 0:
        return [points[0]]
    target = polyline_length(points) * progress
    out: List[Point] = [points[0]]
    walked = 0.0
    for i in range(1, len(points)):
        a, b = points[i - 1], points[i]
        seg = math.hypot(b[0] - a[0], b[1] - a[1])
        if walked + seg >= target:
            remain = target - walked
            u = 0.0 if seg <= 1e-9 else remain / seg
            out.append((a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u))
            return out
        out.append(b)
        walked += seg
    return out


def paper_grain(img: Image.Image, amount: int = 10) -> Image.Image:
    """Lightweight paper grain without allocating a full noise atlas twice."""
    px = img.load()
    w, h = img.size
    step = 3
    for y in range(0, h, step):
        for x in range(0, w, step):
            n = int((math.sin(x * 0.37 + y * 0.19) * 0.5 + 0.5) * amount)
            r, g, b = px[x, y][:3]
            px[x, y] = (
                max(0, min(255, r - n // 2)),
                max(0, min(255, g - n // 2)),
                max(0, min(255, b - n // 3)),
            )
    return img


def stroke_progress(t: float, start: float, duration: float) -> float:
    if duration <= 1e-6:
        return 1.0
    u = (t - start) / duration
    if u <= 0:
        return 0.0
    if u >= 1:
        return 1.0
    # Ease so the marker accelerates then settles.
    return u * u * (3.0 - 2.0 * u)


def draw_stroke(
    draw: ImageDraw.ImageDraw,
    points: Sequence[Point],
    progress: float,
    *,
    fill=(30, 30, 30),
    width: int = 3,
    seed: int = 1,
) -> None:
    revealed = reveal_polyline(points, progress)
    if len(revealed) < 2:
        return
    jittered = [_jitter(p, seed + i) for i, p in enumerate(revealed)]
    draw.line(jittered, fill=fill, width=width, joint="curve")


def bones_as_strokes(joints: dict) -> List[List[Point]]:
    pairs = [
        ("pelvis", "spine"),
        ("spine", "neck"),
        ("neck", "head"),
        ("spine", "shoulder_l"),
        ("shoulder_l", "elbow_l"),
        ("elbow_l", "hand_l"),
        ("spine", "shoulder_r"),
        ("shoulder_r", "elbow_r"),
        ("elbow_r", "hand_r"),
        ("pelvis", "hip_l"),
        ("hip_l", "knee_l"),
        ("knee_l", "foot_l"),
        ("pelvis", "hip_r"),
        ("hip_r", "knee_r"),
        ("knee_r", "foot_r"),
    ]
    strokes = []
    for a, b in pairs:
        if a in joints and b in joints:
            strokes.append([tuple(joints[a]), tuple(joints[b])])
    if "head" in joints:
        hx, hy = joints["head"]
        ring = []
        for i in range(17):
            ang = (i / 16.0) * math.tau
            ring.append((hx + 16 * math.cos(ang), hy + 16 * math.sin(ang)))
        strokes.append(ring)
    return strokes


def draw_character_strokes(
    draw: ImageDraw.ImageDraw,
    joints: dict,
    progress: float,
    *,
    ink=(25, 25, 25),
) -> None:
    strokes = bones_as_strokes(joints)
    n = max(len(strokes), 1)
    for i, stroke in enumerate(strokes):
        local = (progress * n) - i
        draw_stroke(draw, stroke, local, fill=ink, width=3, seed=11 + i)


def whiteboard_background(width: int, height: int) -> Image.Image:
    img = Image.new("RGB", (width, height), (248, 246, 238))
    draw = ImageDraw.Draw(img)
    # Faint board frame.
    draw.rectangle([8, 8, width - 9, height - 9], outline=(214, 208, 196), width=2)
    return paper_grain(img, amount=8)
