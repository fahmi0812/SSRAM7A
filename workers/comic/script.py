"""Load and validate a readable-comic project: script, panels, character library."""
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

RENDER_STYLES = ("color", "bw_line", "manga_tone")
READING_ORDERS = ("ltr", "rtl")
LETTER_KINDS = ("speech", "thought", "caption", "sfx", "whisper", "shout")
MAX_BALLOON_WORDS = 25
PAGE_TEMPLATES = (
    "full",
    "stack2",
    "side2",
    "row3",
    "grid2x2",
    "hero_plus2",
)
LAYOUT_MODES = ("page", "strip", "webtoon")

_WORD_RE = re.compile(r"\S+")


class ScriptError(ValueError):
    """Project file failed validation."""


def word_count(text: str) -> int:
    return len(_WORD_RE.findall(text or ""))


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ScriptError(f"cannot read {path}: {exc}") from exc


def load_library(path: Path) -> Dict[str, Dict[str, Any]]:
    data = _read_json(path)
    chars = data.get("characters") if isinstance(data, dict) else data
    if not isinstance(chars, list) or not chars:
        raise ScriptError(f"{path} must list characters")
    out: Dict[str, Dict[str, Any]] = {}
    for raw in chars:
        if not isinstance(raw, dict) or not raw.get("id"):
            raise ScriptError("each library character needs an id")
        cid = str(raw["id"])
        if cid in out:
            raise ScriptError(f"duplicate character id {cid!r}")
        if not str(raw.get("name") or "").strip():
            raise ScriptError(f"character {cid!r} needs a name")
        if not str(raw.get("look") or "").strip():
            raise ScriptError(f"character {cid!r} needs a look description")
        out[cid] = {
            "id": cid,
            "name": str(raw["name"]),
            "look": str(raw["look"]),
            "palette": str(raw.get("palette") or ""),
            "ref": str(raw.get("ref") or ""),
        }
    return out


