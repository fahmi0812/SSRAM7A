"""Assemble ordered clips from edit.json: trim, concat, native audio, subtitles."""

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

from studio.delivery_spec import check_delivery, check_delivery_defaults, delivery_default
from studio.otio_export import export_otio
from studio.silence_cut import cut_silence, remap_srt
from studio.video_qa import evaluate_video_qa
from studio.anti_rewind import evaluate_visual_anti_rewind

SKIP_NAMES = {"render.mp4", "export.mp4", "assembled.mp4"}
AUDIO_EXTS = {".wav", ".mp3", ".m4a", ".ogg", ".flac"}
MAX_AUDIO_TRACKS = 4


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


def _ensure_tmpdir() -> Path:
    data = os.environ.get("SSRAM_DATA_DIR") or os.environ.get("MUSE7_DATA_DIR")
    tmp = Path(data) / "tmp" if data else Path.home() / ".ssram" / "tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    os.environ["TMPDIR"] = str(tmp)
    os.environ["TMP"] = str(tmp)
    os.environ["TEMP"] = str(tmp)
    return tmp


def resolve_media_path(project: Path, raw: str) -> Path:
    text = str(raw or "").strip()
    if not text:
        raise FileNotFoundError("media path missing")
    path = Path(text)
    if path.is_absolute():
        return path
    cwd_hit = Path.cwd() / path
    if cwd_hit.is_file():
        return cwd_hit.resolve()
    return (Path(project) / path).resolve()


def probe_clip(path: Path) -> Dict[str, Any]:
    cmd = [
        _ffprobe(),
        "-v",
        "error",
        "-show_format",
        "-show_streams",
        "-of",
        "json",
        str(path),
    ]
    res = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=20)
    if res.returncode != 0:
        raise RuntimeError(f"ffprobe failed for {path}: {(res.stderr or '').strip()}")
    data = json.loads(res.stdout or "{}")
    streams = data.get("streams") or []
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    if video is None:
        raise RuntimeError(f"clip has no video stream: {path}")
    duration = float((data.get("format") or {}).get("duration") or video.get("duration") or 0.0)
    return {
        "path": str(path),
        "duration_sec": duration,
        "width": int(video.get("width") or 0),
        "height": int(video.get("height") or 0),
        "has_audio": audio is not None,
        "sample_rate": int((audio or {}).get("sample_rate") or 0),
    }


def discover_clips(project: Path, output: Path) -> List[Path]:
    project = Path(project)
    output = Path(output).resolve()
    found: List[Path] = []
    clips_dir = project / "clips"
    if clips_dir.is_dir():
        for entry in sorted(clips_dir.iterdir(), key=lambda p: p.name.lower()):
            if entry.is_file() and entry.suffix.lower() == ".mp4":
                if entry.resolve() == output:
                    continue
                found.append(entry)
    if found:
        return found
    for name in ("ai_video.mp4", "clip.mp4", "vids.mp4"):
        candidate = project / name
        if candidate.is_file() and candidate.resolve() != output:
            return [candidate]
    return []


def load_or_build_edit(
    project: Path,
    output: Path,
    *,
    audio: str = "",
    bgm: str = "",
    ambience: str = "",
    subtitles: str = "",
) -> Dict[str, Any]:
    project = Path(project)
    edit_path = project / "edit.json"
    defaults = delivery_default()
    if edit_path.is_file():
        edit = json.loads(edit_path.read_text(encoding="utf-8"))
    else:
        clips = discover_clips(project, output)
        edit = {
            "name": project.name,
            "width": defaults["width"],
            "height": defaults["height"],
            "fps": defaults["fps"],
            "sample_rate": defaults["sample_rate"],
            "transition_sec": 0,
            "clips": [{"path": str(p.relative_to(project)) if p.is_relative_to(project) else str(p)} for p in clips],
        }
    edit.setdefault("width", defaults["width"])
    edit.setdefault("height", defaults["height"])
    edit.setdefault("fps", defaults["fps"])
    edit.setdefault("sample_rate", defaults["sample_rate"])
    edit.setdefault("transition_sec", 0)
    audio_block = dict(edit.get("audio") or {})
    if audio:
        audio_block["mix"] = audio
    if bgm:
        audio_block["bgm"] = bgm
    if ambience:
        audio_block["ambience"] = ambience
    if audio_block:
        edit["audio"] = audio_block
    if subtitles:
        edit["subtitles"] = subtitles
    if not edit.get("clips"):
        clips = discover_clips(project, output)
        edit["clips"] = [
            {"path": str(p.relative_to(project)) if str(p).startswith(str(project)) else str(p)}
            for p in clips
        ]
    return edit


