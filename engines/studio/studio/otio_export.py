"""Export an assembled edit.json timeline to OpenTimelineIO."""

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

LICENSE_NOTE = "OpenTimelineIO 0.17.0 Apache-2.0"
NOT_CARRIED = (
    "OTIO carries clip order, trims, track layout, and markers. "
    "Color grade, burned subtitles, loudness, and ffmpeg filters are not stored. "
    "Keep the sidecar SRT next to the .otio for manual subtitle repair."
)


def _require_otio():
    try:
        import opentimelineio as otio
    except ImportError as exc:
        raise RuntimeError(
            "opentimelineio is required for timeline export. "
            "pip install -r engines/studio/requirements.txt"
        ) from exc
    return otio


def _clip_duration(clip: Dict[str, Any], probed: float) -> float:
    start = float(clip.get("in_sec") or clip.get("start_sec") or 0.0)
    end = clip.get("out_sec")
    if end is None:
        end = clip.get("end_sec")
    if end is None:
        return max(0.0, probed - start)
    return max(0.0, float(end) - start)


def export_otio(
    edit: Dict[str, Any],
    dest: Path,
    *,
    project: Optional[Path] = None,
    fps: Optional[float] = None,
) -> Dict[str, Any]:
    otio = _require_otio()
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    root = Path(project) if project is not None else dest.parent
    rate = float(fps or edit.get("fps") or 30)
    timeline = otio.schema.Timeline(name=str(edit.get("name") or dest.stem))
    timeline.metadata["ssram"] = {
        "not_carried": NOT_CARRIED,
        "license": LICENSE_NOTE,
        "subtitles": edit.get("subtitles") or "",
    }

    video = otio.schema.Track(name="V1", kind=otio.schema.TrackKind.Video)
    audio_native = otio.schema.Track(name="A1-native", kind=otio.schema.TrackKind.Audio)
    cursor = 0.0
    clip_count = 0
    for index, raw in enumerate(edit.get("clips") or []):
        if not isinstance(raw, dict):
            continue
        rel = str(raw.get("path") or "")
        src = Path(rel)
        if not src.is_absolute():
            src = root / src
        probed = float(raw.get("source_duration_sec") or 0.0)
        duration = float(raw.get("duration_sec") or _clip_duration(raw, probed))
        start = float(raw.get("in_sec") or raw.get("start_sec") or 0.0)
        source_range = otio.opentime.TimeRange(
            start_time=otio.opentime.RationalTime(start * rate, rate),
            duration=otio.opentime.RationalTime(duration * rate, rate),
        )
        media = otio.schema.ExternalReference(
            target_url=src.resolve().as_uri(),
            available_range=otio.opentime.TimeRange(
                start_time=otio.opentime.RationalTime(0, rate),
                duration=otio.opentime.RationalTime(max(probed, start + duration) * rate, rate),
            ),
        )
        name = str(raw.get("id") or src.stem or f"clip{index+1}")
        video.append(otio.schema.Clip(name=name, media_reference=media, source_range=source_range))
        if raw.get("has_audio", True) and not edit.get("audio", {}).get("mix"):
            audio_native.append(
                otio.schema.Clip(name=name, media_reference=media, source_range=source_range)
            )
        marker_name = name
        video[-1].markers.append(
            otio.schema.Marker(
                name=marker_name,
                marked_range=otio.opentime.TimeRange(
                    start_time=otio.opentime.RationalTime(0, rate),
                    duration=otio.opentime.RationalTime(duration * rate, rate),
                ),
            )
        )
        cursor += duration
        clip_count += 1

    timeline.tracks.append(video)
    if len(audio_native) > 0:
        timeline.tracks.append(audio_native)

    extra_audio = edit.get("audio") if isinstance(edit.get("audio"), dict) else {}
    for key, track_name in (("mix", "A-mix"), ("bgm", "A-bgm"), ("ambience", "A-ambience")):
        path_raw = extra_audio.get(key)
        if not path_raw:
            continue
        src = Path(str(path_raw))
        if not src.is_absolute():
            src = root / src
        track = otio.schema.Track(name=track_name, kind=otio.schema.TrackKind.Audio)
        media = otio.schema.ExternalReference(target_url=src.resolve().as_uri())
        track.append(
            otio.schema.Clip(
                name=track_name,
                media_reference=media,
                source_range=otio.opentime.TimeRange(
                    start_time=otio.opentime.RationalTime(0, rate),
                    duration=otio.opentime.RationalTime(cursor * rate, rate),
                ),
            )
        )
        timeline.tracks.append(track)

    for beat in edit.get("intentional_silence") or []:
        if not isinstance(beat, dict):
            continue
        start = float(beat.get("start_sec") or 0.0)
        end = float(beat.get("end_sec") or start)
        timeline.tracks[0].markers.append(
            otio.schema.Marker(
                name="intentional_silence",
                marked_range=otio.opentime.TimeRange(
                    start_time=otio.opentime.RationalTime(start * rate, rate),
                    duration=otio.opentime.RationalTime(max(0.0, end - start) * rate, rate),
                ),
                metadata={"reason": beat.get("reason") or "deliberate beat"},
            )
        )

    otio.adapters.write_to_file(timeline, str(dest))
    loaded = otio.adapters.read_from_file(str(dest))
    loaded_clips = list(loaded.video_tracks()[0]) if loaded.video_tracks() else []
    return {
        "ok": True,
        "path": str(dest),
        "clip_count": clip_count,
        "loaded_clip_count": len(loaded_clips),
        "duration_sec": round(cursor, 4),
        "fps": rate,
        "not_carried": NOT_CARRIED,
        "subtitles": edit.get("subtitles") or "",
    }


def export_otio_file(edit_path: Path, dest: Path, *, project: Optional[Path] = None) -> Dict[str, Any]:
    edit = json.loads(Path(edit_path).read_text(encoding="utf-8"))
    return export_otio(edit, dest, project=project or Path(edit_path).parent)
