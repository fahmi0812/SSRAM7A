"""Official SSRAM studio render: storyboard/cels -> MP4 with MOTION-01/02 + video_qa."""
import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

_HOME = Path(__file__).resolve().parent.parent
if str(_HOME) not in sys.path:
    sys.path.insert(0, str(_HOME))

from studio.anti_rewind import (
    MIN_HOLD_SEC,
    evaluate_visual_anti_rewind,
    file_sha256,
    load_storyboard,
    validate_pose_sequence,
)
from studio.audio_fx import generate_bgm
from studio.sfx_director import FORBIDDEN_SFX, contains_forbidden_sfx
from studio.video_qa import evaluate_video_qa
from studio.word_sync import load_word_timings, resolve_storyboard_triggers, write_kinetic_ass

STUDIO_MODES = ("komik", "ugc", "remake", "clip")
DEFAULT_TRANSITION = 0.26
AUDIO_EXTS = {".wav", ".mp3", ".m4a", ".ogg", ".flac"}
NO_AUDIO_ERROR = (
    "no real audio track provided (pass --audio or storyboard audio/dialogue_audio/tts; "
    "use --allow-placeholder-audio only for visual-only tests)"
)
AMBIENCE_VOLUME = 0.18
BGM_VOLUME = 0.14
MASTER_CHAIN = "alimiter=limit=0.95,loudnorm=I=-16:TP=-1.5:LRA=11"
GENTLE_CHAIN = "loudnorm=I=-15:TP=-1.5:LRA=14"
AFORMAT = "aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo"
DELIVERY_WIDTH = 1080
DELIVERY_HEIGHT = 1920
DELIVERY_FPS = 30
DELIVERY_RATE = 48000
REMAKE_AUDIO_MODES = ("reference_audio", "sync_for_platform", "original_3layer")
AUDIO_RIGHTS = ("own", "licensed", "reuse_accept_risk")
REUSE_ACCEPT_RISK_WARNING = (
    "Reference audio from a third-party URL was embedded with audio_rights=reuse_accept_risk. "
    "Risk of Content ID / copyright mute or claim. Adding the sound in-app at upload is safer."
)
DUCK_GAIN = 10.0 ** (-8.0 / 20.0)  # -8 dB while dialogue/SFX is active
NO_REFERENCE_AUDIO_ERROR = (
    "reference audio required (pass --reference-audio <wav> extracted by ssram fetch-ref; "
    "sync_for_platform is not an excuse for a silent render)"
)


def _ffmpeg() -> str:
    path = shutil.which("ffmpeg")
    if not path:
        raise RuntimeError("ffmpeg binary not found on PATH")
    return path


def _ensure_tmpdir() -> Path:
    data = os.environ.get("SSRAM_DATA_DIR") or os.environ.get("MUSE7_DATA_DIR")
    tmp = Path(data) / "tmp" if data else Path.home() / ".ssram" / "tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    os.environ["TMPDIR"] = str(tmp)
    os.environ["TMP"] = str(tmp)
    os.environ["TEMP"] = str(tmp)
    return tmp


def _probe(mp4: Path) -> Dict[str, Any]:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        return {}
    cmd = [
        ffprobe,
        "-v",
        "error",
        "-show_entries",
        "stream=codec_type,width,height,r_frame_rate",
        "-show_entries",
        "format=duration",
        "-of",
        "json",
        str(mp4),
    ]
    res = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=20)
    if res.returncode != 0:
        return {}
    try:
        return json.loads(res.stdout or "{}")
    except json.JSONDecodeError:
        return {}


def _video_dims(mp4: Path) -> tuple[int, int, int]:
    data = _probe(mp4)
    width, height, fps = 360, 640, 24
    for stream in data.get("streams") or []:
        if stream.get("codec_type") == "video":
            width = int(stream.get("width") or width)
            height = int(stream.get("height") or height)
            rate = str(stream.get("r_frame_rate") or "24/1")
            if "/" in rate:
                num, den = rate.split("/", 1)
                try:
                    fps = max(1, int(round(float(num) / max(float(den), 1e-6))))
                except ValueError:
                    fps = 24
            break
    return width, height, fps


def _resolve_image(project: Path, pose: Dict[str, Any]) -> Path:
    raw = pose.get("path") or pose.get("image") or pose.get("file")
    if not raw:
        raise FileNotFoundError(f"pose {pose.get('id')} missing path")
    p = Path(str(raw))
    if not p.is_absolute():
        p = project / p
    if not p.is_file():
        raise FileNotFoundError(f"missing cel image {p}")
    return p