def _clip_window(clip: Dict[str, Any], probed: Dict[str, Any]) -> Tuple[float, float, float]:
    start = float(clip.get("in_sec") or clip.get("start_sec") or 0.0)
    end_raw = clip.get("out_sec")
    if end_raw is None:
        end_raw = clip.get("end_sec")
    source_dur = float(probed.get("duration_sec") or 0.0)
    end = float(end_raw) if end_raw is not None else source_dur
    start = max(0.0, min(start, source_dur))
    end = max(start, min(end, source_dur if source_dur > 0 else end))
    return start, end, max(0.0, end - start)


def _escape_subtitles(path: Path) -> str:
    text = str(path.resolve()).replace("\\", "/").replace(":", r"\:").replace("'", r"\'")
    return text


def assemble_edit(
    project: Path,
    output: Path,
    *,
    audio: str = "",
    bgm: str = "",
    ambience: str = "",
    subtitles: str = "",
    allow_placeholder_audio: bool = False,
    tighten: bool = False,
    cut_silence_flag: bool = False,
    write_otio: bool = True,
) -> Dict[str, Any]:
    project = Path(project)
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    work = _ensure_tmpdir() / f"assemble-{os.getpid()}"
    work.mkdir(parents=True, exist_ok=True)

    edit = load_or_build_edit(
        project,
        output,
        audio=audio,
        bgm=bgm,
        ambience=ambience,
        subtitles=subtitles,
    )
    clips_in = [c for c in (edit.get("clips") or []) if isinstance(c, dict) and c.get("path")]
    if not clips_in:
        return _fail(["ai-video requires generated or imported clips in project/clips or edit.json"])

    width = int(edit.get("width") or 1080)
    height = int(edit.get("height") or 1920)
    fps = int(edit.get("fps") or 30)
    sample_rate = int(edit.get("sample_rate") or 48000)
    trans = float(edit.get("transition_sec") or 0.0)
    if trans < 0:
        trans = 0.0

    resolved: List[Dict[str, Any]] = []
    output_resolved = output.resolve()
    for raw in clips_in:
        src = resolve_media_path(project, str(raw["path"]))
        if src.resolve() == output_resolved or src.name.lower() in SKIP_NAMES and src.parent.resolve() == project.resolve():
            continue
        if not src.is_file():
            return _fail([f"missing clip {src}"])
        probed = probe_clip(src)
        start, end, dur = _clip_window(raw, probed)
        if dur <= 0.01:
            return _fail([f"clip {src} trim is empty"])
        row = dict(raw)
        row.update(
            {
                "path": str(src),
                "in_sec": start,
                "out_sec": end,
                "duration_sec": dur,
                "source_duration_sec": probed["duration_sec"],
                "has_audio": bool(probed["has_audio"]),
            }
        )
        resolved.append(row)
    if not resolved:
        return _fail(["no usable clips after excluding the previous render output"])

    audio_block = edit.get("audio") if isinstance(edit.get("audio"), dict) else {}
    mix_path = _optional_audio(project, audio_block.get("mix") or audio)
    bgm_path = _optional_audio(project, audio_block.get("bgm") or bgm)
    amb_path = _optional_audio(project, audio_block.get("ambience") or ambience)
    native = mix_path is None
    if native and not any(c.get("has_audio") for c in resolved) and not allow_placeholder_audio:
        return _fail(
            [
                "no real audio track provided (clips have no native audio; pass --audio or edit.json audio.mix; "
                "use --allow-placeholder-audio only for visual-only tests)"
            ]
        )

    extra_tracks = sum(1 for p in (mix_path, bgm_path, amb_path) if p is not None)
    if extra_tracks > MAX_AUDIO_TRACKS:
        return _fail([f"assemble supports at most {MAX_AUDIO_TRACKS} audio tracks"])

    inputs: List[str] = []
    filters: List[str] = []
    for i, clip in enumerate(resolved):
        inputs.extend(["-i", clip["path"]])
        start = float(clip["in_sec"])
        end = float(clip["out_sec"])
        filters.append(
            f"[{i}:v]trim=start={start:.3f}:end={end:.3f},setpts=PTS-STARTPTS,"
            f"scale={width}:{height}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height},fps={fps},format=yuv420p,setsar=1[v{i}]"
        )
        if native:
            if clip.get("has_audio"):
                filters.append(
                    f"[{i}:a]atrim=start={start:.3f}:end={end:.3f},asetpts=PTS-STARTPTS,"
                    f"aformat=sample_fmts=fltp:sample_rates={sample_rate}:channel_layouts=stereo[a{i}]"
                )
            else:
                filters.append(
                    f"anullsrc=channel_layout=stereo:sample_rate={sample_rate}:duration={clip['duration_sec']:.3f}[a{i}]"
                )

    if trans <= 0.001:
        vlabels = "".join(f"[v{i}]" for i in range(len(resolved)))
        if native:
            alabels = "".join(f"[a{i}]" for i in range(len(resolved)))
            filters.append(f"{vlabels}concat=n={len(resolved)}:v=1:a=0[vcat]")
            filters.append(f"{alabels}concat=n={len(resolved)}:v=0:a=1[acat]")
        else:
            filters.append(f"{vlabels}concat=n={len(resolved)}:v=1:a=0[vcat]")
        picture_dur = sum(float(c["duration_sec"]) for c in resolved)
    else:
        trans = min(0.30, max(0.22, trans))
        current = "v0"
        offset = float(resolved[0]["duration_sec"]) - trans
        for i in range(1, len(resolved)):
            out_lbl = f"x{i}"
            filters.append(
                f"[{current}][v{i}]xfade=transition=fade:duration={trans:.3f}:offset={max(0.01, offset):.3f}[{out_lbl}]"
            )
            current = out_lbl
            offset += float(resolved[i]["duration_sec"]) - trans
        filters.append(f"[{current}]format=yuv420p[vcat]")
        picture_dur = sum(float(c["duration_sec"]) for c in resolved) - trans * (len(resolved) - 1)
        if native:
            # Keep native audio as hard-cut concat so dialogue is not overlapped by dissolve.
            alabels = "".join(f"[a{i}]" for i in range(len(resolved)))
            filters.append(f"{alabels}concat=n={len(resolved)}:v=0:a=1[acat]")

    next_idx = len(resolved)
    audio_labels: List[str] = []
    if native:
        audio_labels.append("[acat]")
    if mix_path is not None:
        inputs.extend(["-i", str(mix_path)])
        filters.append(
            f"[{next_idx}:a]aformat=sample_fmts=fltp:sample_rates={sample_rate}:channel_layouts=stereo,"
            f"atrim=0:{picture_dur:.3f},asetpts=PTS-STARTPTS,apad=whole_dur={picture_dur:.3f}[amixsrc]"
        )
        audio_labels.append("[amixsrc]")
        next_idx += 1
    if bgm_path is not None:
        inputs.extend(["-i", str(bgm_path)])
        filters.append(
            f"[{next_idx}:a]aformat=sample_fmts=fltp:sample_rates={sample_rate}:channel_layouts=stereo,"
            f"volume=0.18,atrim=0:{picture_dur:.3f},asetpts=PTS-STARTPTS,apad=whole_dur={picture_dur:.3f}[abgm]"
        )
        audio_labels.append("[abgm]")
        next_idx += 1
    if amb_path is not None:
        inputs.extend(["-i", str(amb_path)])
        filters.append(
            f"[{next_idx}:a]aformat=sample_fmts=fltp:sample_rates={sample_rate}:channel_layouts=stereo,"
            f"volume=0.16,atrim=0:{picture_dur:.3f},asetpts=PTS-STARTPTS,apad=whole_dur={picture_dur:.3f}[aamb]"
        )
        audio_labels.append("[aamb]")
        next_idx += 1
    if allow_placeholder_audio and not audio_labels:
        filters.append(
            f"sine=frequency=196:sample_rate={sample_rate}:duration={picture_dur:.3f}[aph]"
        )
        audio_labels.append("[aph]")
    if not audio_labels:
        return _fail(["assemble produced no audio labels"])

    if len(audio_labels) == 1:
        filters.append(
            f"{audio_labels[0]}loudnorm=I=-16:TP=-1.5:LRA=11,aformat=sample_rates={sample_rate}:channel_layouts=stereo[aout]"
        )
    else:
        joined = "".join(audio_labels)
        filters.append(
            f"{joined}amix=inputs={len(audio_labels)}:duration=first:normalize=0,"
            f"loudnorm=I=-16:TP=-1.5:LRA=11,aformat=sample_rates={sample_rate}:channel_layouts=stereo[aout]"
        )

    video_map = "[vcat]"
    sub_path = None
    if edit.get("subtitles"):
        sub_path = resolve_media_path(project, str(edit["subtitles"]))
        if not sub_path.is_file():
            return _fail([f"missing subtitles file {sub_path}"])
        filters.append(f"[vcat]subtitles='{_escape_subtitles(sub_path)}'[vout]")
        video_map = "[vout]"

    tmp_out = work / "assembled.mp4"
    cmd = [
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
        *inputs,
        "-filter_complex",
        ";".join(filters),
        "-map",
        video_map,
        "-map",
        "[aout]",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-ar",
        str(sample_rate),
        "-ac",
        "2",
        "-t",
        f"{picture_dur:.3f}",
        "-movflags",
        "+faststart",
        str(tmp_out),
    ]
    res = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=300)
    if res.returncode != 0 or not tmp_out.is_file():
        return _fail([f"assemble ffmpeg failed: {(res.stderr or res.stdout or '').strip()}"])

    silence_info = None
    final_src = tmp_out
    if tighten or cut_silence_flag or bool(edit.get("cut_silence")):
        cut_dest = work / "tight.mp4"
        silence_info = cut_silence(tmp_out, cut_dest)
        final_src = cut_dest
        if sub_path is not None and sub_path.suffix.lower() == ".srt" and silence_info.get("cut"):
            remap_srt(sub_path, work / "tight.srt", [tuple(x) for x in silence_info.get("keeps") or []])

    shutil.copy2(final_src, output)

    edit_out = dict(edit)
    edit_out["clips"] = resolved
    edit_out["duration_sec"] = round(
        float((silence_info or {}).get("kept_sec") or picture_dur),
        4,
    )
    edit_path = project / "edit.json"
    # Persist the resolved edit used for this render so OTIO and re-renders stay stable.
    serializable = json.loads(json.dumps(edit_out, default=str))
    edit_path.write_text(json.dumps(serializable, indent=2), encoding="utf-8")

    otio_info = None
    otio_path = output.with_suffix(".otio")
    if write_otio:
        try:
            otio_info = export_otio(serializable, otio_path, project=project, fps=fps)
        except RuntimeError as exc:
            otio_info = {"ok": False, "error": str(exc)}

    qa = evaluate_video_qa(
        mp4_path=output,
        expected_width=width,
        expected_height=height,
        expected_fps=fps,
        audio_mode="real",
        require_audio=True,
        silent_ok=False,
        allow_letterbox=False,
        check_anti_rewind=not bool(edit.get("allow_cyclic")),
        produce_meta={
            "source_clip_count": len(resolved),
            "distinct_clips_used": len({c["path"] for c in resolved}),
            "intentional_silence": edit.get("intentional_silence") or [],
        },
    )
    visual = evaluate_visual_anti_rewind(output, allow_cyclic=bool(edit.get("allow_cyclic")))
    delivery = check_delivery(output)
    defaults = check_delivery_defaults(output)
    errors = list(qa.get("errors") or [])
    if not visual.get("ok"):
        errors.extend([i.get("message") for i in visual.get("issues") or []])
    if not delivery.get("ok"):
        errors.extend(delivery.get("errors") or [])
    if not defaults.get("ok"):
        errors.extend(defaults.get("errors") or [])
    ok = bool(qa.get("ok")) and bool(visual.get("ok")) and bool(delivery.get("ok")) and bool(defaults.get("ok"))
    audio_mode = "native_clip_audio" if native and mix_path is None else "master_audio"
    if allow_placeholder_audio and native and not any(c.get("has_audio") for c in resolved) and mix_path is None:
        audio_mode = "placeholder_audio"
    return {
        "ok": ok,
        "video_qa_ok": bool(qa.get("ok")) and bool(delivery.get("ok")) and bool(defaults.get("ok")),
        "anti_rewind_ok": bool(visual.get("ok")),
        "engine": "engines/studio/assemble",
        "output_path": str(output),
        "edit_path": str(edit_path),
        "otio_path": str(otio_path) if otio_info and otio_info.get("ok") else "",
        "otio": otio_info,
        "clips_used": [c["path"] for c in resolved],
        "clip_count": len(resolved),
        "duration_sec": edit_out["duration_sec"],
        "audio_mode": audio_mode,
        "video_qa": qa,
        "visual_anti_rewind": visual,
        "delivery_spec": delivery,
        "delivery_default": defaults,
        "silence_cut": silence_info,
        "errors": errors,
        "subtitles_burned": bool(sub_path),
    }


