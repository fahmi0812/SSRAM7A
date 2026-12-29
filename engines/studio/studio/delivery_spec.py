"""Per-platform delivery checks for TikTok and Instagram Reels."""

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from tools.media_qa import assert_safe_media_path

_SPECS_NAME = "delivery_specs.json"


def _repo_root() -> Path:
    here = Path(__file__).resolve()
    for parent in here.parents:
        candidate = parent / "registry" / _SPECS_NAME
        if candidate.is_file():
            return parent
    return here.parents[3]


def load_specs() -> Dict[str, Any]:
    path = _repo_root() / "registry" / _SPECS_NAME
    return json.loads(path.read_text(encoding="utf-8"))


def delivery_default() -> Dict[str, Any]:
    specs = load_specs()
    raw = specs.get("delivery_default") or {}
    return {
        "width": int(raw.get("width") or 1080),
        "height": int(raw.get("height") or 1920),
        "fps": int(raw.get("fps") or 30),
        "sample_rate": int(raw.get("sample_rate") or 48000),
    }


def _probe(mp4: Path) -> Dict[str, Any]:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise RuntimeError("ffprobe binary not found on PATH")
    cmd = [
        ffprobe,
        "-v",
        "error",
        "-show_format",
        "-show_streams",
        "-of",
        "json",
        str(mp4),
    ]
    res = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=20)
    if res.returncode != 0:
        raise RuntimeError(f"ffprobe failed: {(res.stderr or res.stdout or '').strip()}")
    return json.loads(res.stdout or "{}")


def _fps(stream: Dict[str, Any]) -> float:
    rate = str(stream.get("avg_frame_rate") or stream.get("r_frame_rate") or "0/1")
    if "/" in rate:
        num, den = rate.split("/", 1)
        try:
            return float(num) / max(float(den), 1e-9)
        except ValueError:
            return 0.0
    try:
        return float(rate)
    except ValueError:
        return 0.0


def probe_delivery(mp4_path: Path) -> Dict[str, Any]:
    safe = assert_safe_media_path(Path(mp4_path))
    data = _probe(safe)
    streams = data.get("streams") or []
    video = next((s for s in streams if s.get("codec_type") == "video"), {}) or {}
    audio = next((s for s in streams if s.get("codec_type") == "audio"), {}) or {}
    fmt = data.get("format") or {}
    duration = float(fmt.get("duration") or video.get("duration") or 0.0)
    size = int(fmt.get("size") or (safe.stat().st_size if safe.is_file() else 0))
    return {
        "path": str(safe),
        "width": int(video.get("width") or 0),
        "height": int(video.get("height") or 0),
        "fps": round(_fps(video), 3),
        "video_codec": str(video.get("codec_name") or ""),
        "pix_fmt": str(video.get("pix_fmt") or ""),
        "audio_codec": str(audio.get("codec_name") or ""),
        "sample_rate": int(audio.get("sample_rate") or 0),
        "channels": int(audio.get("channels") or 0),
        "duration_sec": round(duration, 4),
        "size_bytes": size,
        "bit_rate": int(fmt.get("bit_rate") or 0),
        "has_audio": bool(audio),
    }


