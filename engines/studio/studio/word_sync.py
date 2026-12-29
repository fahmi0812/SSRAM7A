"""Word-level voiceover timing: JSON / SRT / VTT -> kinetic ASS + trigger locks."""

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

_TS_SRT = re.compile(
    r"(\d{2}):(\d{2}):(\d{2})[,.](\d{3})\s*-->\s*(\d{2}):(\d{2}):(\d{2})[,.](\d{3})"
)
_TS_VTT = re.compile(
    r"(?:(\d{2}):)?(\d{2}):(\d{2})[.](\d{3})\s*-->\s*(?:(\d{2}):)?(\d{2}):(\d{2})[.](\d{3})"
)
_WORD_SPLIT = re.compile(r"[^\s]+")


def _hms_ms(h: int, m: int, s: int, ms: int) -> int:
    return ((h * 60 + m) * 60 + s) * 1000 + ms


def _norm_word(raw: str) -> str:
    return re.sub(r"[^\w']+", "", str(raw or ""), flags=re.UNICODE).strip().lower()


def parse_word_json(raw: Any) -> List[Dict[str, Any]]:
    if isinstance(raw, dict):
        items = raw.get("words") or raw.get("timings") or raw.get("items") or []
    else:
        items = raw
    words: List[Dict[str, Any]] = []
    for item in items or []:
        if not isinstance(item, dict):
            continue
        word = str(item.get("word") or item.get("text") or "").strip()
        if not word:
            continue
        if item.get("start_ms") is not None:
            start_ms = int(round(float(item["start_ms"])))
        elif item.get("start") is not None:
            start_ms = int(round(float(item["start"]) * 1000.0))
        else:
            start_ms = 0
        if item.get("end_ms") is not None:
            end_ms = int(round(float(item["end_ms"])))
        elif item.get("end") is not None:
            end_ms = int(round(float(item["end"]) * 1000.0))
        else:
            end_ms = start_ms + 180
        if end_ms <= start_ms:
            end_ms = start_ms + 80
        words.append({"word": word, "start_ms": start_ms, "end_ms": end_ms})
    words.sort(key=lambda w: (w["start_ms"], w["end_ms"]))
    return words


def _parse_caption_cues(text: str, *, vtt: bool) -> List[Tuple[int, int, str]]:
    cues: List[Tuple[int, int, str]] = []
    blocks = re.split(r"\n\s*\n", text.replace("\r\n", "\n").strip())
    for block in blocks:
        raw_lines = [ln for ln in block.split("\n") if ln.strip()]
        if raw_lines and raw_lines[0].strip().isdigit() and any("-->" in ln for ln in raw_lines[1:]):
            raw_lines = raw_lines[1:]
        lines = raw_lines
        if not lines:
            continue
        stamp = None
        body: List[str] = []
        for ln in lines:
            if "-->" in ln:
                stamp = ln
            elif stamp is not None and not ln.startswith("NOTE") and not ln.startswith("WEBVTT"):
                cleaned = re.sub(r"<[^>]+>", "", ln).strip()
                if cleaned:
                    body.append(cleaned)
        if not stamp or not body:
            continue
        if vtt:
            m = _TS_VTT.search(stamp)
            if not m:
                continue
            h1 = int(m.group(1) or 0)
            start = _hms_ms(h1, int(m.group(2)), int(m.group(3)), int(m.group(4)))
            h2 = int(m.group(5) or 0)
            end = _hms_ms(h2, int(m.group(6)), int(m.group(7)), int(m.group(8)))
        else:
            m = _TS_SRT.search(stamp)
            if not m:
                continue
            start = _hms_ms(int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4)))
            end = _hms_ms(int(m.group(5)), int(m.group(6)), int(m.group(7)), int(m.group(8)))
        cues.append((start, max(end, start + 80), " ".join(body).strip()))
    return cues


_ASS_TIME = re.compile(r"(\d+):(\d{2}):(\d{2})[.](\d{2})")


def _ass_ms(stamp: str) -> Optional[int]:
    m = _ASS_TIME.search(stamp or "")
    if not m:
        return None
    cs = int(m.group(4))
    return _hms_ms(int(m.group(1)), int(m.group(2)), int(m.group(3)), cs * 10)


def _parse_ass_cues(text: str) -> List[Tuple[int, int, str]]:
    cues: List[Tuple[int, int, str]] = []
    for line in text.replace("\r\n", "\n").split("\n"):
        if not line.startswith("Dialogue:"):
            continue
        payload = line.split(":", 1)[1].lstrip()
        parts = payload.split(",", 9)
        if len(parts) < 10:
            continue
        start = _ass_ms(parts[1])
        end = _ass_ms(parts[2])
        body = re.sub(r"\{[^}]*\}", "", parts[9]).replace("\\N", " ").strip()
        if start is None or end is None or not body:
            continue
        cues.append((start, max(end, start + 80), body))
    return cues


def proportional_words(cues: Sequence[Tuple[int, int, str]]) -> List[Dict[str, Any]]:
    words: List[Dict[str, Any]] = []
    for start, end, text in cues:
        tokens = _WORD_SPLIT.findall(text)
        if not tokens:
            continue
        span = max(end - start, 80)
        weights = [max(1, len(_norm_word(tok) or tok)) for tok in tokens]
        total = float(sum(weights))
        cursor = float(start)
        for tok, weight in zip(tokens, weights):
            dur = span * (weight / total)
            w_end = cursor + dur
            words.append(
                {
                    "word": tok,
                    "start_ms": int(round(cursor)),
                    "end_ms": int(round(max(w_end, cursor + 40))),
                }
            )
            cursor = w_end
        if words:
            words[-1]["end_ms"] = max(words[-1]["end_ms"], end)
    return words