def _optional_audio(project: Path, raw: Any) -> Optional[Path]:
    if raw in (None, ""):
        return None
    path = resolve_media_path(project, str(raw))
    if not path.is_file():
        raise FileNotFoundError(f"missing audio file {path}")
    if path.suffix.lower() not in AUDIO_EXTS:
        raise ValueError(f"audio must be wav/mp3/m4a/ogg/flac: {path}")
    return path


def _fail(errors: Sequence[str]) -> Dict[str, Any]:
    return {
        "ok": False,
        "video_qa_ok": False,
        "anti_rewind_ok": False,
        "engine": "engines/studio/assemble",
        "errors": [str(e) for e in errors],
        "audio_mode": "",
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Assemble edit.json clips to a delivery MP4")
    parser.add_argument("--project", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--audio", default="")
    parser.add_argument("--bgm", default="")
    parser.add_argument("--ambience", default="")
    parser.add_argument("--subtitles", default="")
    parser.add_argument("--allow-placeholder-audio", action="store_true")
    parser.add_argument("--tighten-voice", action="store_true")
    parser.add_argument("--cut-silence", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        payload = assemble_edit(
            Path(args.project),
            Path(args.output),
            audio=args.audio,
            bgm=args.bgm,
            ambience=args.ambience,
            subtitles=args.subtitles,
            allow_placeholder_audio=bool(args.allow_placeholder_audio),
            tighten=bool(args.tighten_voice),
            cut_silence_flag=bool(args.cut_silence),
        )
    except (OSError, ValueError, RuntimeError, FileNotFoundError) as exc:
        payload = _fail([str(exc)])
    print(json.dumps(payload, indent=2 if args.json else None))
    return 0 if payload.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