def _fail(errors: Sequence[str], *, anti_rewind_ok: bool = False, gates: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    payload: Dict[str, Any] = {
        "ok": False,
        "video_qa_ok": False,
        "anti_rewind_ok": anti_rewind_ok,
        "engine": "engines/studio",
        "errors": [str(e) for e in errors],
        "audio_mode": "",
        "audio_tracks_count": 0,
    }
    if gates is not None:
        payload["gates"] = gates
    return payload


def _as_path_value(raw: Any) -> str:
    if raw is None:
        return ""
    if isinstance(raw, dict):
        return str(raw.get("path") or raw.get("file") or raw.get("audio") or "").strip()
    return str(raw).strip()


def _resolve_audio_file(project: Path, raw: Any, *, kind: str) -> Path:
    text = _as_path_value(raw)
    if not text:
        raise FileNotFoundError(f"{kind} path missing")
    p = Path(text)
    if not p.is_absolute():
        cwd_hit = Path.cwd() / p
        project_hit = project / p
        if cwd_hit.is_file():
            p = cwd_hit
        else:
            p = project_hit
    if not p.is_file():
        raise FileNotFoundError(f"missing {kind} file {p}")
    if p.suffix.lower() not in AUDIO_EXTS:
        raise ValueError(f"{kind} must be wav/mp3/m4a/ogg/flac: {p}")
    return p


def _resolve_subtitle_file(project: Path, raw: Any) -> Path:
    text = _as_path_value(raw)
    if not text:
        raise FileNotFoundError("subtitles path missing")
    p = Path(text)
    if not p.is_absolute():
        cwd_hit = Path.cwd() / p
        project_hit = project / p
        if cwd_hit.is_file():
            p = cwd_hit
        else:
            p = project_hit
    if not p.is_file():
        raise FileNotFoundError(f"missing subtitles file {p}")
    if p.suffix.lower() not in {".srt", ".ass"}:
        raise ValueError(f"subtitles must be srt or ass: {p}")
    return p


def _forbidden_blob(*parts: Any) -> str:
    return " ".join(str(p or "") for p in parts)


def _reject_forbidden_sfx(path: Path, extra: Any = None) -> None:
    blob = _forbidden_blob(path.name, path.stem, extra)
    if contains_forbidden_sfx(blob):
        raise ValueError(
            f"forbidden_sfx rejected fail-closed: {path.name} matches {FORBIDDEN_SFX}"
        )


def _float(raw: Any, default: float = 0.0) -> float:
    if raw is None or raw == "":
        return float(default)
    try:
        return float(raw)
    except (TypeError, ValueError):
        return float(default)


def _clip_starts(clips: Sequence[Dict[str, Any]], trans: float) -> List[float]:
    starts: List[float] = []
    t = 0.0
    for i, clip in enumerate(clips):
        starts.append(max(0.0, t))
        if i < len(clips) - 1:
            t += float(clip["hold"]) - trans
    return starts


def _shot_windows(
    shots: Sequence[Any],
    clips: Sequence[Dict[str, Any]],
    trans: float,
    duration: float,
) -> List[Dict[str, Any]]:
    starts = _clip_starts(clips, trans)
    windows: List[Dict[str, Any]] = []
    cursor = 0
    for shot in shots:
        if not isinstance(shot, dict):
            continue
        poses = shot.get("poses") or shot.get("cels") or shot.get("pose_sequence") or []
        n = len(poses)
        if n <= 0:
            continue
        start = starts[cursor] if cursor < len(starts) else 0.0
        next_idx = cursor + n
        end = starts[next_idx] if next_idx < len(starts) else float(duration)
        windows.append(
            {
                "shot": shot,
                "start_sec": float(start),
                "end_sec": float(max(end, start)),
                "clip_index": cursor,
            }
        )
        cursor += n
    return windows


def _dialogue_spec(shot: Dict[str, Any]) -> Optional[Any]:
    for key in ("audio", "dialogue_audio", "tts"):
        if shot.get(key) not in (None, ""):
            return shot.get(key)
    return None


def _iter_sfx_items(raw: Any) -> List[Any]:
    if raw in (None, "", []):
        return []
    if isinstance(raw, list):
        return list(raw)
    return [raw]


def _collect_audio_plan(
    project: Path,
    board: Dict[str, Any],
    shots: Sequence[Any],
    clips: Sequence[Dict[str, Any]],
    trans: float,
    duration: float,
    *,
    audio: Optional[str] = None,
    ambience: Optional[str] = None,
    bgm: Optional[str] = None,
    subtitles: Optional[str] = None,
) -> Dict[str, Any]:
    master_raw = audio or board.get("audio") or board.get("master_audio")
    ambience_raw = ambience or board.get("ambience")
    bgm_raw = bgm or board.get("bgm")
    sub_raw = subtitles or board.get("subtitles")

    master = _resolve_audio_file(project, master_raw, kind="master audio") if master_raw else None
    amb = _resolve_audio_file(project, ambience_raw, kind="ambience") if ambience_raw else None
    music = _resolve_audio_file(project, bgm_raw, kind="bgm") if bgm_raw else None
    subs = _resolve_subtitle_file(project, sub_raw) if sub_raw else None

    windows = _shot_windows(shots, clips, trans, duration)
    dialogue: List[Dict[str, Any]] = []
    sfx: List[Dict[str, Any]] = []

    for win in windows:
        shot = win["shot"]
        spec = _dialogue_spec(shot)
        if spec is None:
            continue
        path = _resolve_audio_file(project, spec, kind="dialogue")
        offset = 0.0
        volume = 1.0
        if isinstance(spec, dict):
            offset = _float(spec.get("audio_offset_sec"), _float(shot.get("audio_offset_sec"), 0.0))
            volume = _float(spec.get("volume"), _float(shot.get("volume"), 1.0))
        else:
            offset = _float(shot.get("audio_offset_sec"), 0.0)
            volume = _float(shot.get("volume"), 1.0)
        start = float(win["start_sec"]) + max(0.0, offset)
        remain = max(0.05, float(win["end_sec"]) - start)
        dialogue.append(
            {
                "path": path,
                "start_sec": start,
                "max_dur": remain,
                "volume": max(0.0, volume),
            }
        )
        for item in _iter_sfx_items(shot.get("sfx")):
            sfx.append(_normalize_sfx(project, item, shot_start=float(win["start_sec"])))

    for item in _iter_sfx_items(board.get("sfx")):
        sfx.append(_normalize_sfx(project, item, shot_start=0.0, absolute=True))

    tracks = 0
    if master is not None:
        tracks += 1
    tracks += len(dialogue)
    if amb is not None:
        tracks += 1
    if music is not None:
        tracks += 1
    tracks += len(sfx)

    has_layers = amb is not None or music is not None or bool(sfx)
    if has_layers:
        mode = "mixed_3layer"
    elif dialogue:
        mode = "per_shot_dialogue"
    elif master is not None:
        mode = "master_audio"
    else:
        mode = ""

    return {
        "master": master,
        "dialogue": dialogue,
        "ambience": amb,
        "bgm": music,
        "sfx": sfx,
        "subtitles": subs,
        "tracks": tracks,
        "audio_mode": mode,
        "has_real": tracks > 0,
        "has_voice": master is not None or bool(dialogue),
    }


def _normalize_sfx(
    project: Path,
    item: Any,
    *,
    shot_start: float,
    absolute: bool = False,
) -> Dict[str, Any]:
    if isinstance(item, dict):
        raw_path = item.get("path") or item.get("file") or item.get("sfx")
        tag = item.get("tag") or item.get("name") or item.get("id") or ""
        volume = _float(item.get("volume"), 0.7)
        if absolute or item.get("at_sec") is not None:
            at_sec = _float(item.get("at_sec"), shot_start)
        else:
            at_sec = shot_start + _float(item.get("offset_sec"), 0.0)
    else:
        raw_path = item
        tag = ""
        volume = 0.7
        at_sec = shot_start
    path = _resolve_audio_file(project, raw_path, kind="sfx")
    _reject_forbidden_sfx(path, tag)
    return {
        "path": path,
        "at_sec": max(0.0, float(at_sec)),
        "volume": max(0.0, volume),
    }


def _escape_subtitles(path: Path) -> str:
    text = str(path).replace("\\", "/").replace(":", r"\:").replace("'", r"\'")
    return text


def _normalize_audio_rights(raw: Optional[str]) -> str:
    rights = str(raw or "").strip().lower().replace("-", "_")
    if rights and rights not in AUDIO_RIGHTS:
        raise ValueError(
            f"unknown --audio-rights {raw!r} (use own|licensed|reuse_accept_risk)"
        )
    return rights


def _third_party_url(*candidates: Optional[str]) -> str:
    for raw in candidates:
        text = str(raw or "").strip()
        if text.startswith("http://") or text.startswith("https://"):
            return text
    return ""


def _apply_url_audio_rights(
    remake_mode: str,
    *,
    source_url: str,
    audio_rights: str,
) -> tuple[str, Optional[str]]:
    """Default third-party URL audio to a muted upload. Embedding needs an explicit rights flag."""
    if not source_url:
        return remake_mode, None
    if audio_rights in {"own", "licensed"}:
        return remake_mode or "reference_audio", None
    if audio_rights == "reuse_accept_risk":
        return "reference_audio", REUSE_ACCEPT_RISK_WARNING
    if remake_mode in {"", "reference_audio", "sync_for_platform"}:
        return "sync_for_platform", None
    return remake_mode, None


def _normalize_audio_mode(raw: Optional[str]) -> str:
    mode = str(raw or "").strip().lower().replace("-", "_")
    aliases = {
        "reference": "reference_audio",
        "viral": "reference_audio",
        "pakai_sound": "reference_audio",
        "sync": "sync_for_platform",
        "platform": "sync_for_platform",
        "use_audio": "sync_for_platform",
        "original": "original_3layer",
        "3layer": "original_3layer",
        "3_layer": "original_3layer",
    }
    mode = aliases.get(mode, mode)
    if mode and mode not in REMAKE_AUDIO_MODES:
        raise ValueError(
            f"unknown --audio-mode {raw!r} (use reference_audio|sync_for_platform|original_3layer)"
        )
    return mode


def _resolve_reference_audio(project: Path, raw: Optional[str], board: Dict[str, Any]) -> Optional[Path]:
    text = str(raw or "").strip() or _as_path_value(board.get("reference_audio") or board.get("reference_audio_path"))
    if not text:
        return None
    return _resolve_audio_file(project, text, kind="reference audio")


def _load_ref_meta(reference: Optional[Path]) -> Dict[str, Any]:
    if reference is None:
        return {}
    for candidate in (reference.parent / "ref_meta.json", reference.parent / "reference_meta.json"):
        if candidate.is_file():
            try:
                data = json.loads(candidate.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                return {}
            return data if isinstance(data, dict) else {}
    return {}


def _probe_audio_duration(path: Path) -> float:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        return 0.0
    cmd = [
        ffprobe,
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "json",
        str(path),
    ]
    res = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=20)
    if res.returncode != 0:
        return 0.0
    try:
        data = json.loads(res.stdout or "{}")
        return float((data.get("format") or {}).get("duration") or 0.0)
    except (TypeError, ValueError, json.JSONDecodeError):
        return 0.0


def _wav_is_silent(path: Path) -> bool:
    ffmpeg = _ffmpeg()
    cmd = [
        ffmpeg,
        "-nostdin",
        "-hide_banner",
        "-threads",
        "1",
        "-i",
        str(path),
        "-af",
        "volumedetect",
        "-f",
        "null",
        "-",
    ]
    res = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30)
    blob = (res.stderr or "") + "\n" + (res.stdout or "")
    for line in blob.splitlines():
        if "max_volume:" in line:
            try:
                db = float(line.split("max_volume:")[1].split("dB")[0].strip())
            except (IndexError, ValueError):
                return True
            return db <= -50.0
    return True


