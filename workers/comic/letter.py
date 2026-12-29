"""Lettering layer: balloons, captions, SFX. Text stays editable in lettering.json."""
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

FONT_DIR = Path(__file__).resolve().parent / "fonts"

MIN_FONT = {
    "webtoon": 18,
    "carousel_1350": 26,
    "carousel_1920": 28,
    "manga": 22,
    "page": 22,
}

DIALOGUE_FONT = FONT_DIR / "ComicNeue-Bold.ttf"
CAPTION_FONT = FONT_DIR / "ComicRelief-Bold.ttf"
SFX_FONT = FONT_DIR / "Bangers-Regular.ttf"


def _pil():
    from PIL import Image, ImageDraw, ImageFont

    return Image, ImageDraw, ImageFont


def load_font(path: Path, size: int):
    _, _, ImageFont = _pil()
    return ImageFont.truetype(str(path), size=size)


def wrap_text(text: str, font, max_width: int) -> List[str]:
    words = (text or "").split()
    if not words:
        return [""]
    lines: List[str] = []
    cur = words[0]
    for word in words[1:]:
        trial = cur + " " + word
        if font.getlength(trial) <= max_width:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    lines.append(cur)
    return lines


def text_size(lines: Sequence[str], font, line_gap: int = 4) -> Tuple[int, int]:
    widths = [int(font.getlength(line)) for line in lines] or [0]
    ascent, descent = font.getmetrics()
    line_h = ascent + descent
    h = len(lines) * line_h + max(0, len(lines) - 1) * line_gap
    return max(widths), h


def _clamp_box(box, panel):
    px, py, pw, ph = panel
    x, y, w, h = box
    x = max(px + 4, min(x, px + pw - w - 4))
    y = max(py + 4, min(y, py + ph - h - 4))
    return (int(x), int(y), int(w), int(h))


def _overlaps(a, b) -> bool:
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    return ax < bx + bw and bx < ax + aw and ay < by + bh and by < ay + ah


def face_rect(panel_rect, face_box) -> Optional[Tuple[int, int, int, int]]:
    if not face_box:
        return None
    px, py, pw, ph = panel_rect
    fx, fy, fw, fh = [float(v) for v in face_box]
    return (int(px + fx * pw), int(py + fy * ph), int(fw * pw), int(fh * ph))


def place_box(panel_rect, box_w, box_h, face, occupied, prefer="top"):
    px, py, pw, ph = panel_rect
    candidates = []
    if prefer == "top":
        candidates.extend(
            [
                (px + 10, py + 10),
                (px + pw - box_w - 10, py + 10),
                (px + 10, py + ph - box_h - 10),
                (px + pw - box_w - 10, py + ph - box_h - 10),
            ]
        )
    else:
        candidates.extend(
            [
                (px + pw - box_w - 10, py + 10),
                (px + 10, py + 10),
                (px + pw - box_w - 10, py + ph - box_h - 10),
                (px + 10, py + ph - box_h - 10),
            ]
        )
    for x, y in candidates:
        box = _clamp_box((x, y, box_w, box_h), panel_rect)
        if face and _overlaps(box, face):
            continue
        if any(_overlaps(box, other) for other in occupied):
            continue
        return box
    # Last resort: top of panel even if it kisses the face; caller can lock a box.
    return _clamp_box((px + 10, py + 10, box_w, box_h), panel_rect)


def _draw_speech(draw, box, tail_to, fill, outline, width, dashed=False, shout=False):
    x, y, w, h = box
    if shout:
        draw.rounded_rectangle((x, y, x + w, y + h), radius=6, fill=fill, outline=outline, width=width + 1)
    else:
        draw.ellipse((x, y, x + w, y + h), fill=fill, outline=outline, width=width)
    if tail_to:
        tx, ty = tail_to
        cx, cy = x + w / 2.0, y + h / 2.0
        # Tail leaves the balloon edge toward the speaker.
        mx, my = (cx + tx) / 2.0, (cy + ty) / 2.0
        p1 = (cx - 8, y + h - 2)
        p2 = (cx + 8, y + h - 2)
        if ty < cy:
            p1 = (cx - 8, y + 2)
            p2 = (cx + 8, y + 2)
        draw.polygon([p1, p2, (tx, ty)], fill=fill, outline=outline)


def _draw_thought(draw, box, tail_to, fill, outline, width):
    x, y, w, h = box
    draw.ellipse((x, y, x + w, y + h), fill=fill, outline=outline, width=width)
    if tail_to:
        tx, ty = tail_to
        cx, cy = x + w / 2.0, y + h
        for i, r in enumerate((7, 5, 3)):
            t = (i + 1) / 4.0
            px = cx + (tx - cx) * t
            py = cy + (ty - cy) * t
            draw.ellipse((px - r, py - r, px + r, py + r), fill=fill, outline=outline, width=width)


