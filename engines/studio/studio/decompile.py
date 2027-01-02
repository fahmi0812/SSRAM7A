"""Lightweight shot-by-shot reference video decompiler.

Uses ffprobe + FFmpeg scdet + RMS audio peaks. Zero ML weights.
Writes only to the caller output dir or $SSRAM_DATA_DIR/tmp — never /tmp.
"""

import argparse
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

_HOME = Path(__file__).resolve().parent.parent
if str(_HOME) not in sys.path:
    sys.path.insert(0, str(_HOME))

from studio.fetch_ref import extract_reference_wav  # noqa: E402

MIN_HOLD_SEC = 0.55
SCD_THRESHOLD = 8.0
RMS_WINDOW_SEC = 0.05
BEAT_PEAK_RATIO = 1.55
RSS_LIMIT_MIB = 120.0

_SCD_TIME_RE = re.compile(
    r"lavfi\.scd\.(?:time|pts_time)[=:]\s*([0-9]+(?:\.[0-9]+)?)", re.I
)
_SCD_SCORE_RE = re.compile(r"lavfi\.scd\.score[=:]\s*([0-9]+(?:\.[0-9]+)?)", re.I)
_PTS_RE = re.compile(r"pts_time:([0-9]+(?:\.[0-9]+)?)")
_SCENE_RE = re.compile(r"lavfi\.scene_score[=:]\s*([0-9]+(?:\.[0-9]+)?)")


def _ensure_tmpdir() -> Path:
    data = os.environ.get("SSRAM_DATA_DIR") or os.environ.get("MUSE7_DATA_DIR")
    if data:
        tmp = Path(data) / "tmp"
    else:
        tmp = Path.home() / ".ssram" / "tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    os.environ["TMPDIR"] = str(tmp)
    os.environ["TMP"] = str(tmp)
    os.environ["TEMP"] = str(tmp)
    return tmp


def _ffmpeg() -> str:
    path = shutil.which("ffmpeg")
    if not path:
        raise RuntimeError("ffmpeg binary not found on PATH")
    return path


def _ffprobe() -> str:
    path = shutil.which("ffprobe")
    if not path:
        raise RuntimeError("ffprobe binary not found on PATH")
    return path


def _run(cmd: Sequence[str], *, timeout: int = 60) -> subprocess.CompletedProcess:
    return subprocess.run(
        list(cmd),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=timeout,
        env=_ffmpeg_env(),
    )


def peak_rss_mib() -> float:
    """High-water RSS in MiB from /proc when available, else getrusage."""
    try:
        status = Path("/proc/self/status").read_text(encoding="utf-8")
        hwm = 0.0
        rss = 0.0
        for line in status.splitlines():
            if line.startswith("VmHWM:"):
                hwm = float(line.split()[1]) / 1024.0
            elif line.startswith("VmRSS:"):
                rss = float(line.split()[1]) / 1024.0
        child = 0.0
        try:
            import resource

            child = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / 1024.0
        except Exception:
            child = 0.0
        return max(hwm, rss, child)
    except Exception:
        try:
            import resource

            self_kb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            child_kb = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
            return max(self_kb, child_kb) / 1024.0
        except Exception:
            return 0.0


def probe_video(path: Path) -> Dict[str, Any]:
    cmd = [
        _ffprobe(),
        "-v",
        "error",
        "-show_entries",
        "stream=codec_type,width,height,r_frame_rate,avg_frame_rate,sample_rate,channels",
        "-show_entries",
        "format=duration,size",
        "-of",
        "json",
        str(path),
    ]
    res = _run(cmd, timeout=20)
    if res.returncode != 0:
        raise RuntimeError(f"ffprobe failed: {(res.stderr or b'').decode('utf-8', 'replace')}")
    data = json.loads((res.stdout or b"{}").decode("utf-8", "replace") or "{}")
    width, height, fps = 360, 640, 24.0
    has_audio = False
    sample_rate = 16000
    for stream in data.get("streams") or []:
        if stream.get("codec_type") == "video" and width == 360:
            width = int(stream.get("width") or width)
            height = int(stream.get("height") or height)
            rate = str(stream.get("avg_frame_rate") or stream.get("r_frame_rate") or "24/1")
            if "/" in rate:
                num, den = rate.split("/", 1)
                try:
                    fps = max(1.0, float(num) / max(float(den), 1e-6))
                except ValueError:
                    fps = 24.0
        if stream.get("codec_type") == "audio":
            has_audio = True
            try:
                sample_rate = int(stream.get("sample_rate") or sample_rate)
            except (TypeError, ValueError):
                pass
    duration = float((data.get("format") or {}).get("duration") or 0.0)
    return {
        "width": width,
        "height": height,
        "fps": round(fps, 3),
        "duration": duration,
        "has_audio": has_audio,
        "sample_rate": sample_rate,
        "size": int((data.get("format") or {}).get("size") or 0),
    }