def _beat_grid(path: Path) -> List[Dict[str, float]]:
    from studio.decompile import _decode_mono_pcm, detect_beats, rms_envelope

    samples, rate = _decode_mono_pcm(path)
    return detect_beats(rms_envelope(samples, rate))


def _duck_windows(plan: Dict[str, Any], duration: float) -> List[tuple[float, float]]:
    windows: List[tuple[float, float]] = []
    for cue in plan.get("dialogue") or []:
        start = max(0.0, float(cue.get("start_sec") or 0.0))
        end = min(float(duration), start + max(0.05, float(cue.get("max_dur") or 0.05)))
        windows.append((start, end))
    for cue in plan.get("sfx") or []:
        start = max(0.0, float(cue.get("at_sec") or 0.0))
        sfx_dur = _probe_audio_duration(Path(cue["path"])) or 0.25
        end = min(float(duration), start + max(0.05, sfx_dur))
        windows.append((start, end))
    windows.sort()
    return windows


def _duck_volume_expr(windows: Sequence[tuple[float, float]]) -> str:
    if not windows:
        return "1.0"
    expr = "1.0"
    for start, end in reversed(list(windows)):
        expr = f"if(between(t,{start:.3f},{end:.3f}),{DUCK_GAIN:.6f},{expr})"
    return expr


def _has_new_voice_or_sfx(plan: Dict[str, Any], audio: Optional[str]) -> bool:
    if plan.get("dialogue") or plan.get("sfx"):
        return True
    if audio:
        return True
    if plan.get("master") is not None:
        return True
    return False


