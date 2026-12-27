#!/usr/bin/env python3
"""Frame-sequence renderer for motion-2d. Pillow only, no zoompan."""

from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from hand_drawn import draw_character_strokes, whiteboard_background
from onetake import apply_camera, camera_at, default_waypoints, waypoints_from_timeline
from props import draw_prop
from rig import (
    VISEME_MOUTH,
    expression,
    sample_motion,
    solve,
    viseme_at,
)


def _font(size: int):
    for name in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ):
        if Path(name).exists():
            return ImageFont.truetype(name, size)
    return ImageFont.load_default()


def _beat_at(timeline: dict, t: float) -> dict:
    last = None
    for scene in timeline.get("scenes") or []:
        for beat in scene.get("beats") or []:
            last = beat
            if float(beat["start"]) <= t < float(beat["end"]) + 1e-9:
                return beat
    return last or {}


def _draw_stickman(draw: ImageDraw.ImageDraw, joints: dict, viseme: str, expr: dict, ink=(15, 23, 42)):
    bones = [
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
    for a, b in bones:
        draw.line([joints[a], joints[b]], fill=ink, width=4)
    hx, hy = joints["head"]
    r = 16
    draw.ellipse([hx - r, hy - r, hx + r, hy + r], outline=ink, width=3)
    # eyes + brows
    eye_r = 2.2 * float(expr.get("eye", 1.0))
    brow = float(expr.get("brow", 0.0))
    draw.ellipse([hx - 7 - eye_r, hy - 3 - eye_r, hx - 7 + eye_r, hy - 3 + eye_r], fill=ink)
    draw.ellipse([hx + 7 - eye_r, hy - 3 - eye_r, hx + 7 + eye_r, hy - 3 + eye_r], fill=ink)
    draw.line([hx - 11, hy - 9 + brow, hx - 3, hy - 10 + brow], fill=ink, width=2)
    draw.line([hx + 3, hy - 10 + brow, hx + 11, hy - 9 + brow], fill=ink, width=2)
    mouth = VISEME_MOUTH.get(viseme, VISEME_MOUTH["rest"])
    mw, mh = mouth["w"] / 2.0, mouth["h"] / 2.0
    draw.ellipse([hx - mw, hy + 5 - mh, hx + mw, hy + 5 + mh], outline=ink, width=2)
    # ground shadow
    px, py = joints["pelvis"]
    draw.ellipse([px - 28, py + 78, px + 28, py + 90], fill=(203, 213, 225))


def _draw_infographic(draw, beat, t, width):
    info = beat.get("infographic") or {}
    bars = info.get("bars") or []
    base_x, base_y = 420, 250
    for i, val in enumerate(bars):
        h = 20 + 90 * float(val) * min(1.0, (t - float(beat["start"])) / 0.8)
        x = base_x + i * 28
        draw.rectangle([x, base_y - h, x + 18, base_y], fill=(37, 99, 235))
    counter = int(info.get("counter") or 0)
    shown = int(counter * min(1.0, (t - float(beat["start"])) / 1.2))
    draw.text((420, 70), str(shown), fill=(15, 23, 42), font=_font(28))
    callout = info.get("callout") or ""
    if callout:
        draw.rounded_rectangle([400, 270, width - 20, 310], radius=6, outline=(37, 99, 235), width=2)


def _hand_drawn(timeline: dict) -> bool:
    if timeline.get("hand_drawn"):
        return True
    style = str(timeline.get("visual_style") or (timeline.get("improve") or {}).get("visual_style") or "")
    return "hand" in style.lower() or "whiteboard" in style.lower()


def _onetake(timeline: dict) -> bool:
    style = str(
        timeline.get("camera_style")
        or (timeline.get("camera") or {}).get("style")
        or (timeline.get("improve") or {}).get("camera_style")
        or ""
    ).lower()
    return "onetake" in style or "continuous" in style or bool(timeline.get("onetake"))


def render_frame(timeline: dict, t: float) -> Image.Image:
    w = int(timeline.get("width") or 640)
    h = int(timeline.get("height") or 360)
    bg = timeline.get("background") or "#f8fafc"
    drawn = _hand_drawn(timeline)
    img = whiteboard_background(w, h) if drawn else Image.new("RGB", (w, h), bg)
    draw = ImageDraw.Draw(img)
    beat = _beat_at(timeline, t)
    mode = timeline.get("mode") or "3A"
    local_t = t - float(beat.get("start") or 0)
    beat_dur = max(float(beat.get("end") or 0) - float(beat.get("start") or 0), 0.001)
    stroke_u = min(1.0, max(0.0, local_t / max(beat_dur * 0.72, 0.2)))

    # 2.5D parallax cards
    if mode == "3D" or (timeline.get("camera") or {}).get("parallax"):
        drift = 8.0 * math.sin(t * 0.7)
        draw.rectangle([20 + drift * 0.35, 24, 200 + drift * 0.35, 120], fill=(226, 232, 240))
        draw.rectangle([40 + drift * 0.65, 50, 240 + drift * 0.65, 160], fill=(203, 213, 225))
        draw.rectangle([60 + drift * 1.0, 80, 280 + drift * 1.0, 200], outline=(100, 116, 139), width=2)

    if mode == "3B":
        # sketch paper lines
        for y in range(40, h - 40, 18):
            draw.line([24, y, w - 24, y], fill=(226, 232, 240), width=1)

    for prop in beat.get("props") or []:
        if isinstance(prop, dict):
            draw_prop(draw, prop.get("id"), float(prop.get("x", 0)), float(prop.get("y", 0)), float(prop.get("scale") or 1.0))
        else:
            draw_prop(draw, prop, 430, 90)

    if mode == "3C":
        _draw_infographic(draw, beat, t, w)

    viseme = viseme_at(beat.get("visemes") or [], t)
    for actor in beat.get("actors") or []:
        pose_name = actor.get("pose") or "idle"
        motion = {
            "idle": "talk" if beat.get("dialogue") else "idle",
            "point": "point",
            "gesture": "gesture",
            "sit": "sit",
            "wave": "wave",
            "walk_a": "walk",
            "walk_b": "walk",
        }.get(pose_name, "talk")
        # Keep motion inside the beat; no teleport: interpolate from idle.
        angles = sample_motion(motion, local_t, max(float(beat.get("end") or 0) - float(beat.get("start") or 0), 0.001))
        x = float(actor.get("x") or 180)
        y = float(actor.get("y") or 230)
        # gentle walk offset without jumping
        if motion == "walk":
            x += 18.0 * math.sin(local_t * 2.0)
        scale = float(actor.get("scale") or 1.0)
        joints = solve(angles, root=(x, y), scale=scale)
        expr = expression(actor.get("expression") or "calm")
        if drawn:
            draw_character_strokes(draw, joints, stroke_u)
            hx, hy = joints["head"]
            mouth = VISEME_MOUTH.get(viseme, VISEME_MOUTH["rest"])
            mw, mh = mouth["w"] / 2.0, mouth["h"] / 2.0
            draw.ellipse([hx - mw, hy + 5 - mh, hx + mw, hy + 5 + mh], outline=(25, 25, 25), width=2)
        else:
            _draw_stickman(draw, joints, viseme, expr)

    subtitle = beat.get("subtitle") or beat.get("dialogue") or ""
    if subtitle:
        font = _font(16)
        draw.rectangle([20, h - 42, w - 20, h - 14], fill=(15, 23, 42))
        draw.text((28, h - 38), subtitle[:64], fill=(248, 250, 252), font=font)

    title = timeline.get("title") or ""
    if title:
        draw.text((20, 12), str(title)[:48], fill=(51, 65, 85), font=_font(14))
    if _onetake(timeline):
        waypoints = waypoints_from_timeline(timeline) or default_waypoints(timeline)
        cam = camera_at(waypoints, t)
        moved = apply_camera(img, cam)
        img.close()
        return moved
    return img


def render_sequence(timeline: dict, frames_dir: Path) -> dict:
    frames_dir.mkdir(parents=True, exist_ok=True)
    fps = int(timeline.get("fps") or 12)
    duration = float(timeline.get("duration") or 6.0)
    n = max(1, int(round(duration * fps)))
    paths = []
    for i in range(n):
        t = i / float(fps)
        frame = render_frame(timeline, t)
        path = frames_dir / f"f{i:04d}.png"
        frame.save(path, "PNG")
        paths.append(path)
        frame.close()
    return {"frames": n, "fps": fps, "dir": str(frames_dir), "paths": [str(p) for p in paths]}


def write_contact_sheet(frame_paths: list[str], dest: Path, cols: int = 3) -> Path:
    images = [Image.open(p) for p in frame_paths]
    if not images:
        raise ValueError("no frames for contact sheet")
    w, h = images[0].size
    rows = math.ceil(len(images) / cols)
    sheet = Image.new("RGB", (cols * w, rows * h), (248, 250, 252))
    for i, im in enumerate(images):
        sheet.paste(im, ((i % cols) * w, (i // cols) * h))
        im.close()
    dest.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(dest, "PNG")
    sheet.close()
    return dest


def write_html_timeline(timeline: dict, dest: Path) -> Path:
    import json

    payload = json.dumps(timeline, indent=2)
    html = f"""<!doctype html>
<html lang="id">
<head>
  <meta charset="utf-8"/>
  <title>{timeline.get("title") or "SSRAM Motion-2D"}</title>
  <script src="rig.js"></script>
</head>
<body>
  <h1>SSRAM Motion-2D declarative timeline</h1>
  <p>Mode {timeline.get("mode")} · {timeline.get("duration")}s · {timeline.get("fps")} fps</p>
  <pre id="timeline">{payload}</pre>
</body>
</html>
"""
    dest.write_text(html, encoding="utf-8")
    return dest
