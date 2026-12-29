"""Render styles: color passthrough, clean B&W line, manga screentone."""
from typing import Tuple

STYLES = ("color", "bw_line", "manga_tone")


def _pil():
    from PIL import Image, ImageFilter, ImageOps

    return Image, ImageFilter, ImageOps


def _np():
    import numpy as np

    return np


def apply_style(image, style: str, print_master: bool = True):
    if style not in STYLES:
        raise ValueError(f"unknown style {style!r}")
    if style == "color":
        return image.convert("RGB")
    gray = image.convert("L")
    if style == "bw_line":
        out = to_bw_line(gray)
    else:
        out = to_manga_tone(gray)
    if print_master:
        out = binarize(out)
    return out.convert("RGB")


def to_bw_line(gray):
    Image, ImageFilter, ImageOps = _pil()
    np = _np()
    g = ImageOps.autocontrast(gray.convert("L"))
    edges = g.filter(ImageFilter.FIND_EDGES)
    ga = np.asarray(g, dtype=np.uint8)
    ea = np.asarray(edges, dtype=np.uint8)
    ink = (ea > 28) | (ga < 70)
    out = np.where(ink, 0, 255).astype(np.uint8)
    return Image.fromarray(out)


def to_manga_tone(gray, cell: int = 6, angle_deg: float = 45.0):
    """Halftone dots from grayscale. Darker input -> larger dots."""
    Image, _, ImageOps = _pil()
    np = _np()
    g = ImageOps.autocontrast(gray.convert("L"))
    src = np.asarray(g, dtype=np.float32)
    h, w = src.shape
    ang = np.deg2rad(angle_deg)
    cos_a, sin_a = float(np.cos(ang)), float(np.sin(ang))
    yy, xx = np.mgrid[0:h, 0:w]
    xr = xx * cos_a + yy * sin_a
    yr = -xx * sin_a + yy * cos_a
    cell_x = np.floor(xr / cell).astype(np.int32)
    cell_y = np.floor(yr / cell).astype(np.int32)
    # Mean gray per rotated cell, then stamp a disk whose area tracks darkness.
    keys = (cell_x - cell_x.min()) * (int(cell_y.max() - cell_y.min()) + 1) + (cell_y - cell_y.min())
    flat_keys = keys.ravel()
    sums = np.bincount(flat_keys, weights=src.ravel())
    counts = np.bincount(flat_keys)
    means = sums / np.maximum(counts, 1)
    mean_map = means[keys]
    darkness = np.clip(1.0 - mean_map / 255.0, 0.0, 1.0)
    rcx = (cell_x + 0.5) * cell
    rcy = (cell_y + 0.5) * cell
    cxp = rcx * cos_a - rcy * sin_a
    cyp = rcx * sin_a + rcy * cos_a
    dist2 = (xx - cxp) ** 2 + (yy - cyp) ** 2
    target = float((1.0 - src / 255.0).mean())
    scale = 1.0
    dots = None
    for _ in range(8):
        radius = (cell * 0.5 * scale) * np.sqrt(darkness)
        dots = np.where(
            (darkness >= 0.98) | ((darkness > 0.02) & (dist2 <= radius * radius)),
            0,
            255,
        ).astype(np.uint8)
        cover = float((dots == 0).mean())
        if abs(cover - target) <= 0.02 or cover <= 0.001:
            break
        scale *= (target / cover) ** 0.5
        scale = float(min(1.8, max(0.4, scale)))
    return Image.fromarray(dots)


def _ordered_dither(src):
    np = _np()
    bayer = np.array(
        [
            [0, 8, 2, 10],
            [12, 4, 14, 6],
            [3, 11, 1, 9],
            [15, 7, 13, 5],
        ],
        dtype=np.float32,
    )
    h, w = src.shape
    tile = np.tile(bayer, (h // 4 + 1, w // 4 + 1))[:h, :w]
    thresh = (tile + 0.5) / 16.0 * 255.0
    return np.where(src < thresh, 0, 255).astype(np.uint8)


def binarize(image):
    Image, _, _ = _pil()
    np = _np()
    arr = np.asarray(image.convert("L"), dtype=np.uint8)
    out = np.where(arr < 128, 0, 255).astype(np.uint8)
    return Image.fromarray(out)


def unique_values(image) -> Tuple[int, ...]:
    np = _np()
    arr = np.asarray(image.convert("L"))
    return tuple(int(v) for v in sorted(set(arr.flatten().tolist())))


def black_ratio(image) -> float:
    np = _np()
    arr = np.asarray(image.convert("L"))
    return float((arr < 128).mean())


def flat_gray(value: int, size: int = 128):
    Image, _, _ = _pil()
    return Image.new("L", (size, size), int(value))