def _build_reference_audio_graph(
    plan: Dict[str, Any],
    reference: Path,
    *,
    first_audio_idx: int,
    duration: float,
    duck: bool,
) -> Tuple[List[str], List[str], str]:
    inputs: List[str] = []
    filters: List[str] = []
    labels: List[str] = []
    idx = first_audio_idx
    dur = max(0.5, float(duration))

    def add_file(path: Path, *, loop: bool = False) -> int:
        nonlocal idx
        if loop:
            inputs.extend(["-stream_loop", "-1"])
        inputs.extend(["-i", str(path)])
        cur = idx
        idx += 1
        return cur

    windows = _duck_windows(plan, dur) if duck else []
    ref_i = add_file(reference, loop=True)
    vol_expr = _duck_volume_expr(windows)
    filters.append(
        f"[{ref_i}:a]{AFORMAT},atrim=0:{dur:.3f},asetpts=PTS-STARTPTS,"
        f"apad=whole_dur={dur:.3f},volume='{vol_expr}':eval=frame[aref]"
    )
    labels.append("[aref]")

    voice_labels: List[str] = []
    master = plan.get("master")
    if master is not None:
        i = add_file(Path(master))
        filters.append(
            f"[{i}:a]{AFORMAT},atrim=0:{dur:.3f},asetpts=PTS-STARTPTS,"
            f"apad=whole_dur={dur:.3f},volume=1.0[amaster]"
        )
        voice_labels.append("[amaster]")
    for n, cue in enumerate(plan.get("dialogue") or []):
        i = add_file(Path(cue["path"]))
        delay_ms = int(round(float(cue["start_sec"]) * 1000.0))
        vol = float(cue.get("volume") or 1.0)
        max_dur = max(0.05, float(cue.get("max_dur") or dur))
        filters.append(
            f"[{i}:a]{AFORMAT},atrim=0:{max_dur:.3f},asetpts=PTS-STARTPTS,"
            f"volume={vol:.3f},adelay={delay_ms}:all=1,apad=whole_dur={dur:.3f},"
            f"atrim=0:{dur:.3f}[ad{n}]"
        )
        voice_labels.append(f"[ad{n}]")
    if voice_labels:
        if len(voice_labels) == 1:
            labels.append(voice_labels[0])
        else:
            filters.append(
                f"{''.join(voice_labels)}amix=inputs={len(voice_labels)}:duration=longest:normalize=0[voicebus]"
            )
            labels.append("[voicebus]")

    for n, cue in enumerate(plan.get("sfx") or []):
        i = add_file(Path(cue["path"]))
        delay_ms = int(round(float(cue["at_sec"]) * 1000.0))
        vol = float(cue.get("volume") or 0.7)
        filters.append(
            f"[{i}:a]{AFORMAT},asetpts=PTS-STARTPTS,volume={vol:.3f},"
            f"adelay={delay_ms}:all=1,apad=whole_dur={dur:.3f},atrim=0:{dur:.3f}[asfx{n}]"
        )
        labels.append(f"[asfx{n}]")

    chain = GENTLE_CHAIN
    if len(labels) == 1:
        filters.append(
            f"{labels[0]}atrim=0:{dur:.3f},asetpts=PTS-STARTPTS,apad=whole_dur={dur:.3f},{chain}[aout]"
        )
    else:
        joined = "".join(labels)
        filters.append(
            f"{joined}amix=inputs={len(labels)}:duration=longest:normalize=0,"
            f"atrim=0:{dur:.3f},asetpts=PTS-STARTPTS,apad=whole_dur={dur:.3f},{chain}[aout]"
        )
    return inputs, filters, "aout"


def _build_upload_audio_graph(
    plan: Dict[str, Any],
    *,
    first_audio_idx: int,
    duration: float,
) -> Tuple[List[str], List[str], str, bool]:
    """Light SFX over a clean bed, or a muted stereo track for platform Use Audio."""
    inputs: List[str] = []
    filters: List[str] = []
    labels: List[str] = []
    idx = first_audio_idx
    dur = max(0.5, float(duration))
    sfx = list(plan.get("sfx") or [])
    muted = not sfx
    inputs.extend(
        [
            "-f",
            "lavfi",
            "-i",
                f"anullsrc=channel_layout=stereo:sample_rate=48000:duration={dur:.3f}",
        ]
    )
    filters.append(f"[{idx}:a]{AFORMAT},atrim=0:{dur:.3f},asetpts=PTS-STARTPTS[abed]")
    labels.append("[abed]")
    idx += 1
    for n, cue in enumerate(sfx):
        inputs.extend(["-i", str(cue["path"])])
        delay_ms = int(round(float(cue["at_sec"]) * 1000.0))
        vol = float(cue.get("volume") or 0.45)
        filters.append(
            f"[{idx}:a]{AFORMAT},asetpts=PTS-STARTPTS,volume={vol:.3f},"
            f"adelay={delay_ms}:all=1,apad=whole_dur={dur:.3f},atrim=0:{dur:.3f}[usfx{n}]"
        )
        labels.append(f"[usfx{n}]")
        idx += 1
    if len(labels) == 1:
        filters.append(f"{labels[0]}atrim=0:{dur:.3f},asetpts=PTS-STARTPTS,apad=whole_dur={dur:.3f}[aout]")
    else:
        joined = "".join(labels)
        filters.append(
            f"{joined}amix=inputs={len(labels)}:duration=longest:normalize=0,"
            f"atrim=0:{dur:.3f},asetpts=PTS-STARTPTS,apad=whole_dur={dur:.3f}[aout]"
        )
    return inputs, filters, "aout", muted


def _ffmpeg_base() -> List[str]:
    return [
        _ffmpeg(),
        "-nostdin",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-threads",
        "1",
        "-filter_threads",
        "1",
        "-filter_complex_threads",
        "1",
    ]


def _encode_maps(video_map: str, audio_map: str, output: Path) -> List[str]:
    return [
        "-map",
        video_map,
        "-map",
        audio_map,
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-ac",
        "2",
        "-ar",
        "48000",
        "-shortest",
        "-movflags",
        "+faststart",
        str(output),
    ]


def _write_sound_link(dest: Path, *, source_url: str, audio_title: str, creator: str = "") -> Path:
    dest.write_text(
        f"source_url: {source_url}\naudio_title: {audio_title}\ncreator: {creator}\n",
        encoding="utf-8",
    )
    return dest