def _panel_map(project: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    panels = project.get("panels")
    if isinstance(panels, dict):
        return {str(k): dict(v, id=str(k)) for k, v in panels.items()}
    if isinstance(panels, list):
        out = {}
        for raw in panels:
            if not isinstance(raw, dict) or not raw.get("id"):
                raise ScriptError("each panel needs an id")
            pid = str(raw["id"])
            if pid in out:
                raise ScriptError(f"duplicate panel id {pid!r}")
            out[pid] = dict(raw)
        return out
    raise ScriptError("comic.json needs a panels object or list")


def _dialogue_list(panel: Dict[str, Any]) -> List[Dict[str, Any]]:
    raw = panel.get("dialogue") or panel.get("lettering") or []
    if not isinstance(raw, list):
        raise ScriptError(f"panel {panel.get('id')!r} dialogue must be a list")
    return raw


def validate_project(
    project: Dict[str, Any],
    library: Dict[str, Dict[str, Any]],
    project_dir: Path,
    require_art: bool = True,
) -> Dict[str, Any]:
    if not str(project.get("title") or "").strip():
        raise ScriptError("title is required")
    style = str(project.get("render_style") or "color")
    if style not in RENDER_STYLES:
        raise ScriptError(f"render_style must be one of {RENDER_STYLES}")
    reading = str(project.get("reading_order") or "ltr")
    if reading not in READING_ORDERS:
        raise ScriptError(f"reading_order must be one of {READING_ORDERS}")
    layout_mode = str(project.get("layout_mode") or "page")
    if layout_mode not in LAYOUT_MODES:
        raise ScriptError(f"layout_mode must be one of {LAYOUT_MODES}")

    panels = _panel_map(project)
    pages = project.get("pages") or []
    if not isinstance(pages, list) or not pages:
        raise ScriptError("pages must be a non-empty list")

    used: List[str] = []
    for page in pages:
        if not isinstance(page, dict):
            raise ScriptError("each page must be an object")
        tmpl = str(page.get("template") or "full")
        if layout_mode == "page" and tmpl not in PAGE_TEMPLATES:
            raise ScriptError(f"unknown page template {tmpl!r}")
        ids = page.get("panels") or []
        if not ids:
            raise ScriptError(f"page {page.get('id')!r} has no panels")
        for pid in ids:
            pid = str(pid)
            if pid not in panels:
                raise ScriptError(f"page references unknown panel {pid!r}")
            used.append(pid)

    issues: List[str] = []
    for pid, panel in panels.items():
        chars = [str(c) for c in (panel.get("characters") or [])]
        for cid in chars:
            if cid not in library:
                issues.append(f"panel {pid}: unregistered character {cid!r}")
        art = str(panel.get("art") or "")
        if require_art:
            if not art:
                issues.append(f"panel {pid}: missing art path")
            elif not (project_dir / art).is_file():
                issues.append(f"panel {pid}: art file not found: {art}")
        dialogue = _dialogue_list(panel)
        if dialogue and panel.get("lettering_space") is False:
            issues.append(f"panel {pid}: dialogue present but lettering_space is false")
        for i, line in enumerate(dialogue):
            if not isinstance(line, dict):
                issues.append(f"panel {pid} line {i}: must be an object")
                continue
            kind = str(line.get("kind") or "speech")
            if kind not in LETTER_KINDS:
                issues.append(f"panel {pid} line {i}: unknown kind {kind!r}")
            text = str(line.get("text") or "")
            if not text.strip():
                issues.append(f"panel {pid} line {i}: empty text")
            if kind in ("speech", "thought", "whisper", "shout") and word_count(text) > MAX_BALLOON_WORDS:
                issues.append(
                    f"panel {pid} line {i}: {word_count(text)} words exceeds {MAX_BALLOON_WORDS}"
                )
            speaker = line.get("speaker")
            if speaker and str(speaker) not in library:
                issues.append(f"panel {pid} line {i}: unregistered speaker {speaker!r}")
            if kind in ("speech", "thought", "whisper", "shout") and not speaker:
                issues.append(f"panel {pid} line {i}: {kind} needs a speaker")
        face = panel.get("face_box")
        if face is not None:
            if not (isinstance(face, (list, tuple)) and len(face) == 4):
                issues.append(f"panel {pid}: face_box must be [x,y,w,h] in 0-1")

    if issues:
        raise ScriptError("; ".join(issues))

    return {
        "title": str(project["title"]),
        "language": str(project.get("language") or "id"),
        "render_style": style,
        "reading_order": reading,
        "layout_mode": layout_mode,
        "webtoon_gap_px": int(project.get("webtoon_gap_px") or 250),
        "webtoon_scene_gap_px": int(project.get("webtoon_scene_gap_px") or 1000),
        "gutter_px": int(project.get("gutter_px") or 16),
        "border_px": int(project.get("border_px") or 4),
        "margin_px": int(project.get("margin_px") or 36),
        "library": library,
        "panels": panels,
        "pages": pages,
        "panel_order": used,
        "project_dir": str(project_dir),
    }


def load_project(project_dir: Path, require_art: bool = True) -> Dict[str, Any]:
    project_dir = Path(project_dir)
    comic_path = project_dir / "comic.json"
    if not comic_path.is_file():
        raise ScriptError(f"missing {comic_path}")
    project = _read_json(comic_path)
    if not isinstance(project, dict):
        raise ScriptError("comic.json must be an object")
    lib_rel = str(project.get("character_library") or "library/characters.json")
    lib_path = project_dir / lib_rel
    if not lib_path.is_file():
        raise ScriptError(f"missing character library {lib_path}")
    library = load_library(lib_path)
    return validate_project(project, library, project_dir, require_art=require_art)


def set_render_style(project_dir: Path, style: str) -> None:
    if style not in RENDER_STYLES:
        raise ScriptError(f"render_style must be one of {RENDER_STYLES}")
    path = Path(project_dir) / "comic.json"
    data = _read_json(path)
    data["render_style"] = style
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