def detect_scene_cuts(path: Path, duration: float) -> List[float]:
    """Return cut timestamps (seconds), always including 0 and duration."""
    cmd = [
        _ffmpeg(),
        "-nostdin",
        "-hide_banner",
        "-threads",
        "1",
        "-i",
        str(path),
        "-vf",
        f"scale=160:-2,scdet=threshold={SCD_THRESHOLD}",
        "-an",
        "-f",
        "null",
        "-",
    ]
    res = _run(cmd, timeout=90)
    blob = ((res.stderr or b"") + b"\n" + (res.stdout or b"")).decode("utf-8", "replace")
    cuts = {0.0}
    pending_score: Optional[float] = None
    pending_pts: Optional[float] = None
    for line in blob.splitlines():
        score_m = _SCD_SCORE_RE.search(line) or _SCENE_RE.search(line)
        time_m = _SCD_TIME_RE.search(line) or _PTS_RE.search(line)
        if score_m:
            try:
                pending_score = float(score_m.group(1))
            except ValueError:
                pending_score = None
        if time_m:
            try:
                pending_pts = float(time_m.group(1))
            except ValueError:
                pending_pts = None
        if pending_pts is not None and pending_score is not None:
            if pending_score >= SCD_THRESHOLD and 0.12 < pending_pts < max(duration - 0.08, 0.12):
                cuts.add(round(pending_pts, 3))
            pending_score = None
            pending_pts = None
        elif time_m and "scdet" in line.lower() and pending_pts is not None:
            if 0.12 < pending_pts < max(duration - 0.08, 0.12):
                cuts.add(round(pending_pts, 3))
            pending_pts = None
    if duration > 0:
        cuts.add(round(duration, 3))
    ordered = sorted(cuts)
    # Collapse cuts that land too close together.
    compact = [ordered[0]]
    for t in ordered[1:]:
        if t - compact[-1] >= 0.35:
            compact.append(t)
        elif t == ordered[-1]:
            compact[-1] = t
    if compact[-1] < duration - 1e-3:
        compact.append(round(duration, 3))
    if len(compact) < 2:
        compact = [0.0, round(max(duration, 0.5), 3)]
    # Solid-color concat cuts can sit under scdet; confirm with cheap frame diffs.
    step = 0.25 if duration <= 20 else max(0.35, duration / 48.0)
    diffs = _frame_diff_cuts(path, duration, step=step)
    merged = sorted(set(compact) | set(diffs))
    cleaned = [merged[0]]
    for t in merged[1:]:
        if t - cleaned[-1] >= 0.35:
            cleaned.append(t)
        elif t == merged[-1]:
            cleaned[-1] = t
    if cleaned[-1] < duration - 1e-3:
        cleaned.append(round(duration, 3))
    return cleaned


def _ffmpeg_env() -> Dict[str, str]:
    env = os.environ.copy()
    tmp = _ensure_tmpdir()
    env["TMPDIR"] = str(tmp)
    env["TMP"] = str(tmp)
    env["TEMP"] = str(tmp)
    return env


def _iter_scaled_rgb(path: Path, width: int, height: int):
    """Yield rgb24 frames from one sequential decode. One ffmpeg process."""
    cmd = [
        _ffmpeg(),
        "-nostdin",
        "-hide_banner",
        "-loglevel",
        "error",
        "-threads",
        "1",
        "-i",
        str(path),
        "-vf",
        f"scale={width}:{height},format=rgb24",
        "-an",
        "-f",
        "rawvideo",
        "-",
    ]
    proc = subprocess.Popen(
        cmd,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        env=_ffmpeg_env(),
    )
    frame_size = width * height * 3
    try:
        assert proc.stdout is not None
        while True:
            buf = proc.stdout.read(frame_size)
            if not buf or len(buf) < frame_size:
                break
            yield buf
    finally:
        if proc.stdout is not None:
            proc.stdout.close()
        if proc.poll() is None:
            proc.kill()
        proc.wait(timeout=90)