def _build_audio_graph(
    plan: Dict[str, Any],
    *,
    first_audio_idx: int,
    duration: float,
) -> Tuple[List[str], List[str], str]:
    """Return (ffmpeg input args, filter parts, output label)."""
    inputs: List[str] = []
    filters: List[str] = []
    labels: List[str] = []
    idx = first_audio_idx
    dur = max(0.5, float(duration))

    def add_file(path: Path, *, loop: bool = False) -> int:
        nonlocal idx
        if loop:
            inputs.extend(["-stream_loop", "-1"])
        inputs.extend(["-i", str(path)])
        cur = idx
        idx += 1
        return cur

    voice_labels: List[str] = []

    master = plan.get("master")
    if master is not None:
        i = add_file(Path(master))
        filters.append(
            f"[{i}:a]{AFORMAT},atrim=0:{dur:.3f},asetpts=PTS-STARTPTS,"
            f"apad=whole_dur={dur:.3f},volume=1.0[amaster]"
        )
        voice_labels.append("[amaster]")

    for n, cue in enumerate(plan.get("dialogue") or []):
        i = add_file(Path(cue["path"]))
        delay_ms = int(round(float(cue["start_sec"]) * 1000.0))
        vol = float(cue.get("volume") or 1.0)
        max_dur = max(0.05, float(cue.get("max_dur") or dur))
        filters.append(
            f"[{i}:a]{AFORMAT},atrim=0:{max_dur:.3f},asetpts=PTS-STARTPTS,"
            f"volume={vol:.3f},adelay={delay_ms}:all=1,apad=whole_dur={dur:.3f},"
            f"atrim=0:{dur:.3f}[ad{n}]"
        )
        voice_labels.append(f"[ad{n}]")

    amb = plan.get("ambience")
    if amb is not None:
        i = add_file(Path(amb), loop=True)
        filters.append(
            f"[{i}:a]{AFORMAT},atrim=0:{dur:.3f},asetpts=PTS-STARTPTS,"
            f"apad=whole_dur={dur:.3f},volume={AMBIENCE_VOLUME:.3f}[aamb]"
        )
        labels.append("[aamb]")

    bgm = plan.get("bgm")
    bgm_label = ""
    if bgm is not None:
        i = add_file(Path(bgm), loop=True)
        filters.append(
            f"[{i}:a]{AFORMAT},atrim=0:{dur:.3f},asetpts=PTS-STARTPTS,"
            f"apad=whole_dur={dur:.3f},volume={BGM_VOLUME:.3f}[abgm0]"
        )
        bgm_label = "[abgm0]"

    if voice_labels:
        if len(voice_labels) == 1:
            voice_bus = voice_labels[0]
        else:
            filters.append(
                f"{''.join(voice_labels)}amix=inputs={len(voice_labels)}:duration=longest:normalize=0[voicebus]"
            )
            voice_bus = "[voicebus]"
        if bgm_label:
            filters.append(f"{voice_bus}asplit=2[voicesc][voicemix]")
            filters.append(
                f"{bgm_label}[voicesc]sidechaincompress=threshold=0.04:ratio=7:attack=18:release=220:makeup=1[abgm]"
            )
            labels.insert(0, "[voicemix]")
            labels.append("[abgm]")
        else:
            labels.insert(0, voice_bus)
    elif bgm_label:
        labels.append(bgm_label)

    for n, cue in enumerate(plan.get("sfx") or []):
        i = add_file(Path(cue["path"]))
        delay_ms = int(round(float(cue["at_sec"]) * 1000.0))
        vol = float(cue.get("volume") or 0.7)
        filters.append(
            f"[{i}:a]{AFORMAT},asetpts=PTS-STARTPTS,volume={vol:.3f},"
            f"adelay={delay_ms}:all=1,apad=whole_dur={dur:.3f},atrim=0:{dur:.3f}[asfx{n}]"
        )
        labels.append(f"[asfx{n}]")

    if not labels:
        raise RuntimeError("audio graph has no inputs")

    if len(labels) == 1:
        filters.append(
            f"{labels[0]}atrim=0:{dur:.3f},asetpts=PTS-STARTPTS,apad=whole_dur={dur:.3f},{MASTER_CHAIN}[aout]"
        )
    else:
        joined = "".join(labels)
        filters.append(
            f"{joined}amix=inputs={len(labels)}:duration=longest:normalize=0,"
            f"atrim=0:{dur:.3f},asetpts=PTS-STARTPTS,apad=whole_dur={dur:.3f},{MASTER_CHAIN}[aout]"
        )
    return inputs, filters, "aout"


