"""Procedural placeholder panel art. No image API, no GPU."""
from pathlib import Path
from typing import Any, Dict, Tuple

PALETTE = {
    "mira": ((46, 92, 138), (232, 196, 160), (28, 28, 32)),
    "ren": ((138, 62, 62), (220, 184, 150), (40, 32, 28)),
}


def _pil():
    from PIL import Image, ImageDraw

    return Image, ImageDraw


def _colors(cid: str) -> Tuple[Tuple[int, int, int], ...]:
    return PALETTE.get(cid, ((70, 90, 70), (210, 180, 150), (30, 30, 30)))


def draw_placeholder(panel: Dict[str, Any], size=(720, 960), style_hint="color"):
    Image, ImageDraw = _pil()
    w, h = size
    img = Image.new("RGB", (w, h), (236, 228, 214) if style_hint == "color" else (245, 245, 245))
    draw = ImageDraw.Draw(img)
    # Ground and sky bands so tone conversion has mid-grays.
    draw.rectangle((0, int(h * 0.62), w, h), fill=(168, 150, 120) if style_hint == "color" else (170, 170, 170))
    draw.rectangle((0, 0, w, int(h * 0.28)), fill=(120, 168, 196) if style_hint == "color" else (190, 190, 190))
    chars = list(panel.get("characters") or ["mira"])
    n = max(1, len(chars))
    face_boxes = []
    for i, cid in enumerate(chars):
        cloth, skin, hair = _colors(str(cid))
        if style_hint != "color":
            cloth = (80, 80, 80)
            skin = (210, 210, 210)
            hair = (40, 40, 40)
        cx = int(w * (i + 1) / (n + 1))
        head_r = int(min(w, h) * 0.11)
        hy = int(h * 0.38)
        # body
        draw.rounded_rectangle(
            (cx - head_r, hy + head_r - 4, cx + head_r, int(h * 0.78)),
            radius=18,
            fill=cloth,
        )
        draw.ellipse((cx - head_r, hy - head_r, cx + head_r, hy + head_r), fill=skin, outline=hair, width=3)
        draw.pieslice((cx - head_r, hy - head_r - 6, cx + head_r, hy + 8), 200, 340, fill=hair)
        # eyes
        draw.ellipse((cx - 14, hy - 6, cx - 6, hy + 2), fill=(20, 20, 20))
        draw.ellipse((cx + 6, hy - 6, cx + 14, hy + 2), fill=(20, 20, 20))
        face_boxes.append(
            [
                (cx - head_r) / w,
                (hy - head_r) / h,
                (2 * head_r) / w,
                (2 * head_r) / h,
            ]
        )
    return img, face_boxes


def write_project_art(project: Dict[str, Any], overwrite: bool = False) -> None:
    root = Path(project["project_dir"])
    for pid, panel in project["panels"].items():
        rel = panel.get("art") or f"art/{pid}.png"
        dest = root / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        if dest.is_file() and not overwrite:
            continue
        img, faces = draw_placeholder(panel)
        img.save(dest, "PNG")
        if not panel.get("face_box") and faces:
            panel["face_box"] = faces[0]


def write_character_refs(project: Dict[str, Any]) -> None:
    root = Path(project["project_dir"])
    Image, ImageDraw = _pil()
    for cid, ch in project["library"].items():
        rel = ch.get("ref") or f"library/{cid}.png"
        dest = root / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        img, _ = draw_placeholder({"characters": [cid]}, size=(512, 512))
        img.save(dest, "PNG")