def _sample_times(duration: float, step: float) -> List[float]:
    times: List[float] = []
    t = 0.0
    while t < duration - 0.05:
        times.append(t)
        t += step
    return times


def _frames_at_times(path: Path, times: Sequence[float], fps: float, width: int, height: int) -> List[bytes]:
    wanted: Dict[int, List[int]] = {}
    for i, ts in enumerate(times):
        idx = int(max(0.0, ts) * fps + 1e-6)
        wanted.setdefault(idx, []).append(i)
    out = [b""] * len(times)
    last = b""
    if not times:
        return out
    max_idx = max(wanted)
    for i, frame in enumerate(_iter_scaled_rgb(path, width, height)):
        last = frame
        slots = wanted.get(i)
        if slots:
            for slot in slots:
                out[slot] = frame
        if i >= max_idx:
            break
    if last:
        for i, frame in enumerate(out):
            if not frame:
                out[i] = last
    return out


def _frame_diff_cuts(path: Path, duration: float, step: float = 0.25) -> List[float]:
    cuts = {0.0, round(max(duration, 0.0), 3)}
    times = _sample_times(duration, step)
    if not times:
        return sorted(cuts)
    fps = float(probe_video(path).get("fps") or 24.0)
    frames = _frames_at_times(path, times, fps, 32, 32)
    prev = b""
    for t, frame in zip(times, frames):
        if prev and frame and len(prev) == len(frame):
            diff = 0.0
            for i in range(len(frame)):
                diff += abs(frame[i] - prev[i])
            mean = diff / max(len(frame), 1) / 255.0
            if mean >= 0.18 and 0.12 < t < duration - 0.08:
                cuts.add(round(t, 3))
        if frame:
            prev = frame
    return sorted(cuts)


def _decode_mono_pcm(path: Path, rate: int = 16000) -> Tuple[List[float], int]:
    cmd = [
        _ffmpeg(),
        "-nostdin",
        "-hide_banner",
        "-loglevel",
        "error",
        "-threads",
        "1",
        "-i",
        str(path),
        "-vn",
        "-ac",
        "1",
        "-ar",
        str(rate),
        "-f",
        "s16le",
        "-",
    ]
    res = _run(cmd, timeout=90)
    raw = res.stdout or b""
    if res.returncode != 0 or not raw:
        return [], rate
    n = len(raw) // 2
    samples = [0.0] * n
    for i in range(n):
        samples[i] = struct.unpack_from("<h", raw, i * 2)[0] / 32768.0
    return samples, rate


def rms_envelope(samples: Sequence[float], rate: int, window_sec: float = RMS_WINDOW_SEC) -> List[Dict[str, float]]:
    win = max(1, int(rate * window_sec))
    out: List[Dict[str, float]] = []
    if not samples:
        return out
    for start in range(0, len(samples), win):
        chunk = samples[start : start + win]
        if not chunk:
            continue
        acc = 0.0
        peak = 0.0
        for s in chunk:
            acc += s * s
            a = abs(s)
            if a > peak:
                peak = a
        rms = math.sqrt(acc / len(chunk))
        t = start / float(rate)
        out.append({"t": round(t, 4), "rms": round(rms, 6), "peak": round(peak, 6)})
    return out


def detect_beats(envelope: Sequence[Dict[str, float]]) -> List[Dict[str, float]]:
    if len(envelope) < 3:
        return []
    values = [float(e["rms"]) for e in envelope]
    mean = sum(values) / len(values)
    thresh = max(mean * BEAT_PEAK_RATIO, 0.02)
    beats: List[Dict[str, float]] = []
    last_t = -1.0
    for i in range(1, len(envelope) - 1):
        rms = values[i]
        if rms >= thresh and rms >= values[i - 1] and rms >= values[i + 1]:
            t = float(envelope[i]["t"])
            if t - last_t >= 0.18:
                beats.append({"t": round(t, 3), "rms": round(rms, 5), "kind": "peak"})
                last_t = t
    return beats