def render_storyboard(
    project: Path,
    output: Path,
    *,
    transition_sec: float = DEFAULT_TRANSITION,
    audio: Optional[str] = None,
    ambience: Optional[str] = None,
    bgm: Optional[str] = None,
    subtitles: Optional[str] = None,
    allow_placeholder_audio: bool = False,
    word_timings: Optional[str] = None,
    tighten: bool = False,
    procedural_bgm: Optional[str] = None,
    bgm_bpm: Optional[int] = None,
    reference_audio: Optional[str] = None,
    audio_mode: Optional[str] = None,
    source_url: Optional[str] = None,
    audio_title: Optional[str] = None,
    audio_rights: Optional[str] = None,
) -> Dict[str, Any]:
    work_dir = _ensure_tmpdir()
    board = load_storyboard(project)
    try:
        remake_mode = _normalize_audio_mode(audio_mode)
        rights = _normalize_audio_rights(audio_rights)
    except ValueError as exc:
        return _fail([str(exc)])
    url_for_rights = _third_party_url(source_url, str(board.get("source_url") or ""))
    remake_mode, rights_warning = _apply_url_audio_rights(
        remake_mode, source_url=url_for_rights, audio_rights=rights
    )
    words: List[Dict[str, Any]] = []
    if word_timings:
        wt = Path(word_timings)
        if not wt.is_file():
            wt = Path(project) / word_timings
        words = load_word_timings(wt)
        board = resolve_storyboard_triggers(board, words)
        if not subtitles:
            ass_path = work_dir / f"{Path(output).stem}-kinetic.ass"
            write_kinetic_ass(
                words,
                ass_path,
                width=int(board.get("width") or DELIVERY_WIDTH),
                height=int(board.get("height") or DELIVERY_HEIGHT),
            )
            subtitles = str(ass_path)
    gate = validate_pose_sequence(
        board,
        enforce_min_hold=True,
        min_hold_sec=MIN_HOLD_SEC,
        cel_animation=bool(board.get("cel_animation") or board.get("animation")),
    )
    if not gate.get("ok"):
        return _fail(
            [i.get("message") for i in gate.get("issues") or []],
            anti_rewind_ok=False,
            gates=gate,
        )

    width = int(board.get("width") or DELIVERY_WIDTH)
    height = int(board.get("height") or DELIVERY_HEIGHT)
    fps = int(board.get("fps") or DELIVERY_FPS)
    raw_trans = board.get("transition_sec")
    trans = float(transition_sec if raw_trans is None else raw_trans)
    hard_cut = trans <= 0.0
    if not hard_cut:
        trans = min(0.30, max(0.22, trans))

    shots = board.get("shots") or []
    clips: List[Dict[str, Any]] = []
    for shot in shots:
        poses = shot.get("poses") or shot.get("cels") or shot.get("pose_sequence") or []
        for pose in poses:
            clips.append(
                {
                    "path": _resolve_image(project, pose if isinstance(pose, dict) else {"path": pose}),
                    "hold": float((pose.get("hold_sec") if isinstance(pose, dict) else MIN_HOLD_SEC) or MIN_HOLD_SEC),
                }
            )
    if len(clips) < 2:
        return _fail(["storyboard needs at least 2 poses"])

    if hard_cut:
        duration = sum(c["hold"] for c in clips)
    else:
        duration = sum(c["hold"] for c in clips) - trans * (len(clips) - 1)
    duration = max(duration, 0.5)

    try:
        plan = _collect_audio_plan(
            Path(project),
            board,
            shots,
            clips,
            trans,
            duration,
            audio=audio,
            ambience=ambience,
            bgm=bgm,
            subtitles=subtitles,
        )
        reference_path = _resolve_reference_audio(Path(project), reference_audio, board)
    except (OSError, ValueError, FileNotFoundError) as exc:
        return _fail([str(exc)], anti_rewind_ok=bool(gate.get("ok")), gates=gate)

    meta_url = ""
    if reference_path is not None:
        meta_url = str(_load_ref_meta(reference_path).get("source_url") or "")
    url_for_rights = _third_party_url(url_for_rights, meta_url)
    remake_mode, rights_warning = _apply_url_audio_rights(
        remake_mode, source_url=url_for_rights, audio_rights=rights
    )

    if remake_mode in {"reference_audio", "sync_for_platform"}:
        if reference_path is None:
            return _fail([NO_REFERENCE_AUDIO_ERROR], anti_rewind_ok=bool(gate.get("ok")), gates=gate)
        if _wav_is_silent(reference_path):
            return _fail(
                ["reference audio is silent or unreadable; refusing to fabricate a soundtrack"],
                anti_rewind_ok=bool(gate.get("ok")),
                gates=gate,
            )
        beats = _beat_grid(reference_path)
        ref_dur = _probe_audio_duration(reference_path)
        if remake_mode == "sync_for_platform" and ref_dur <= 0.05:
            return _fail(
                ["sync_for_platform requires a real --reference-audio wav so beat alignment can be verified"],
                anti_rewind_ok=bool(gate.get("ok")),
                gates=gate,
            )
        duck = _has_new_voice_or_sfx(plan, audio)
        plan["reference"] = reference_path
        plan["has_real"] = True
        plan["audio_mode"] = remake_mode
        plan["tracks"] = max(int(plan.get("tracks") or 0), 1) + (1 if duck else 0)
        plan["duck_reference"] = duck
        plan["beat_grid"] = beats
        plan["beat_count"] = len(beats)

    try:
        if procedural_bgm and remake_mode in {"", "original_3layer"}:
            bgm_path = work_dir / f"procedural-{procedural_bgm}.wav"
            generate_bgm(str(procedural_bgm), duration, bgm_path, bpm=bgm_bpm)
            plan["bgm"] = bgm_path
            tracks = int(plan.get("tracks") or 0) + (0 if bgm else 1)
            plan["tracks"] = max(tracks, 1)
            plan["has_real"] = True
            if plan.get("has_voice") or plan.get("master") or plan.get("dialogue"):
                plan["audio_mode"] = "mixed_procedural"
            else:
                plan["audio_mode"] = "mixed_procedural"
            plan["procedural_bgm"] = str(procedural_bgm)
        elif remake_mode == "original_3layer" and plan.get("has_real"):
            plan["audio_mode"] = plan.get("audio_mode") or "original_3layer"
    except (OSError, ValueError, RuntimeError) as exc:
        return _fail([str(exc)], anti_rewind_ok=bool(gate.get("ok")), gates=gate)

    use_placeholder = False
    if not plan.get("has_real"):
        if not allow_placeholder_audio:
            return _fail([NO_AUDIO_ERROR], anti_rewind_ok=bool(gate.get("ok")), gates=gate)
        use_placeholder = True

    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg = _ffmpeg()
    inputs: List[str] = []
    filters: List[str] = []
    for i, clip in enumerate(clips):
        inputs.extend(["-loop", "1", "-t", f"{clip['hold']:.3f}", "-i", str(clip["path"])])
        filters.append(
            f"[{i}:v]scale={width}:{height}:force_original_aspect_ratio=decrease,"
            f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,fps={fps},format=yuv420p,setsar=1[v{i}]"
        )
    if hard_cut:
        labels = "".join(f"[v{i}]" for i in range(len(clips)))
        filters.append(f"{labels}concat=n={len(clips)}:v=1:a=0[vcat]")
        current = "vcat"
    else:
        current = "v0"
        offset = clips[0]["hold"] - trans
        for i in range(1, len(clips)):
            out_lbl = f"x{i}"
            filters.append(
                f"[{current}][v{i}]xfade=transition=fade:duration={trans:.3f}:offset={max(0.01, offset):.3f}[{out_lbl}]"
            )
            current = out_lbl
            offset += clips[i]["hold"] - trans

    video_map = f"[{current}]"
    subs = plan.get("subtitles")
    if subs is not None:
        filters.append(f"[{current}]subtitles='{_escape_subtitles(Path(subs))}'[vout]")
        video_map = "[vout]"

    audio_inputs: List[str] = []
    audio_map = ""
    receipt_mode = "placeholder_audio"
    tracks_count = 0
    qa_mode = "lavfi_ambient"
    remake_active = remake_mode in {"reference_audio", "sync_for_platform"}
    if remake_active:
        try:
            audio_inputs, audio_filters, audio_lbl = _build_reference_audio_graph(
                plan,
                Path(plan["reference"]),
                first_audio_idx=len(clips),
                duration=duration,
                duck=bool(plan.get("duck_reference")),
            )
        except (OSError, ValueError, RuntimeError) as exc:
            return _fail([str(exc)], anti_rewind_ok=bool(gate.get("ok")), gates=gate)
        filters.extend(audio_filters)
        audio_map = f"[{audio_lbl}]"
        receipt_mode = remake_mode
        tracks_count = int(plan.get("tracks") or 1)
        qa_mode = "real"
    elif use_placeholder:
        audio_idx = len(clips)
        audio_inputs.extend(
            [
                "-f",
                "lavfi",
                "-i",
                f"sine=frequency=196:sample_rate=48000:duration={duration:.3f}",
            ]
        )
        audio_map = f"{audio_idx}:a"
        tracks_count = 1
    else:
        try:
            audio_inputs, audio_filters, audio_lbl = _build_audio_graph(
                plan, first_audio_idx=len(clips), duration=duration
            )
        except (OSError, ValueError, RuntimeError) as exc:
            return _fail([str(exc)], anti_rewind_ok=bool(gate.get("ok")), gates=gate)
        filters.extend(audio_filters)
        audio_map = f"[{audio_lbl}]"
        receipt_mode = str(plan.get("audio_mode") or "master_audio")
        tracks_count = int(plan.get("tracks") or 0)
        qa_mode = "real"

    preview_path = output
    if remake_mode == "sync_for_platform":
        preview_path = output.parent / "preview_with_ref_audio.mp4"

    cmd = [
        ffmpeg,
        "-nostdin",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-threads",
        "1",
        "-filter_threads",
        "1",
        "-filter_complex_threads",
        "1",
        *inputs,
        *audio_inputs,
        "-filter_complex",
        ";".join(filters),
        "-map",
        video_map,
        "-map",
        audio_map,
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-ac",
        "2",
        "-ar",
        "48000",
        "-shortest",
        "-movflags",
        "+faststart",
        str(preview_path),
    ]
    res = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=180)
    if res.returncode != 0 or not preview_path.is_file():
        if preview_path.is_file():
            try:
                preview_path.unlink()
            except OSError:
                pass
        return _fail(
            [f"ffmpeg render failed: {(res.stderr or res.stdout or '').strip()}"],
            anti_rewind_ok=bool(gate.get("ok")),
            gates=gate,
        )

    extra_payload: Dict[str, Any] = {}
    qa_target = preview_path
    if remake_mode == "sync_for_platform":
        upload_path = output.parent / "upload_for_use_audio.mp4"
        sound_link = output.parent / "sound_link.txt"
        meta = _load_ref_meta(Path(plan["reference"]))
        link_url = str(source_url or board.get("source_url") or meta.get("source_url") or "")
        link_title = str(audio_title or board.get("audio_title") or meta.get("audio_title") or Path(plan["reference"]).stem)
        creator = str(board.get("creator") or meta.get("creator") or "")
        _write_sound_link(sound_link, source_url=link_url, audio_title=link_title, creator=creator)
        try:
            up_inputs, up_filters, up_lbl, muted = _build_upload_audio_graph(
                plan, first_audio_idx=1, duration=duration
            )
        except (OSError, ValueError, RuntimeError) as exc:
            return _fail([str(exc)], anti_rewind_ok=bool(gate.get("ok")), gates=gate)
        up_cmd = [
            *_ffmpeg_base(),
            "-i",
            str(preview_path),
            *up_inputs,
            "-filter_complex",
            ";".join(up_filters),
            "-map",
            "0:v",
            "-map",
            f"[{up_lbl}]",
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-ac",
            "2",
            "-ar",
            "48000",
            "-shortest",
            "-movflags",
            "+faststart",
            str(upload_path),
        ]
        up_res = subprocess.run(up_cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=120)
        if up_res.returncode != 0 or not upload_path.is_file():
            return _fail(
                [f"upload master mux failed: {(up_res.stderr or up_res.stdout or '').strip()}"],
                anti_rewind_ok=bool(gate.get("ok")),
                gates=gate,
            )
        if preview_path.resolve() != output.resolve():
            shutil.copy2(preview_path, output)
        extra_payload = {
            "preview_with_ref_audio": str(preview_path),
            "upload_for_use_audio": str(upload_path),
            "sound_link": str(sound_link),
            "source_url": link_url,
            "audio_title": link_title,
            "upload_muted": muted,
            "beat_grid": plan.get("beat_grid") or [],
            "beat_count": int(plan.get("beat_count") or 0),
        }
        qa_target = preview_path

    qa_path = qa_target if remake_mode != "sync_for_platform" else output
    silence_info = None
    if tighten and Path(qa_path).is_file():
        from studio.silence_cut import cut_silence

        tight_path = work_dir / f"{Path(qa_path).stem}-tight.mp4"
        silence_info = cut_silence(Path(qa_path), tight_path)
        if Path(qa_path).resolve() != Path(output).resolve():
            shutil.copy2(tight_path, qa_path)
        shutil.copy2(tight_path, output)
        qa_path = output
    payload = qa_rendered(
        qa_path,
        sequence_gate=gate,
        audio_mode=qa_mode,
        receipt_audio_mode=receipt_mode,
        audio_tracks_count=tracks_count,
        intentional_silence=board.get("intentional_silence") or [],
        allow_cyclic=bool(board.get("allow_cyclic")),
        require_delivery=not bool(board.get("draft")),
    )
    if silence_info is not None:
        payload["silence_cut"] = silence_info
        payload["tighten_voice"] = True
    if remake_mode == "sync_for_platform":
        upload_qa = evaluate_video_qa(
            mp4_path=Path(extra_payload["upload_for_use_audio"]),
            expected_width=width,
            expected_height=height,
            expected_fps=fps,
            audio_mode="real",
            require_audio=True,
            silent_ok=True,
            allow_muted_audio=True,
            allow_letterbox=True,
            check_anti_rewind=True,
        )
        extra_payload["upload_video_qa"] = upload_qa
        extra_payload["upload_video_qa_ok"] = bool(upload_qa.get("ok"))
        extra_payload["upload_anti_rewind_ok"] = bool(upload_qa.get("anti_rewind_ok"))
        if not upload_qa.get("ok") or not upload_qa.get("anti_rewind_ok"):
            payload["ok"] = False
            payload["video_qa_ok"] = bool(payload.get("video_qa_ok")) and bool(upload_qa.get("ok"))
            payload["anti_rewind_ok"] = bool(payload.get("anti_rewind_ok")) and bool(upload_qa.get("anti_rewind_ok"))
            payload.setdefault("errors", [])
            payload["errors"] = list(payload.get("errors") or []) + list(upload_qa.get("errors") or [])
        payload["output_path"] = str(output)
        payload["sha256"] = file_sha256(output) if output.is_file() else payload.get("sha256")
    if remake_active:
        payload["reference_audio"] = str(plan.get("reference") or "")
        payload["duck_reference"] = bool(plan.get("duck_reference"))
        payload["beat_count"] = int(plan.get("beat_count") or 0)
        payload["beat_grid"] = plan.get("beat_grid") or []
    if rights:
        payload["audio_rights"] = rights
    if rights_warning:
        payload["warnings"] = [rights_warning]
        print(rights_warning, file=sys.stderr)
    payload.update(extra_payload)
    return payload


