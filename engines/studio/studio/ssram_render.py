"""Official SSRAM studio render: storyboard/cels -> MP4 with MOTION-01/02 + video_qa."""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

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
from studio.video_qa import evaluate_video_qa

STUDIO_MODES = ("komik", "ugc", "remake", "clip")
DEFAULT_TRANSITION = 0.26


def _ffmpeg() -> str:
    path = shutil.which("ffmpeg")
    if not path:
        raise RuntimeError("ffmpeg binary not found on PATH")
    return path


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


def render_storyboard(
    project: Path,
    output: Path,
    *,
    transition_sec: float = DEFAULT_TRANSITION,
) -> Dict[str, Any]:
    board = load_storyboard(project)
    gate = validate_pose_sequence(board, enforce_min_hold=True, min_hold_sec=MIN_HOLD_SEC, cel_animation=False)
    if not gate.get("ok"):
        return {
            "ok": False,
            "video_qa_ok": False,
            "anti_rewind_ok": False,
            "engine": "engines/studio",
            "errors": [i.get("message") for i in gate.get("issues") or []],
            "gates": gate,
        }

    width = int(board.get("width") or 360)
    height = int(board.get("height") or 640)
    fps = int(board.get("fps") or 24)
    trans = float(board.get("transition_sec") or transition_sec)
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
        return {
            "ok": False,
            "video_qa_ok": False,
            "anti_rewind_ok": False,
            "errors": ["storyboard needs at least 2 poses"],
        }

    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg = _ffmpeg()
    # Build concat with forward cross-dissolve via xfade chain.
    inputs: List[str] = []
    filters: List[str] = []
    for i, clip in enumerate(clips):
        inputs.extend(["-loop", "1", "-t", f"{clip['hold']:.3f}", "-i", str(clip["path"])])
        filters.append(
            f"[{i}:v]scale={width}:{height}:force_original_aspect_ratio=decrease,"
            f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,fps={fps},format=yuv420p,setsar=1[v{i}]"
        )
    current = "v0"
    offset = clips[0]["hold"] - trans
    for i in range(1, len(clips)):
        out_lbl = f"x{i}"
        filters.append(
            f"[{current}][v{i}]xfade=transition=fade:duration={trans:.3f}:offset={max(0.01, offset):.3f}[{out_lbl}]"
        )
        current = out_lbl
        offset += clips[i]["hold"] - trans
    duration = sum(c["hold"] for c in clips) - trans * (len(clips) - 1)
    duration = max(duration, 0.5)
    audio_idx = len(clips)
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
        *inputs,
        "-f",
        "lavfi",
        "-i",
        f"sine=frequency=196:sample_rate=44100:duration={duration:.3f}",
        "-filter_complex",
        ";".join(filters),
        "-map",
        f"[{current}]",
        "-map",
        f"{audio_idx}:a",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-ac",
        "2",
        "-shortest",
        "-movflags",
        "+faststart",
        str(output),
    ]
    res = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=120)
    if res.returncode != 0 or not output.is_file():
        return {
            "ok": False,
            "video_qa_ok": False,
            "anti_rewind_ok": bool(gate.get("ok")),
            "errors": [f"ffmpeg render failed: {(res.stderr or res.stdout or '').strip()}"],
            "gates": gate,
        }
    return qa_rendered(output, sequence_gate=gate)


def qa_rendered(mp4: Path, sequence_gate: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    width, height, fps = _video_dims(mp4)
    qa = evaluate_video_qa(
        mp4_path=Path(mp4),
        expected_width=width,
        expected_height=height,
        expected_fps=fps,
        audio_mode="lavfi_ambient",
        require_audio=True,
        silent_ok=False,
        allow_letterbox=True,
        check_anti_rewind=True,
    )
    visual = evaluate_visual_anti_rewind(Path(mp4))
    seq_ok = True if sequence_gate is None else bool(sequence_gate.get("ok"))
    anti_ok = seq_ok and bool(visual.get("ok")) and bool(qa.get("anti_rewind_ok", visual.get("ok")))
    video_ok = bool(qa.get("ok"))
    ok = video_ok and anti_ok
    errors = list(qa.get("errors") or [])
    if sequence_gate and not sequence_gate.get("ok"):
        errors.extend([i.get("message") for i in sequence_gate.get("issues") or []])
    if not visual.get("ok"):
        errors.extend([i.get("message") for i in visual.get("issues") or []])
    payload = {
        "ok": ok,
        "engine": "engines/studio",
        "output_path": str(mp4),
        "sha256": file_sha256(mp4) if Path(mp4).is_file() else "",
        "video_qa_ok": video_ok,
        "anti_rewind_ok": anti_ok,
        "video_qa": qa,
        "visual_anti_rewind": visual,
        "sequence_gate": sequence_gate,
        "errors": errors,
    }
    return payload


def render_project(mode: str, project: Path, output: Path) -> Dict[str, Any]:
    mode = str(mode or "").strip().lower()
    project = Path(project)
    output = Path(output)
    if mode not in STUDIO_MODES:
        return {"ok": False, "errors": [f"studio render does not handle mode {mode}"]}
    if not project.is_dir():
        return {"ok": False, "errors": [f"project dir missing: {project}"]}
    try:
        return render_storyboard(project, output)
    except (OSError, ValueError, FileNotFoundError, RuntimeError) as exc:
        return {
            "ok": False,
            "video_qa_ok": False,
            "anti_rewind_ok": False,
            "engine": "engines/studio",
            "errors": [str(exc)],
        }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Official SSRAM studio render")
    parser.add_argument("--mode", required=True, choices=STUDIO_MODES)
    parser.add_argument("--project", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--qa-only", action="store_true")
    args = parser.parse_args(argv)
    if args.qa_only:
        payload = qa_rendered(Path(args.output))
    else:
        payload = render_project(args.mode, Path(args.project), Path(args.output))
    payload["mode"] = args.mode
    print(json.dumps(payload, indent=2 if args.json else None))
    return 0 if payload.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