def load_word_timings(path: Path | str) -> List[Dict[str, Any]]:
    p = Path(path)
    raw = p.read_text(encoding="utf-8")
    suffix = p.suffix.lower()
    if suffix == ".json":
        return parse_word_json(json.loads(raw))
    if suffix == ".vtt" or raw.lstrip().startswith("WEBVTT"):
        return proportional_words(_parse_caption_cues(raw, vtt=True))
    if suffix == ".ass" or "[Events]" in raw or raw.lstrip().startswith("[Script Info]"):
        return proportional_words(_parse_ass_cues(raw))
    if suffix in {".srt", ".ass"} or "-->" in raw:
        return proportional_words(_parse_caption_cues(raw, vtt=False))
    # Last resort: JSON payload without suffix.
    try:
        return parse_word_json(json.loads(raw))
    except json.JSONDecodeError as exc:
        raise ValueError(f"unsupported word timings file {p}: {exc}") from exc


def _ass_time(ms: int) -> str:
    ms = max(0, int(ms))
    cs = ms // 10
    h = cs // 360000
    cs %= 360000
    m = cs // 6000
    cs %= 6000
    s = cs // 100
    c = cs % 100
    return f"{h}:{m:02d}:{s:02d}.{c:02d}"


def _escape_ass(text: str) -> str:
    return str(text).replace("\\", r"\\").replace("{", r"\{").replace("}", r"\}")


def kinetic_ass(
    words: Sequence[Dict[str, Any]],
    *,
    width: int = 360,
    height: int = 640,
    highlight: str = "&H0000FFFF",
    idle: str = "&H00FFFFFF",
) -> str:
    """ASS overlay: active spoken word highlighted, karaoke \\k tags included."""
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {int(width)}
PlayResY: {int(height)}
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Kinetic,DejaVu Sans,28,{idle},{highlight},&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,2,0,2,24,24,48,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events: List[str] = []
    if not words:
        return header
    # Group words into caption lines of ~6 tokens.
    lines: List[List[Dict[str, Any]]] = []
    buf: List[Dict[str, Any]] = []
    for item in words:
        buf.append(item)
        if len(buf) >= 6:
            lines.append(buf)
            buf = []
    if buf:
        lines.append(buf)

    for line in lines:
        line_start = int(line[0]["start_ms"])
        line_end = int(line[-1]["end_ms"])
        karaoke_bits = []
        for item in line:
            dur_cs = max(1, int(round((int(item["end_ms"]) - int(item["start_ms"])) / 10.0)))
            karaoke_bits.append(rf"{{\k{dur_cs}}}{_escape_ass(item['word'])}")
        karaoke = " ".join(karaoke_bits)
        events.append(
            f"Dialogue: 0,{_ass_time(line_start)},{_ass_time(line_end)},Kinetic,,0,0,0,,{karaoke}"
        )
        for i, item in enumerate(line):
            parts = []
            for j, other in enumerate(line):
                token = _escape_ass(other["word"])
                if j == i:
                    parts.append(rf"{{\c{highlight}&}}{token}{{\c{idle}&}}")
                else:
                    parts.append(token)
            events.append(
                "Dialogue: 1,{start},{end},Kinetic,,0,0,0,,{text}".format(
                    start=_ass_time(int(item["start_ms"])),
                    end=_ass_time(int(item["end_ms"])),
                    text=" ".join(parts),
                )
            )
    return header + "\n".join(events) + "\n"


def find_word(words: Sequence[Dict[str, Any]], trigger: str) -> Optional[Dict[str, Any]]:
    want = _norm_word(trigger)
    if not want:
        return None
    for item in words:
        if _norm_word(item.get("word") or "") == want:
            return item
    for item in words:
        if want in _norm_word(item.get("word") or ""):
            return item
    return None


def resolve_at_ms(item: Dict[str, Any], words: Sequence[Dict[str, Any]]) -> Optional[int]:
    if item.get("at_ms") is not None:
        try:
            return int(round(float(item["at_ms"])))
        except (TypeError, ValueError):
            return None
    trigger = item.get("trigger_word") or item.get("word")
    if trigger:
        hit = find_word(words, str(trigger))
        if hit:
            return int(hit["start_ms"])
    if item.get("at_sec") is not None:
        try:
            return int(round(float(item["at_sec"]) * 1000.0))
        except (TypeError, ValueError):
            return None
    return None


def _lock_item(item: Any, words: Sequence[Dict[str, Any]]) -> Any:
    if not isinstance(item, dict):
        return item
    locked = dict(item)
    at_ms = resolve_at_ms(locked, words)
    if at_ms is not None:
        locked["at_ms"] = at_ms
        locked["at_sec"] = round(at_ms / 1000.0, 4)
        locked["resolved"] = True
    return locked


def resolve_storyboard_triggers(board: Dict[str, Any], words: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    out = dict(board)
    shots = []
    for shot in board.get("shots") or []:
        if not isinstance(shot, dict):
            shots.append(shot)
            continue
        row = dict(shot)
        for key in ("props", "sfx", "events", "markers", "popins"):
            raw = row.get(key)
            if isinstance(raw, list):
                row[key] = [_lock_item(x, words) for x in raw]
        shots.append(row)
    out["shots"] = shots
    for key in ("sfx", "events", "markers", "props"):
        raw = out.get(key)
        if isinstance(raw, list):
            out[key] = [_lock_item(x, words) for x in raw]
    out["word_timings"] = list(words)
    return out


def write_kinetic_ass(words: Sequence[Dict[str, Any]], dest: Path, *, width: int, height: int) -> Path:
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(kinetic_ass(words, width=width, height=height), encoding="utf-8")
    return dest