def qa_rendered(
    mp4: Path,
    sequence_gate: Optional[Dict[str, Any]] = None,
    *,
    audio_mode: str = "real",
    receipt_audio_mode: str = "",
    audio_tracks_count: int = 0,
    intentional_silence: Optional[Sequence[Any]] = None,
    allow_cyclic: bool = False,
    require_delivery: bool = True,
) -> Dict[str, Any]:
    from studio.delivery_spec import check_delivery, check_delivery_defaults, delivery_default

    defaults = delivery_default()
    width, height, fps = int(defaults["width"]), int(defaults["height"]), int(defaults["fps"])
    if not require_delivery:
        width, height, fps = _video_dims(mp4)
    qa = evaluate_video_qa(
        mp4_path=Path(mp4),
        expected_width=width,
        expected_height=height,
        expected_fps=fps,
        audio_mode=str(audio_mode or "real"),
        require_audio=True,
        silent_ok=False,
        allow_letterbox=True,
        check_anti_rewind=not allow_cyclic,
        produce_meta={"intentional_silence": list(intentional_silence or [])},
    )
    visual = evaluate_visual_anti_rewind(Path(mp4), allow_cyclic=allow_cyclic)
    seq_ok = True if sequence_gate is None else bool(sequence_gate.get("ok"))
    anti_ok = seq_ok and bool(visual.get("ok")) and bool(qa.get("anti_rewind_ok", visual.get("ok")))
    delivery = {"ok": True, "errors": []}
    defaults_check = {"ok": True, "errors": []}
    if require_delivery and Path(mp4).is_file():
        delivery = check_delivery(Path(mp4))
        defaults_check = check_delivery_defaults(Path(mp4))
    video_ok = bool(qa.get("ok")) and bool(delivery.get("ok")) and bool(defaults_check.get("ok"))
    ok = video_ok and anti_ok
    errors = list(qa.get("errors") or [])
    errors.extend(delivery.get("errors") or [])
    errors.extend(defaults_check.get("errors") or [])
    if sequence_gate and not sequence_gate.get("ok"):
        errors.extend([i.get("message") for i in sequence_gate.get("issues") or []])
    if not visual.get("ok"):
        errors.extend([i.get("message") for i in visual.get("issues") or []])
    reported_mode = receipt_audio_mode
    if not reported_mode:
        reported_mode = "placeholder_audio" if str(audio_mode) == "lavfi_ambient" else "master_audio"
    payload = {
        "ok": ok,
        "engine": "engines/studio",
        "output_path": str(mp4),
        "sha256": file_sha256(mp4) if Path(mp4).is_file() else "",
        "video_qa_ok": video_ok,
        "anti_rewind_ok": anti_ok,
        "audio_mode": reported_mode,
        "audio_tracks_count": int(audio_tracks_count),
        "video_qa": qa,
        "visual_anti_rewind": visual,
        "delivery_spec": delivery,
        "delivery_default": defaults_check,
        "sequence_gate": sequence_gate,
        "errors": errors,
    }
    return payload


