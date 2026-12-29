"""Fail-closed checks for each comic export target."""
import json
import re
import zipfile
from pathlib import Path
from typing import Any, Dict, List

SPECS = json.loads((Path(__file__).resolve().parent / "specs.json").read_text(encoding="utf-8"))
_ALNUM = re.compile(r"^[A-Za-z0-9]+$")


def _pil_open(path: Path):
    from PIL import Image

    return Image.open(path)


def _image_files(folder: Path) -> List[Path]:
    files = []
    for p in sorted(folder.iterdir()):
        if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}:
            files.append(p)
    return files


def check_images(folder: Path, spec: Dict[str, Any], exact_size=True) -> Dict[str, Any]:
    issues: List[str] = []
    files = _image_files(folder)
    if not files:
        issues.append(f"{folder}: no images")
    max_slides = spec.get("max_slides") or spec.get("max_images")
    if max_slides and len(files) > int(max_slides):
        issues.append(f"{len(files)} files exceeds slide/image limit {max_slides}")
    total = 0
    formats = {f.upper() for f in spec.get("formats") or []}
    for path in files:
        total += path.stat().st_size
        if spec.get("filename") == "alnum" and not _ALNUM.match(path.stem):
            issues.append(f"{path.name}: filename must be letters and numbers only")
        if spec.get("max_bytes_each") and path.stat().st_size > int(spec["max_bytes_each"]):
            issues.append(f"{path.name}: {path.stat().st_size} bytes exceeds limit")
        try:
            im = _pil_open(path)
        except OSError as exc:
            issues.append(f"{path.name}: cannot open ({exc})")
            continue
        fmt = (im.format or path.suffix.replace(".", "")).upper()
        if fmt == "JPG":
            fmt = "JPEG"
        if formats and fmt not in formats:
            issues.append(f"{path.name}: format {fmt} not in {sorted(formats)}")
        w, h = im.size
        if exact_size and spec.get("width") and spec.get("height"):
            if (w, h) != (int(spec["width"]), int(spec["height"])):
                issues.append(f"{path.name}: size {w}x{h} != {spec['width']}x{spec['height']}")
        if spec.get("width") and not spec.get("height"):
            if w != int(spec["width"]):
                issues.append(f"{path.name}: width {w} != {spec['width']}")
        if spec.get("max_height") and h > int(spec["max_height"]):
            issues.append(f"{path.name}: height {h} > {spec['max_height']}")
        if spec.get("max_1080p"):
            if min(w, h) > 1080 or max(w, h) > 1920:
                issues.append(f"{path.name}: {w}x{h} exceeds 1080p")
        im.close()
    if spec.get("max_bytes_total") and total > int(spec["max_bytes_total"]):
        issues.append(f"total {total} bytes exceeds {spec['max_bytes_total']}")
    return {"ok": not issues, "issues": issues, "count": len(files), "bytes": total}


def check_manga_pages(folder: Path) -> Dict[str, Any]:
    spec = SPECS["manga_page"]
    report = check_images(folder, spec, exact_size=True)
    order_path = folder / "reading_order.json"
    if not order_path.is_file():
        report["issues"].append("missing reading_order.json")
        report["ok"] = False
    else:
        data = json.loads(order_path.read_text(encoding="utf-8"))
        if data.get("reading_order") != "rtl":
            report["issues"].append("manga reading_order must be rtl")
            report["ok"] = False
        if data.get("page_mm") != [128, 182]:
            report["issues"].append("manga page_mm must be [128, 182]")
            report["ok"] = False
    return report


def check_pdf(path: Path) -> Dict[str, Any]:
    issues = []
    if not path.is_file():
        return {"ok": False, "issues": [f"missing {path}"]}
    raw = path.read_bytes()[:8]
    if not raw.startswith(b"%PDF"):
        issues.append("file is not a PDF")
    if path.stat().st_size < 100:
        issues.append("PDF too small")
    return {"ok": not issues, "issues": issues, "bytes": path.stat().st_size}


def check_cbz(path: Path) -> Dict[str, Any]:
    issues = []
    if not path.is_file():
        return {"ok": False, "issues": [f"missing {path}"]}
    try:
        with zipfile.ZipFile(path) as zf:
            names = zf.namelist()
            if "ComicInfo.xml" not in names:
                issues.append("CBZ missing ComicInfo.xml")
            pages = [n for n in names if n.lower().endswith((".png", ".jpg", ".jpeg"))]
            if not pages:
                issues.append("CBZ has no page images")
            expected = [f"{i:03d}.png" for i in range(1, len(pages) + 1)]
            if pages != expected and pages != [f"{i:03d}.jpg" for i in range(1, len(pages) + 1)]:
                # Accept either png or jpg sequential names.
                png_ok = pages == [f"{i:03d}.png" for i in range(1, len(pages) + 1)]
                jpg_ok = pages == [f"{i:03d}.jpg" for i in range(1, len(pages) + 1)]
                if not (png_ok or jpg_ok):
                    issues.append(f"CBZ page names out of order: {pages}")
    except zipfile.BadZipFile:
        issues.append("CBZ is not a zip archive")
    return {"ok": not issues, "issues": issues}


def check_export_tree(export_dir: Path) -> Dict[str, Any]:
    export_dir = Path(export_dir)
    reports = {}
    mapping = {
        "carousel_ig_1080x1350": ("ig_carousel_1080x1350", True),
        "carousel_tiktok_1080x1350": ("tiktok_carousel_1080x1350", True),
        "carousel_tiktok_1080x1920": ("tiktok_carousel_1080x1920", True),
        "webtoon": ("webtoon", False),
    }
    issues = []
    for folder, (spec_key, exact) in mapping.items():
        path = export_dir / folder
        if not path.is_dir():
            reports[folder] = {"ok": False, "issues": [f"missing {folder}"]}
        else:
            reports[folder] = check_images(path, SPECS[spec_key], exact_size=exact)
        if not reports[folder]["ok"]:
            issues.extend(f"{folder}: {m}" for m in reports[folder]["issues"])
    manga = export_dir / "manga"
    reports["manga"] = check_manga_pages(manga) if manga.is_dir() else {"ok": False, "issues": ["missing manga"]}
    if not reports["manga"]["ok"]:
        issues.extend(f"manga: {m}" for m in reports["manga"]["issues"])
    pdfs = list(export_dir.glob("*.pdf"))
    reports["pdf"] = check_pdf(pdfs[0]) if pdfs else {"ok": False, "issues": ["missing pdf"]}
    if not reports["pdf"]["ok"]:
        issues.extend(f"pdf: {m}" for m in reports["pdf"]["issues"])
    cbzs = list(export_dir.glob("*.cbz"))
    reports["cbz"] = check_cbz(cbzs[0]) if cbzs else {"ok": False, "issues": ["missing cbz"]}
    if not reports["cbz"]["ok"]:
        issues.extend(f"cbz: {m}" for m in reports["cbz"]["issues"])
    return {"ok": not issues, "issues": issues, "reports": reports}


def check_target(path: Path, target: str) -> Dict[str, Any]:
    path = Path(path)
    if target in ("ig_carousel_1080x1350", "tiktok_carousel_1080x1350", "tiktok_carousel_1080x1920"):
        return check_images(path, SPECS[target], exact_size=True)
    if target == "webtoon":
        return check_images(path, SPECS["webtoon"], exact_size=False)
    if target == "manga_page":
        return check_manga_pages(path)
    if target == "pdf":
        return check_pdf(path)
    if target == "cbz":
        return check_cbz(path)
    raise ValueError(f"unknown target {target!r}")
