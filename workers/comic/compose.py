"""Fit panel art into layout rects and composite the lettering layer."""
from typing import Any, Dict, List, Tuple

from layout import layout_page, layout_webtoon
from letter import letter_page
from tone import apply_style


def _pil():
    from PIL import Image, ImageDraw, ImageOps

    return Image, ImageDraw, ImageOps


def load_art(path, style: str):
    Image, _, ImageOps = _pil()
    img = Image.open(path)
    img = ImageOps.exif_transpose(img)
    return apply_style(img, style, print_master=(style != "color"))


def fit_cover(img, size: Tuple[int, int]):
    Image, _, ImageOps = _pil()
    return ImageOps.fit(img.convert("RGB"), size, method=Image.Resampling.LANCZOS)


def draw_panel(canvas, art, rect, border: int, bleed: bool):
    Image, ImageDraw, _ = _pil()
    x, y, w, h = rect
    fitted = fit_cover(art, (max(1, w), max(1, h)))
    canvas.paste(fitted, (x, y))
    if not bleed and border > 0:
        draw = ImageDraw.Draw(canvas)
        draw.rectangle((x, y, x + w - 1, y + h - 1), outline=(15, 15, 15), width=border)


def compose_page(
    project: Dict[str, Any],
    page: Dict[str, Any],
    page_w: int,
    page_h: int,
    style: str,
    format_key: str,
    bg=(255, 255, 255),
):
    Image, _, _ = _pil()
    canvas = Image.new("RGB", (page_w, page_h), bg)
    placements = layout_page(
        page,
        page_w,
        page_h,
        project["reading_order"],
        project["gutter_px"],
        project["margin_px"],
        project["panels"],
    )
    root = project["project_dir"]
    for placed in placements:
        art_path = f"{root}/{placed['panel']['art']}"
        art = load_art(art_path, style)
        draw_panel(canvas, art, placed["rect"], project["border_px"], placed["bleed"])
    layer, meta = letter_page(
        (page_w, page_h), placements, format_key, project["reading_order"]
    )
    rgba = canvas.convert("RGBA")
    rgba.alpha_composite(layer)
    return rgba.convert("RGB"), layer, meta, placements


def compose_webtoon(project: Dict[str, Any], style: str, width: int = 800):
    Image, _, _ = _pil()
    order = project["panel_order"]
    geo = layout_webtoon(
        order,
        project["panels"],
        width=width,
        gap=max(250, project["webtoon_gap_px"]),
        scene_gap=project["webtoon_scene_gap_px"],
    )
    canvas = Image.new("RGB", (geo["width"], geo["height"]), (255, 255, 255))
    root = project["project_dir"]
    for placed in geo["panels"]:
        art = load_art(f"{root}/{placed['panel']['art']}", style)
        draw_panel(canvas, art, placed["rect"], project["border_px"], False)
    layer, meta = letter_page(
        (geo["width"], geo["height"]),
        geo["panels"],
        "webtoon",
        "ltr",
    )
    rgba = canvas.convert("RGBA")
    rgba.alpha_composite(layer)
    return rgba.convert("RGB"), layer, meta, geo


def compose_art_only_page(project, page, page_w, page_h, style, bg=(255, 255, 255)):
    """Art + borders with no lettering, used to prove layers stay separate."""
    Image, _, _ = _pil()
    canvas = Image.new("RGB", (page_w, page_h), bg)
    placements = layout_page(
        page,
        page_w,
        page_h,
        project["reading_order"],
        project["gutter_px"],
        project["margin_px"],
        project["panels"],
    )
    root = project["project_dir"]
    for placed in placements:
        art = load_art(f"{root}/{placed['panel']['art']}", style)
        draw_panel(canvas, art, placed["rect"], project["border_px"], placed["bleed"])
    return canvas, placements