def render_project(
    mode: str,
    project: Path,
    output: Path,
    *,
    audio: Optional[str] = None,
    ambience: Optional[str] = None,
    bgm: Optional[str] = None,
    subtitles: Optional[str] = None,
    allow_placeholder_audio: bool = False,
    word_timings: Optional[str] = None,
    tighten: bool = False,
    procedural_bgm: Optional[str] = None,
    bgm_bpm: Optional[int] = None,
    reference_audio: Optional[str] = None,
    audio_mode: Optional[str] = None,
    source_url: Optional[str] = None,
    audio_title: Optional[str] = None,
    audio_rights: Optional[str] = None,
) -> Dict[str, Any]:
    mode = str(mode or "").strip().lower()
    project = Path(project)
    output = Path(output)
    if mode not in STUDIO_MODES:
        return {"ok": False, "errors": [f"studio render does not handle mode {mode}"]}
    if not project.is_dir():
        return {"ok": False, "errors": [f"project dir missing: {project}"]}
    try:
        return render_storyboard(
            project,
            output,
            audio=audio,
            ambience=ambience,
            bgm=bgm,
            subtitles=subtitles,
            allow_placeholder_audio=allow_placeholder_audio,
            word_timings=word_timings,
            tighten=tighten,
            procedural_bgm=procedural_bgm,
            bgm_bpm=bgm_bpm,
            reference_audio=reference_audio,
            audio_mode=audio_mode,
            source_url=source_url,
            audio_title=audio_title,
            audio_rights=audio_rights,
        )
    except (OSError, ValueError, FileNotFoundError, RuntimeError) as exc:
        return {
            "ok": False,
            "video_qa_ok": False,
            "anti_rewind_ok": False,
            "engine": "engines/studio",
            "errors": [str(exc)],
            "audio_mode": "",
            "audio_tracks_count": 0,
        }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Official SSRAM studio render")
    parser.add_argument("--mode", required=True, choices=STUDIO_MODES)
    parser.add_argument("--project", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--qa-only", action="store_true")
    parser.add_argument("--audio", default="")
    parser.add_argument("--ambience", default="")
    parser.add_argument("--bgm", default="")
    parser.add_argument("--subtitles", default="")
    parser.add_argument("--allow-placeholder-audio", action="store_true")
    parser.add_argument("--word-timings", default="")
    parser.add_argument("--tighten-voice", action="store_true")
    parser.add_argument("--procedural-bgm", default="")
    parser.add_argument("--bgm-bpm", type=int, default=0)
    parser.add_argument("--reference-audio", default="")
    parser.add_argument("--audio-mode", default="")
    parser.add_argument("--source-url", default="")
    parser.add_argument("--audio-title", default="")
    parser.add_argument("--audio-rights", default="")
    args = parser.parse_args(argv)
    if args.qa_only:
        payload = qa_rendered(Path(args.output))
    else:
        payload = render_project(
            args.mode,
            Path(args.project),
            Path(args.output),
            audio=args.audio or None,
            ambience=args.ambience or None,
            bgm=args.bgm or None,
            subtitles=args.subtitles or None,
            allow_placeholder_audio=bool(args.allow_placeholder_audio),
            word_timings=args.word_timings or None,
            tighten=bool(args.tighten_voice),
            procedural_bgm=args.procedural_bgm or None,
            bgm_bpm=int(args.bgm_bpm) or None,
            reference_audio=args.reference_audio or None,
            audio_mode=args.audio_mode or None,
            source_url=args.source_url or None,
            audio_title=args.audio_title or None,
            audio_rights=args.audio_rights or None,
        )
    payload["mode"] = args.mode
    print(json.dumps(payload, indent=2 if args.json else None))
    return 0 if payload.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
