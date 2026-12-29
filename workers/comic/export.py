"""Export composed comics to carousel, webtoon, manga pages, PDF, and CBZ."""
import json
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Tuple

from compose import compose_page, compose_webtoon
from letter import save_lettering
from spec import SPECS, check_export_tree

MANGA_SIZE = (SPECS["manga_page"]["width"], SPECS["manga_page"]["height"])
PAGE_SIZE = (1240, 1754)


def _pil():
    from PIL import Image

    return Image


def _fit_slide(page, size: Tuple[int, int], bg=(255, 255, 255)):
    Image = _pil()
    canvas = Image.new("RGB", size, bg)
    pw, ph = page.size
    tw, th = size
    scale = min(tw / pw, th / ph)
    nw, nh = max(1, int(pw * scale)), max(1, int(ph * scale))
    fitted = page.resize((nw, nh), Image.Resampling.LANCZOS)
    canvas.paste(fitted, ((tw - nw) // 2, (th - nh) // 2))
    return canvas


def _save_jpeg(img, path: Path, max_bytes: int, start_quality: int = 90) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    q = start_quality
    while q >= 40:
        img.convert("RGB").save(path, "JPEG", quality=q, optimize=True, subsampling=1)
        if path.stat().st_size <= max_bytes:
            return
        q -= 8
    raise RuntimeError(f"{path.name} still exceeds {max_bytes} bytes at JPEG quality 40")


def _save_png(img, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, "PNG")


def render_pages(project: Dict[str, Any], style: str, page_size, format_key: str, out_dir: Path):
    Image = _pil()
    pages = []
    letter_dir = out_dir / "lettering"
    letter_dir.mkdir(parents=True, exist_ok=True)
    issues = []
    for i, page in enumerate(project["pages"], start=1):
        composed, layer, meta, _ = compose_page(
            project, page, page_size[0], page_size[1], style, format_key
        )
        pages.append(composed)
        layer.save(letter_dir / f"page{i:03d}_lettering.png")
        save_lettering(letter_dir / f"page{i:03d}_lettering.json", meta)
        if not meta["ok"]:
            issues.extend(meta["issues"])
    return pages, issues


def export_carousel(pages: List[Any], dest: Path, size: Tuple[int, int], max_bytes: int, limit: int) -> List[Path]:
    dest.mkdir(parents=True, exist_ok=True)
    if len(pages) > limit:
        raise RuntimeError(f"{len(pages)} slides exceeds platform limit {limit}")
    paths = []
    for i, page in enumerate(pages, start=1):
        slide = _fit_slide(page, size)
        path = dest / f"{i:03d}.jpg"
        _save_jpeg(slide, path, max_bytes)
        paths.append(path)
    return paths


def slice_webtoon(strip, dest: Path) -> List[Path]:
    dest.mkdir(parents=True, exist_ok=True)
    w, h = strip.size
    max_h = int(SPECS["webtoon"]["max_height"])
    max_each = int(SPECS["webtoon"]["max_bytes_each"])
    paths = []
    y = 0
    idx = 1
    while y < h:
        cut = min(y + max_h, h)
        tile = strip.crop((0, y, w, cut))
        # Pad last short slice to keep width; height may be < 1280.
        path = dest / f"{idx:03d}.jpg"
        _save_jpeg(tile, path, max_each, start_quality=88)
        paths.append(path)
        y = cut
        idx += 1
    if len(paths) > int(SPECS["webtoon"]["max_images"]):
        raise RuntimeError("webtoon slice count exceeds 100 images")
    total = sum(p.stat().st_size for p in paths)
    if total > int(SPECS["webtoon"]["max_bytes_total"]):
        # Second pass at lower quality.
        y = 0
        idx = 1
        paths = []
        while y < h:
            cut = min(y + max_h, h)
            tile = strip.crop((0, y, w, cut))
            path = dest / f"{idx:03d}.jpg"
            _save_jpeg(tile, path, max_each, start_quality=70)
            paths.append(path)
            y = cut
            idx += 1
        total = sum(p.stat().st_size for p in paths)
        if total > int(SPECS["webtoon"]["max_bytes_total"]):
            raise RuntimeError(f"webtoon total {total} bytes exceeds 20 MB")
    return paths


def write_comicinfo(path: Path, title: str, page_count: int, language: str, rtl: bool) -> None:
    manga = "YesAndRightToLeft" if rtl else "No"
    xml = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        "<ComicInfo>\n"
        f"  <Title>{_xml(title)}</Title>\n"
        f"  <PageCount>{page_count}</PageCount>\n"
        f"  <LanguageISO>{_xml(language)}</LanguageISO>\n"
        f"  <Manga>{manga}</Manga>\n"
        "  <BlackAndWhite>Unknown</BlackAndWhite>\n"
        "</ComicInfo>\n"
    )
    path.write_text(xml, encoding="utf-8")


def _xml(text: str) -> str:
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def export_pdf(page_paths: List[Path], dest: Path) -> None:
    import img2pdf

    dest.write_bytes(img2pdf.convert([str(p) for p in page_paths]))


def export_cbz(page_paths: List[Path], dest: Path, title: str, language: str, rtl: bool) -> None:
    info = dest.with_suffix(".ComicInfo.xml")
    write_comicinfo(info, title, len(page_paths), language, rtl)
    with zipfile.ZipFile(dest, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for i, p in enumerate(page_paths, start=1):
            zf.write(p, arcname=f"{i:03d}{p.suffix.lower()}")
        zf.write(info, arcname="ComicInfo.xml")
    info.unlink()


def build_exports(project: Dict[str, Any], style: str, out_dir: Path) -> Dict[str, Any]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    Image = _pil()

    # Page masters for carousel / PDF / CBZ.
    page_dir = out_dir / "pages"
    page_dir.mkdir(exist_ok=True)
    pages, letter_issues = render_pages(project, style, PAGE_SIZE, "page", out_dir)
    page_paths = []
    for i, page in enumerate(pages, start=1):
        p = page_dir / f"{i:03d}.png"
        _save_png(page, p)
        page_paths.append(p)

    # Carousels: one slide per page.
    export_carousel(
        pages,
        out_dir / "carousel_ig_1080x1350",
        (1080, 1350),
        int(SPECS["ig_carousel_1080x1350"]["max_bytes_each"]),
        int(SPECS["ig_carousel_1080x1350"]["max_slides"]),
    )
    export_carousel(
        pages,
        out_dir / "carousel_tiktok_1080x1350",
        (1080, 1350),
        int(SPECS["tiktok_carousel_1080x1350"]["max_bytes_each"]),
        int(SPECS["tiktok_carousel_1080x1350"]["max_slides"]),
    )
    export_carousel(
        pages,
        out_dir / "carousel_tiktok_1080x1920",
        (1080, 1920),
        int(SPECS["tiktok_carousel_1080x1920"]["max_bytes_each"]),
        int(SPECS["tiktok_carousel_1080x1920"]["max_slides"]),
    )

    strip, _, web_meta, _ = compose_webtoon(project, style, width=800)
    strip.save(out_dir / "webtoon_strip.png")
    save_lettering(out_dir / "lettering" / "webtoon_lettering.json", web_meta)
    if not web_meta["ok"]:
        letter_issues.extend(web_meta["issues"])
    slice_webtoon(strip, out_dir / "webtoon")

    manga_dir = out_dir / "manga"
    manga_dir.mkdir(exist_ok=True)
    manga_pages, manga_letter_issues = render_pages(
        project, style, MANGA_SIZE, "manga", out_dir / "manga_build"
    )
    letter_issues.extend(manga_letter_issues)
    manga_paths = []
    for i, page in enumerate(manga_pages, start=1):
        p = manga_dir / f"{i:03d}.png"
        _save_png(page, p)
        manga_paths.append(p)
    (manga_dir / "reading_order.json").write_text(
        json.dumps(
            {
                "reading_order": "rtl",
                "page_mm": [128, 182],
                "dpi": 300,
                "size_px": list(MANGA_SIZE),
                "panel_order_note": "pages in story order; panels on each page read right-to-left",
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    book_paths = manga_paths
    pdf_path = out_dir / "comic.pdf"
    cbz_path = out_dir / "comic.cbz"
    export_pdf(book_paths, pdf_path)
    export_cbz(
        book_paths,
        cbz_path,
        project["title"],
        project["language"],
        rtl=project["reading_order"] == "rtl",
    )

    report = check_export_tree(out_dir)
    report["style"] = style
    report["letter_issues"] = letter_issues
    if letter_issues:
        report["ok"] = False
        report["issues"] = list(report["issues"]) + [f"lettering: {m}" for m in letter_issues]
    (out_dir / "spec_report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report
