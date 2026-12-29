"""Panel geometry: page templates, strips, gutters, bleeds, webtoon spacing."""
from typing import Any, Dict, List, Sequence, Tuple

Rect = Tuple[int, int, int, int]  # x, y, w, h

# Normalized slots in reading-slot order BEFORE rtl mirroring.
# Each slot is (x, y, w, h) in 0-1 of the content box.
PAGE_SLOTS: Dict[str, List[Tuple[float, float, float, float]]] = {
    "full": [(0.0, 0.0, 1.0, 1.0)],
    "stack2": [(0.0, 0.0, 1.0, 0.5), (0.0, 0.5, 1.0, 0.5)],
    "side2": [(0.0, 0.0, 0.5, 1.0), (0.5, 0.0, 0.5, 1.0)],
    "row3": [(0.0, 0.0, 1.0, 1 / 3), (0.0, 1 / 3, 1.0, 1 / 3), (0.0, 2 / 3, 1.0, 1 / 3)],
    "grid2x2": [
        (0.0, 0.0, 0.5, 0.5),
        (0.5, 0.0, 0.5, 0.5),
        (0.0, 0.5, 0.5, 0.5),
        (0.5, 0.5, 0.5, 0.5),
    ],
    "hero_plus2": [
        (0.0, 0.0, 1.0, 0.55),
        (0.0, 0.55, 0.5, 0.45),
        (0.5, 0.55, 0.5, 0.45),
    ],
}

STRIP_SLOTS: Dict[str, List[Tuple[float, float, float, float]]] = {
    "strip3": [(0.0, 0.0, 1.0, 1 / 3), (0.0, 1 / 3, 1.0, 1 / 3), (0.0, 2 / 3, 1.0, 1 / 3)],
    "strip4": [
        (0.0, 0.0, 1.0, 0.25),
        (0.0, 0.25, 1.0, 0.25),
        (0.0, 0.5, 1.0, 0.25),
        (0.0, 0.75, 1.0, 0.25),
    ],
}


def _mirror_x(slot: Tuple[float, float, float, float]) -> Tuple[float, float, float, float]:
    x, y, w, h = slot
    return (1.0 - x - w, y, w, h)


def slots_for(template: str, reading_order: str) -> List[Tuple[float, float, float, float]]:
    table = PAGE_SLOTS.get(template) or STRIP_SLOTS.get(template)
    if not table:
        raise ValueError(f"unknown template {template!r}")
    slots = list(table)
    if reading_order == "rtl":
        slots = [_mirror_x(s) for s in slots]
        # Keep narrative order: first panel is the first slot in reading order.
        # After mirroring, slot 0 of side-by-side is on the right, which is correct for RTL.
    return slots


def content_box(page_w: int, page_h: int, margin: int) -> Rect:
    return (margin, margin, page_w - 2 * margin, page_h - 2 * margin)


def apply_gutter(
    slot: Tuple[float, float, float, float],
    box: Rect,
    gutter: int,
    bleed: bool,
    page_w: int,
    page_h: int,
) -> Rect:
    bx, by, bw, bh = box
    x = bx + int(round(slot[0] * bw))
    y = by + int(round(slot[1] * bh))
    w = int(round(slot[2] * bw))
    h = int(round(slot[3] * bh))
    inset = 0 if bleed else max(0, gutter // 2)
    x += inset
    y += inset
    w = max(1, w - 2 * inset)
    h = max(1, h - 2 * inset)
    if bleed:
        # Extend toward page edges when the slot already touches the content edge.
        if slot[0] <= 0.001:
            w += x
            x = 0
        if slot[1] <= 0.001:
            h += y
            y = 0
        if slot[0] + slot[2] >= 0.999:
            w = page_w - x
        if slot[1] + slot[3] >= 0.999:
            h = page_h - y
    return (x, y, w, h)


def rects_overlap(a: Rect, b: Rect) -> bool:
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    return ax < bx + bw and bx < ax + aw and ay < by + bh and by < ay + ah


def reading_centers(rects: Sequence[Rect], reading_order: str) -> List[Tuple[float, float]]:
    centers = [(x + w / 2.0, y + h / 2.0) for x, y, w, h in rects]
    return centers


def order_is_valid(rects: Sequence[Rect], reading_order: str) -> bool:
    """True when successive panels follow top-to-bottom, then LTR or RTL."""
    if len(rects) <= 1:
        return True
    centers = reading_centers(rects, reading_order)
    for i in range(len(centers) - 1):
        x1, y1 = centers[i]
        x2, y2 = centers[i + 1]
        if y2 + 8 < y1:
            return False
        same_row = abs(y2 - y1) <= max(rects[i][3], rects[i + 1][3]) * 0.35
        if same_row:
            if reading_order == "ltr" and x2 + 4 < x1:
                return False
            if reading_order == "rtl" and x2 - 4 > x1:
                return False
    return True


def layout_page(
    page: Dict[str, Any],
    page_w: int,
    page_h: int,
    reading_order: str,
    gutter: int,
    margin: int,
    panels: Dict[str, Dict[str, Any]],
) -> List[Dict[str, Any]]:
    template = str(page.get("template") or "full")
    ids = [str(p) for p in page.get("panels") or []]
    slots = slots_for(template, reading_order)
    if len(ids) > len(slots):
        raise ValueError(f"template {template} holds {len(slots)} panels, got {len(ids)}")
    box = content_box(page_w, page_h, margin)
    placed = []
    for pid, slot in zip(ids, slots):
        panel = panels[pid]
        bleed = bool(panel.get("bleed"))
        rect = apply_gutter(slot, box, gutter, bleed, page_w, page_h)
        placed.append({"id": pid, "rect": rect, "bleed": bleed, "panel": panel})
    rects = [p["rect"] for p in placed]
    for i, a in enumerate(rects):
        for b in rects[i + 1 :]:
            if rects_overlap(a, b):
                raise ValueError(f"overlapping panels on page {page.get('id')}")
    if not order_is_valid(rects, reading_order):
        raise ValueError(f"reading order {reading_order} failed on page {page.get('id')}")
    return placed


def layout_webtoon(
    panel_ids: Sequence[str],
    panels: Dict[str, Dict[str, Any]],
    width: int = 800,
    gap: int = 250,
    scene_gap: int = 1000,
    side: int = 24,
) -> Dict[str, Any]:
    """Stack panels in a vertical strip. Returns canvas size, placements, gutter bands."""
    if gap < 250:
        raise ValueError("webtoon gap must be >= 250 px")
    y = gap
    placed = []
    gutters = []
    inner_w = width - 2 * side
    prev_scene = None
    for i, pid in enumerate(panel_ids):
        panel = panels[pid]
        scene = panel.get("scene") or ""
        if i > 0:
            step = scene_gap if prev_scene is not None and scene != prev_scene else gap
            gutters.append((y, step))
            y += step
        ph = int(panel.get("webtoon_height") or 960)
        placed.append({"id": pid, "rect": (side, y, inner_w, ph), "panel": panel})
        y += ph
        prev_scene = scene
    y += gap
    return {"width": width, "height": y, "panels": placed, "gutters": gutters}


def all_page_templates() -> Tuple[str, ...]:
    return tuple(PAGE_SLOTS)
