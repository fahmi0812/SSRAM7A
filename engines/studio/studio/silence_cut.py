"""Optional silence cut that shortens picture, audio, and subtitle times together."""

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from studio.video_qa import detect_silence_intervals
from studio.word_sync import load_word_timings

KEEP_PAD_SEC = 0.08
MIN_CUT_SEC = 0.35


def _ffmpeg() -> str:
    path = shutil.which("ffmpeg")
    if not path:
        raise RuntimeError("ffmpeg binary not found on PATH")
    return path


def keep_ranges(
    duration: float,
    silences: Sequence[Tuple[float, float]],
    *,
    min_cut: float = MIN_CUT_SEC,
    pad: float = KEEP_PAD_SEC,
) -> List[Tuple[float, float]]:
    cuts: List[Tuple[float, float]] = []
    for start, end in silences:
        span = float(end) - float(start)
        if span < float(min_cut):
            continue
        cut_start = min(float(duration), float(start) + float(pad))
        cut_end = max(0.0, float(end) - float(pad))
        if cut_end - cut_start >= float(min_cut) - float(pad):
            cuts.append((cut_start, cut_end))
    if not cuts:
        return [(0.0, float(duration))]
    keeps: List[Tuple[float, float]] = []
    cursor = 0.0
    for start, end in cuts:
        if start > cursor + 0.01:
            keeps.append((cursor, start))
        cursor = max(cursor, end)
    if cursor < float(duration) - 0.01:
        keeps.append((cursor, float(duration)))
    return keeps or [(0.0, float(duration))]


def remap_time(t: float, keeps: Sequence[Tuple[float, float]]) -> float:
    out = 0.0
    for start, end in keeps:
        if t <= start:
            return out
        if t < end:
            return out + (t - start)
        out += end - start
    return out


def remap_srt(src: Path, dest: Path, keeps: Sequence[Tuple[float, float]]) -> Path:
    words = load_word_timings(src)
    # Rebuild a simple SRT from remapped word groups is lossy; remap cue stamps directly.
    text = Path(src).read_text(encoding="utf-8")
    dest = Path(dest)
    if src.suffix.lower() == ".srt":
        dest.write_text(_remap_srt_text(text, keeps), encoding="utf-8")
        return dest
    dest.write_text(text, encoding="utf-8")
    _ = words
    return dest


def _stamp(ms: int) -> str:
    ms = max(0, int(ms))
    h = ms // 3600000
    ms %= 3600000
    m = ms // 60000
    ms %= 60000
    s = ms // 1000
    milli = ms % 1000
    return f"{h:02d}:{m:02d}:{s:02d},{milli:03d}"


def _parse_stamp(raw: str) -> int:
    raw = raw.strip().replace(".", ",")
    hms, milli = raw.split(",")
    h, m, s = [int(x) for x in hms.split(":")]
    return ((h * 60 + m) * 60 + s) * 1000 + int(milli)


def _remap_srt_text(text: str, keeps: Sequence[Tuple[float, float]]) -> str:
    blocks = text.replace("\r\n", "\n").strip().split("\n\n")
    out: List[str] = []
    index = 1
    for block in blocks:
        lines = [ln for ln in block.split("\n") if ln.strip()]
        if not lines:
            continue
        stamp_i = next((i for i, ln in enumerate(lines) if "-->" in ln), None)
        if stamp_i is None:
            continue
        left, right = [p.strip() for p in lines[stamp_i].split("-->")]
        start = remap_time(_parse_stamp(left) / 1000.0, keeps)
        end = remap_time(_parse_stamp(right.split()[0]) / 1000.0, keeps)
        if end <= start + 0.04:
            continue
        body = lines[stamp_i + 1 :]
        out.append(f"{index}\n{_stamp(int(round(start*1000)))} --> {_stamp(int(round(end*1000)))}\n" + "\n".join(body))
        index += 1
    return "\n\n".join(out) + ("\n" if out else "")


def cut_silence(
    src: Path,
    dest: Path,
    *,
    min_cut: float = MIN_CUT_SEC,
) -> Dict[str, Any]:
    src = Path(src)
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    silences, duration = detect_silence_intervals(src)
    keeps = keep_ranges(duration, silences, min_cut=min_cut)
    kept = sum(end - start for start, end in keeps)
    if abs(kept - duration) < 0.05 or len(keeps) == 1 and keeps[0][0] <= 0.01 and keeps[0][1] >= duration - 0.05:
        if src.resolve() != dest.resolve():
            dest.write_bytes(src.read_bytes())
        return {
            "ok": True,
            "cut": False,
            "duration_sec": duration,
            "kept_sec": duration,
            "keeps": [[a, b] for a, b in keeps],
            "output": str(dest),
        }

    filters: List[str] = []
    concat_in: List[str] = []
    for i, (start, end) in enumerate(keeps):
        filters.append(
            f"[0:v]trim=start={start:.3f}:end={end:.3f},setpts=PTS-STARTPTS[v{i}]"
        )
        filters.append(
            f"[0:a]atrim=start={start:.3f}:end={end:.3f},asetpts=PTS-STARTPTS[a{i}]"
        )
        concat_in.append(f"[v{i}][a{i}]")
    filters.append(f"{''.join(concat_in)}concat=n={len(keeps)}:v=1:a=1[v][a]")
    tmp = dest.with_suffix(".silence-cut.mp4")
    cmd = [
        _ffmpeg(),
        "-nostdin",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-threads",
        "1",
        "-i",
        str(src),
        "-filter_complex",
        ";".join(filters),
        "-map",
        "[v]",
        "-map",
        "[a]",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-ar",
        "48000",
        "-ac",
        "2",
        "-movflags",
        "+faststart",
        str(tmp),
    ]
    res = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=180)
    if res.returncode != 0 or not tmp.is_file():
        raise RuntimeError(f"silence cut failed: {(res.stderr or res.stdout or '').strip()}")
    tmp.replace(dest)
    return {
        "ok": True,
        "cut": True,
        "duration_sec": duration,
        "kept_sec": round(kept, 4),
        "keeps": [[round(a, 3), round(b, 3)] for a, b in keeps],
        "output": str(dest),
        "silences": [[round(a, 3), round(b, 3)] for a, b in silences],
    }


def write_keeps(path: Path, payload: Dict[str, Any]) -> None:
    Path(path).write_text(json.dumps(payload, indent=2), encoding="utf-8")