def speaker_point(panel_rect, face, speaker_anchor) -> Tuple[int, int]:
    px, py, pw, ph = panel_rect
    if speaker_anchor and len(speaker_anchor) == 2:
        return (int(px + float(speaker_anchor[0]) * pw), int(py + float(speaker_anchor[1]) * ph))
    if face:
        fx, fy, fw, fh = face
        return (fx + fw // 2, fy + fh)
    return (px + pw // 2, py + int(ph * 0.62))


def layout_line(
    line: Dict[str, Any],
    panel_rect,
    face,
    occupied,
    min_size: int,
    reading_order: str,
) -> Dict[str, Any]:
    Image, ImageDraw, _ = _pil()
    kind = str(line.get("kind") or "speech")
    text = str(line.get("text") or "")
    px, py, pw, ph = panel_rect
    max_text_w = max(40, int(pw * 0.72))
    font_path = SFX_FONT if kind == "sfx" else (CAPTION_FONT if kind == "caption" else DIALOGUE_FONT)
    size = max(min_size, int(line.get("font_size") or (min_size + (10 if kind == "sfx" else 4))))
    font = load_font(font_path, size)
    lines = wrap_text(text, font, max_text_w)
    tw, th = text_size(lines, font)
    pad_x, pad_y = (18, 14) if kind != "sfx" else (8, 6)
    box_w = min(pw - 12, max(tw + pad_x * 2, 24))
    box_h = max(th + pad_y * 2, 20)
    if kind == "sfx":
        box_w = min(pw - 8, tw + pad_x * 2)
        box_h = th + pad_y * 2
    locked = line.get("box")
    if locked and len(locked) == 4:
        # box in panel-relative 0-1 or absolute px; treat values <=1 as relative.
        if max(locked) <= 1.0:
            box = (
                int(px + locked[0] * pw),
                int(py + locked[1] * ph),
                int(locked[2] * pw),
                int(locked[3] * ph),
            )
        else:
            box = tuple(int(v) for v in locked)
    else:
        prefer = "top"
        box = place_box(panel_rect, box_w, box_h, face if kind != "caption" else None, occupied, prefer)
    tail = speaker_point(panel_rect, face, line.get("anchor"))
    overflow = tw > (box[2] - 4) or th > (box[3] - 2)
    return {
        "kind": kind,
        "text": text,
        "speaker": line.get("speaker"),
        "lines": lines,
        "font_size": size,
        "font": str(font_path.name),
        "box": [int(v) for v in box],
        "tail": [int(tail[0]), int(tail[1])],
        "overflow": overflow,
        "covers_face": bool(face and kind != "sfx" and _overlaps(box, face)),
    }


def render_lettering_layer(size, items: List[Dict[str, Any]]):
    Image, ImageDraw, _ = _pil()
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    for item in items:
        kind = item["kind"]
        box = item["box"]
        x, y, w, h = box
        font = load_font(FONT_DIR / item["font"], item["font_size"])
        fill = (255, 255, 255, 235)
        outline = (20, 20, 20, 255)
        tail = tuple(item["tail"]) if item.get("tail") else None
        if kind == "caption":
            draw.rectangle((x, y, x + w, y + h), fill=(255, 248, 220, 240), outline=outline, width=2)
        elif kind == "sfx":
            pass
        elif kind == "thought":
            _draw_thought(draw, box, tail, fill, outline, 2)
        elif kind == "whisper":
            _draw_speech(draw, box, tail, fill, outline, 1)
        elif kind == "shout":
            _draw_speech(draw, box, tail, fill, outline, 3, shout=True)
        else:
            _draw_speech(draw, box, tail, fill, outline, 2)
        ascent, descent = font.getmetrics()
        line_h = ascent + descent
        total_h = len(item["lines"]) * line_h + max(0, len(item["lines"]) - 1) * 4
        ty = y + max(2, (h - total_h) // 2)
        color = (20, 20, 20, 255) if kind != "sfx" else (20, 20, 20, 255)
        for ln in item["lines"]:
            tw = font.getlength(ln)
            tx = x + max(4, (w - tw) / 2.0)
            if kind == "sfx":
                for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2)):
                    draw.text((tx + dx, ty + dy), ln, font=font, fill=(255, 255, 255, 255))
            draw.text((tx, ty), ln, font=font, fill=color)
            ty += line_h + 4
    return layer


def letter_page(
    page_size: Tuple[int, int],
    placements: List[Dict[str, Any]],
    format_key: str,
    reading_order: str,
) -> Tuple[Any, Dict[str, Any]]:
    min_size = MIN_FONT.get(format_key, 22)
    items: List[Dict[str, Any]] = []
    occupied: List[Tuple[int, int, int, int]] = []
    issues: List[str] = []
    for placed in placements:
        panel = placed["panel"]
        rect = placed["rect"]
        face = face_rect(rect, panel.get("face_box"))
        local_occ: List[Tuple[int, int, int, int]] = []
        for line in panel.get("dialogue") or panel.get("lettering") or []:
            item = layout_line(line, rect, face, local_occ, min_size, reading_order)
            item["panel_id"] = placed["id"]
            if item["font_size"] < min_size:
                issues.append(f"{placed['id']}: font {item['font_size']} < min {min_size}")
            if item["overflow"]:
                issues.append(f"{placed['id']}: text overflow in {item['kind']}")
            if item["covers_face"] and not line.get("box"):
                issues.append(f"{placed['id']}: balloon covers face")
            items.append(item)
            local_occ.append(tuple(item["box"]))
            occupied.append(tuple(item["box"]))
    layer = render_lettering_layer(page_size, items)
    meta = {
        "format": format_key,
        "min_font": min_size,
        "reading_order": reading_order,
        "items": items,
        "issues": issues,
        "ok": not issues,
    }
    return layer, meta


def save_lettering(path: Path, meta: Dict[str, Any]) -> None:
    path.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