def _stats_from_rgb_frames(frames: Sequence[bytes]) -> Dict[str, float]:
    brightness = 0.0
    motion = 0.0
    if frames:
        pix = frames[0]
        n = max(1, len(pix) // 3)
        acc = 0.0
        for i in range(0, len(pix) - 2, 3):
            acc += 0.2126 * pix[i] + 0.7152 * pix[i + 1] + 0.0722 * pix[i + 2]
        brightness = acc / n / 255.0
    if len(frames) == 2 and len(frames[0]) == len(frames[1]):
        diff = 0.0
        a, b = frames[0], frames[1]
        count = min(len(a), len(b))
        for i in range(count):
            diff += abs(a[i] - b[i])
        motion = diff / max(count, 1) / 255.0
    return {"brightness": round(brightness, 4), "motion_energy": round(motion, 4)}


def _sample_shots_stats(path: Path, cuts: Sequence[float], fps: float) -> List[Dict[str, float]]:
    times: List[float] = []
    for i in range(len(cuts) - 1):
        start, end = float(cuts[i]), float(cuts[i + 1])
        mid = start + max(0.04, (end - start) * 0.5)
        times.extend((start + 0.02, mid))
    decoded = _frames_at_times(path, times, fps, 48, 48)
    out: List[Dict[str, float]] = []
    for i in range(0, len(decoded), 2):
        pair = [f for f in decoded[i : i + 2] if f]
        out.append(_stats_from_rgb_frames(pair))
    return out


def _cut_rhythm(shots: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    durs = [float(s["duration"]) for s in shots]
    if not durs:
        return {"mean_sec": 0.0, "min_sec": 0.0, "max_sec": 0.0, "cuts_per_10s": 0.0, "label": "empty"}
    mean = sum(durs) / len(durs)
    total = sum(durs)
    cps = (max(0, len(durs) - 1) / max(total, 1e-6)) * 10.0
    if mean < 1.2:
        label = "rapid"
    elif mean < 2.4:
        label = "snappy"
    elif mean < 4.0:
        label = "steady"
    else:
        label = "held"
    return {
        "mean_sec": round(mean, 3),
        "min_sec": round(min(durs), 3),
        "max_sec": round(max(durs), 3),
        "cuts_per_10s": round(cps, 3),
        "label": label,
    }


def _pose_holds(duration: float) -> List[Tuple[str, str, float]]:
    """prep -> action -> peak -> settle with hold >= 0.55s."""
    roles = [("prep", "prep"), ("action", "action"), ("peak", "peak"), ("settle", "settle")]
    usable = max(duration, MIN_HOLD_SEC * 2)
    if usable >= MIN_HOLD_SEC * 4:
        hold = max(MIN_HOLD_SEC, usable / 4.0)
        return [(pid, role, round(hold, 3)) for pid, role in roles]
    hold = max(MIN_HOLD_SEC, usable / 2.0)
    return [("prep", "prep", round(hold, 3)), ("settle", "settle", round(hold, 3))]


def build_storyboard(
    meta: Dict[str, Any],
    shots: Sequence[Dict[str, Any]],
    *,
    brain: Optional[Dict[str, Any]] = None,
    mode: str = "",
) -> Dict[str, Any]:
    board_shots = []
    for i, shot in enumerate(shots):
        sid = f"s{i + 1}"
        poses = []
        for pid, role, hold in _pose_holds(float(shot["duration"])):
            poses.append(
                {
                    "id": f"{sid}_{pid}",
                    "role": role,
                    "path": f"cels/{sid}_{pid}.png",
                    "hold_sec": hold,
                }
            )
        board_shots.append(
            {
                "id": sid,
                "start_sec": shot["start"],
                "end_sec": shot["end"],
                "duration_sec": shot["duration"],
                "brightness": shot.get("brightness"),
                "motion_energy": shot.get("motion_energy"),
                "poses": poses,
            }
        )
    payload: Dict[str, Any] = {
        "width": int(meta.get("width") or 360),
        "height": int(meta.get("height") or 640),
        "fps": int(round(float(meta.get("fps") or 24))),
        "transition_sec": 0.26,
        "source": "decompile",
        "mode": mode or "remake",
        "has_audio": bool(meta.get("has_audio")),
        "reference_audio_path": str(meta.get("reference_audio_path") or ""),
        "shots": board_shots,
        "notes": "Skeleton only. Replace cels/*.png before ssram render. Do not copy the reference verbatim.",
    }
    if brain:
        payload["brain"] = brain
        payload["default_avoided"] = brain.get("default_avoided")
        payload["fresh_angle"] = brain.get("fresh_angle")
    return payload


def _aspect_label(width: int, height: int) -> str:
    w, h = max(1, int(width)), max(1, int(height))
    a, b = w, h
    while b:
        a, b = b, a % b
    return f"{w // a}:{h // a}"


def _first_frame_flags(path: Path) -> Dict[str, Any]:
    cmd = [
        _ffmpeg(),
        "-nostdin",
        "-hide_banner",
        "-loglevel",
        "error",
        "-threads",
        "1",
        "-i",
        str(path),
        "-frames:v",
        "1",
        "-vf",
        "scale=64:64,format=gray",
        "-f",
        "rawvideo",
        "-",
    ]
    res = _run(cmd, timeout=15)
    raw = res.stdout or b""
    if res.returncode != 0 or len(raw) < 64 * 64:
        return {"black": False, "blurred": False, "brightness": None, "sharpness": None}
    pixels = list(raw[: 64 * 64])
    brightness = sum(pixels) / float(len(pixels))
    # Laplacian-style sharpness on the 64x64 gray frame.
    acc = 0.0
    n = 0
    for y in range(1, 63):
        row = y * 64
        for x in range(1, 63):
            i = row + x
            lap = (
                -4 * pixels[i]
                + pixels[i - 1]
                + pixels[i + 1]
                + pixels[i - 64]
                + pixels[i + 64]
            )
            acc += float(lap * lap)
            n += 1
    sharpness = acc / float(max(n, 1))
    variance = sum((p - brightness) ** 2 for p in pixels) / float(len(pixels))
    return {
        "black": brightness < 12.0,
        # A flat color card has near-zero sharpness; only flag blur when the frame has detail.
        "blurred": variance >= 20.0 and sharpness < 40.0,
        "brightness": round(brightness, 3),
        "sharpness": round(sharpness, 3),
        "variance": round(variance, 3),
    }


def write_contact_sheet(video: Path, dest: Path, duration: float) -> Dict[str, Any]:
    frames = max(1, int(math.ceil(max(duration, 0.5) * 2.0)))
    cols = min(4, frames)
    rows = int(math.ceil(frames / float(cols)))
    stamps = [round(i / 2.0, 3) for i in range(frames)]
    font = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    draw = ""
    if Path(font).is_file():
        draw = (
            f",drawtext=fontfile={font}:text='%{{pts\\:hms}}':x=4:y=4:"
            "fontsize=14:fontcolor=white:box=1:boxcolor=black@0.55"
        )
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
        str(video),
        "-vf",
        f"fps=2,scale=160:-2{draw},tile={cols}x{rows}",
        "-frames:v",
        "1",
        "-q:v",
        "4",
        str(dest),
    ]
    res = _run(cmd, timeout=40)
    if res.returncode != 0 or not dest.is_file():
        raise RuntimeError(f"contact sheet failed: {(res.stderr or b'').decode('utf-8', 'replace')}")
    index = dest.with_suffix(".json")
    index.write_text(
        json.dumps({"fps": 2, "timestamps_sec": stamps, "sheet": dest.name}, indent=2) + "\n",
        encoding="utf-8",
    )
    return {"path": str(dest), "index": str(index), "timestamps_sec": stamps, "fps": 2}


RIGHTS_GUARD: Dict[str, bool] = {
    "require_authorized_footage": True,
    "original_virtual_character_only": True,
    "forbid_unconsented_face_clone": True,
}


def select_test_clip(
    shots: Sequence[Dict[str, Any]],
    first_frame: Optional[Dict[str, Any]] = None,
) -> Optional[Dict[str, Any]]:
    """Pick the best representative test-clip shot before burning full-video quota."""
    if not shots:
        return None
    ff = first_frame or {}
    bad_first = bool(ff.get("black")) or bool(ff.get("blurred"))
    best: Optional[Dict[str, Any]] = None
    best_score = -1e9
    for pos, shot in enumerate(shots):
        idx = int(shot.get("index") or (pos + 1))
        dur = float(shot.get("duration") or 0.0)
        motion = float(shot.get("motion_energy") or 0.0)
        score = motion
        reasons: List[str] = []
        if 1.5 <= dur <= 6.0:
            score += 0.15
            reasons.append("1.5-6.0s sweet-spot duration")
        elif dur < 0.7:
            score -= 0.25
        elif dur > 12.0:
            score -= 0.10
        if idx == 1 and bad_first:
            score -= 0.20
        elif idx == 1:
            reasons.append("clean opening frame")
        if motion > 0:
            reasons.append(f"motion_energy={motion:.3f}")
        if score > best_score:
            best_score = score
            best = {
                "shot_index": idx,
                "start": round(float(shot.get("start") or 0.0), 3),
                "end": round(float(shot.get("end") or 0.0), 3),
                "duration": round(dur, 3),
                "motion_energy": round(motion, 4),
                "score": round(score, 4),
                "reason": ", ".join(reasons) if reasons else "highest representative beat",
            }
    return best


def render_video_md(
    video: Path,
    meta: Dict[str, Any],
    shots: Sequence[Dict[str, Any]],
    rhythm: Dict[str, Any],
    beats: Sequence[Dict[str, Any]],
    *,
    brain: Optional[Dict[str, Any]] = None,
    test_clip: Optional[Dict[str, Any]] = None,
) -> str:
    lines = [
        f"# VIDEO decompile — {video.name}",
        "",
        f"- Duration: {float(meta['duration']):.6f}s",
        f"- Resolution: {meta['width']}x{meta['height']}",
        f"- Aspect: {meta.get('aspect') or _aspect_label(int(meta['width']), int(meta['height']))}",
        f"- FPS: {meta['fps']}",
        f"- First frame black: {'true' if (meta.get('first_frame') or {}).get('black') else 'false'}",
        f"- First frame blurred: {'true' if (meta.get('first_frame') or {}).get('blurred') else 'false'}",
        f"- Contact sheet: {meta.get('contact_sheet') or ''}",
        f"- Audio: {'yes' if meta.get('has_audio') else 'no'}",
        f"- has_audio: {'true' if meta.get('has_audio') else 'false'}",
        f"- reference_audio_path: {meta.get('reference_audio_path') or ''}",
        f"- Shots: {len(shots)}",
        f"- Cut rhythm: {rhythm.get('label')} (mean {rhythm.get('mean_sec')}s, {rhythm.get('cuts_per_10s')} cuts/10s)",
        "",
        "## Shot table",
        "",
        "| # | start | end | duration | brightness | motion |",
        "| ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for i, shot in enumerate(shots, 1):
        lines.append(
            f"| {i} | {shot['start']:.3f} | {shot['end']:.3f} | {shot['duration']:.3f} | "
            f"{shot.get('brightness', 0):.3f} | {shot.get('motion_energy', 0):.3f} |"
        )
    lines.extend(["", "## Audio beat grid", ""])
    if not beats:
        lines.append("_No RMS peaks detected._")
    else:
        lines.append("| t | rms | kind |")
        lines.append("| ---: | ---: | :--- |")
        for beat in beats:
            lines.append(f"| {beat['t']:.3f} | {beat['rms']:.4f} | {beat.get('kind', 'peak')} |")
    if test_clip:
        lines.extend(
            [
                "",
                "## Recommended test clip (generate first)",
                "",
                f"- Shot #{test_clip['shot_index']} ({test_clip['start']:.3f}s–{test_clip['end']:.3f}s, "
                f"duration {test_clip['duration']:.3f}s, motion {test_clip['motion_energy']:.3f})",
                f"- Why: {test_clip['reason']}",
                "- Rights guard: authorized/self-shot/mannequin footage + original adult virtual character only; never clone real unconsented faces.",
            ]
        )
    if brain:
        lines.extend(
            [
                "",
                "## Anti-generic remake angle",
                "",
                f"- Default avoided: {brain.get('default_avoided', '')}",
                f"- Fresh angle: {brain.get('fresh_angle', '')}",
                "",
                "Remake and `/riset` must not copy this reference verbatim.",
            ]
        )
    lines.append("")
    return "\n".join(lines)


def decompile_video(
    video: Path,
    out_dir: Path,
    *,
    mode: str = "",
    brain: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    _ensure_tmpdir()
    video = Path(video)
    out_dir = Path(out_dir)
    if not video.is_file():
        raise FileNotFoundError(f"video missing: {video}")
    out_dir.mkdir(parents=True, exist_ok=True)

    meta = probe_video(video)
    duration = float(meta["duration"] or 0.0)
    cuts = detect_scene_cuts(video, duration)
    shots: List[Dict[str, Any]] = []
    shot_stats = _sample_shots_stats(video, cuts, float(meta.get("fps") or 24.0))
    for i in range(len(cuts) - 1):
        start, end = float(cuts[i]), float(cuts[i + 1])
        stats = shot_stats[i] if i < len(shot_stats) else {"brightness": 0.0, "motion_energy": 0.0}
        shots.append(
            {
                "index": i + 1,
                "start": round(start, 3),
                "end": round(end, 3),
                "duration": round(max(0.0, end - start), 3),
                **stats,
            }
        )
    samples, rate = _decode_mono_pcm(video) if meta.get("has_audio") else ([], 16000)
    envelope = rms_envelope(samples, rate)
    beats = detect_beats(envelope)
    rhythm = _cut_rhythm(shots)
    reference_audio_path = ""
    if meta.get("has_audio"):
        wav_path = out_dir / "reference_audio.wav"
        extract_reference_wav(video, wav_path)
        reference_audio_path = str(wav_path)
    meta["reference_audio_path"] = reference_audio_path
    meta["aspect"] = _aspect_label(int(meta["width"]), int(meta["height"]))
    meta["first_frame"] = _first_frame_flags(video)
    sheet = write_contact_sheet(video, out_dir / "contact_sheet.jpg", duration)
    meta["contact_sheet"] = sheet["path"]
    test_clip = select_test_clip(shots, meta["first_frame"])
    rights_guard = dict(RIGHTS_GUARD)
    board = build_storyboard(meta, shots, brain=brain, mode=mode)
    board["duration"] = meta["duration"]
    board["fps"] = meta["fps"]
    board["aspect"] = meta["aspect"]
    board["first_frame"] = meta["first_frame"]
    board["contact_sheet"] = sheet
    board["recommended_test_clip"] = test_clip
    board["rights_guard"] = rights_guard
    md = render_video_md(video, meta, shots, rhythm, beats, brain=brain, test_clip=test_clip)
    video_md = out_dir / "VIDEO.md"
    storyboard = out_dir / "storyboard.json"
    video_md.write_text(md, encoding="utf-8")
    storyboard.write_text(json.dumps(board, indent=2) + "\n", encoding="utf-8")
    rss = peak_rss_mib()
    payload = {
        "ok": True,
        "video": str(video),
        "out_dir": str(out_dir),
        "video_md": str(video_md),
        "storyboard": str(storyboard),
        "duration": meta["duration"],
        "width": meta["width"],
        "height": meta["height"],
        "fps": meta["fps"],
        "aspect": meta.get("aspect"),
        "first_frame": meta.get("first_frame"),
        "contact_sheet": sheet,
        "recommended_test_clip": test_clip,
        "rights_guard": rights_guard,
        "has_audio": bool(meta.get("has_audio")),
        "reference_audio_path": reference_audio_path,
        "shots": shots,
        "cut_rhythm": rhythm,
        "beats": beats,
        "beat_count": len(beats),
        "peak_rss_mib": round(rss, 3),
        "rss_limit_mib": RSS_LIMIT_MIB,
        "tmpdir": str(_ensure_tmpdir()),
        "mode": mode or "",
    }
    if brain:
        payload["brain"] = brain
        payload["default_avoided"] = brain.get("default_avoided")
        payload["fresh_angle"] = brain.get("fresh_angle")
    if rss >= RSS_LIMIT_MIB:
        payload["ok"] = False
        payload["errors"] = [f"decompile peak RSS {rss:.1f} MiB >= {RSS_LIMIT_MIB}"]
    return payload


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="SSRAM reference video decompiler")
    parser.add_argument("video")
    parser.add_argument("--out", default="")
    parser.add_argument("--mode", default="")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--brain-json", default="")
    args = parser.parse_args(argv)
    video = Path(args.video)
    out = Path(args.out) if args.out else (_ensure_tmpdir() / f"decompile-{video.stem}")
    brain = None
    if args.brain_json:
        brain = json.loads(Path(args.brain_json).read_text(encoding="utf-8"))
    try:
        payload = decompile_video(video, out, mode=args.mode, brain=brain)
    except Exception as exc:
        payload = {"ok": False, "errors": [str(exc)]}
        print(json.dumps(payload, indent=2 if args.json else None))
        return 1
    print(json.dumps(payload, indent=2 if args.json else None))
    return 0 if payload.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