def check_platform(probe: Dict[str, Any], platform: str, spec: Dict[str, Any]) -> Dict[str, Any]:
    errors: List[str] = []
    width = int(probe.get("width") or 0)
    height = int(probe.get("height") or 0)
    fps = float(probe.get("fps") or 0.0)
    duration = float(probe.get("duration_sec") or 0.0)
    size = int(probe.get("size_bytes") or 0)
    sample_rate = int(probe.get("sample_rate") or 0)
    short_side = min(width, height) if width and height else 0
    long_side = max(width, height) if width and height else 0

    if spec.get("min_width") and short_side < int(spec["min_width"]):
        errors.append(
            f"{platform}: resolution {width}x{height} is below minimum {spec['min_width']} px"
        )
    if spec.get("min_height") and long_side < int(spec["min_height"]) and short_side < int(spec["min_height"]):
        # Portrait Reels need the long side at least 720 as well when both mins are set.
        if int(spec.get("min_height") or 0) > int(spec.get("min_width") or 0):
            errors.append(
                f"{platform}: resolution {width}x{height} is below minimum height {spec['min_height']} px"
            )
    if spec.get("max_width") and width > int(spec["max_width"]):
        errors.append(f"{platform}: width {width} exceeds {spec['max_width']}")
    if spec.get("max_height") and height > int(spec["max_height"]):
        errors.append(f"{platform}: height {height} exceeds {spec['max_height']}")
    if spec.get("min_fps") and fps + 1e-6 < float(spec["min_fps"]):
        errors.append(f"{platform}: fps {fps:.2f} is below minimum {spec['min_fps']}")
    if spec.get("max_fps") and fps - 1e-6 > float(spec["max_fps"]):
        errors.append(f"{platform}: fps {fps:.2f} exceeds maximum {spec['max_fps']}")
    if spec.get("require_audio") and not probe.get("has_audio"):
        errors.append(f"{platform}: missing audio stream")
    if spec.get("max_sample_rate") and sample_rate > int(spec["max_sample_rate"]):
        errors.append(
            f"{platform}: audio sample rate {sample_rate} Hz exceeds {spec['max_sample_rate']} Hz"
        )
    if spec.get("audio_codec") and probe.get("audio_codec") and probe.get("audio_codec") not in spec["audio_codec"]:
        errors.append(f"{platform}: audio codec {probe.get('audio_codec')} is not allowed")
    if spec.get("video_codec") and probe.get("video_codec") and probe.get("video_codec") not in spec["video_codec"]:
        errors.append(f"{platform}: video codec {probe.get('video_codec')} is not allowed")
    if spec.get("min_duration_sec") and duration + 1e-6 < float(spec["min_duration_sec"]):
        errors.append(
            f"{platform}: duration {duration:.2f}s is below minimum {spec['min_duration_sec']}s"
        )
    if spec.get("max_duration_sec") and duration - 1e-6 > float(spec["max_duration_sec"]):
        errors.append(
            f"{platform}: duration {duration:.2f}s exceeds maximum {spec['max_duration_sec']}s"
        )
    if spec.get("max_bytes") and size > int(spec["max_bytes"]):
        errors.append(f"{platform}: file size {size} bytes exceeds {spec['max_bytes']}")
    if spec.get("max_video_bitrate") and int(probe.get("bit_rate") or 0) > int(spec["max_video_bitrate"]):
        errors.append(
            f"{platform}: bitrate {probe.get('bit_rate')} exceeds {spec['max_video_bitrate']}"
        )

    return {
        "ok": len(errors) == 0,
        "platform": platform,
        "label": spec.get("label") or platform,
        "source": spec.get("source"),
        "checked_on": spec.get("checked_on"),
        "errors": errors,
        "probe": probe,
    }


def check_delivery(
    mp4_path: Path,
    platforms: Optional[Sequence[str]] = None,
) -> Dict[str, Any]:
    specs = load_specs()
    catalog = specs.get("platforms") or {}
    wanted = list(platforms) if platforms else ["tiktok", "ig_reels"]
    probe = probe_delivery(Path(mp4_path))
    results = []
    errors: List[str] = []
    for name in wanted:
        spec = catalog.get(name)
        if not isinstance(spec, dict):
            errors.append(f"unknown delivery platform {name}")
            results.append({"ok": False, "platform": name, "errors": [f"unknown delivery platform {name}"]})
            continue
        row = check_platform(probe, name, spec)
        results.append(row)
        errors.extend(row.get("errors") or [])
    return {
        "ok": len(errors) == 0,
        "probe": probe,
        "platforms": results,
        "errors": errors,
        "delivery_default": delivery_default(),
    }


def check_delivery_defaults(mp4_path: Path) -> Dict[str, Any]:
    """Fail closed unless the master matches the internal 1080x1920 / 30 fps / 48 kHz default."""
    defaults = delivery_default()
    probe = probe_delivery(Path(mp4_path))
    errors: List[str] = []
    if (probe["width"], probe["height"]) != (defaults["width"], defaults["height"]):
        errors.append(
            f"delivery default resolution {defaults['width']}x{defaults['height']} required, "
            f"got {probe['width']}x{probe['height']}"
        )
    if abs(float(probe["fps"]) - float(defaults["fps"])) > 0.51:
        errors.append(f"delivery default fps {defaults['fps']} required, got {probe['fps']}")
    if probe.get("has_audio") and int(probe.get("sample_rate") or 0) != int(defaults["sample_rate"]):
        errors.append(
            f"delivery default audio {defaults['sample_rate']} Hz required, got {probe.get('sample_rate')}"
        )
    return {"ok": len(errors) == 0, "errors": errors, "probe": probe, "delivery_default": defaults}
