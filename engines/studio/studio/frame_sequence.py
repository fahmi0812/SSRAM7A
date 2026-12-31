"""Frame-sequence renderer for Muse7-Agensi: lip/pose switching over distinct keyframes with audio-synced scheduling."""
import hashlib
import math
import os
import shutil
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from core.config import Muse7Config
from core.resource_governor import ResourceGovernor
from core.resource_reaper import ResourceReaper
from core.taint_guard import TaintGuard
from core.wave_coordinator import WaveCoordinator
from studio.camera_director import format_camera_prompt_directive, plan_shot_sequence, apply_shot_plan_to_scenes
from studio.directing import (
    direct_episode,
    enforce_directing_gates,
    prepare_directed_episode,
    resolve_directing_mode,
    synthetic_episode_from_shots,
)
from studio.sfx_director import resolve_audio_filter
from studio.video_qa import detect_silence_intervals
from studio.vfx_director import (
    apply_comfort_pacing,
    build_beat_camera_filter as build_vfx_camera_filter,
    build_color_grade_filter,
    build_hit_stop_filter,
    plan_beat_vfx,
    transition_duration_sec,
)
from tools.media_qa import (
    assert_safe_media_path,
    probe_input_max_volume_db,
    verify_rendered_video,
)

_THUMB_SIZE = 128
_TILE_GRID = 8

FPS_PRESETS: Tuple[int, ...] = (24, 30, 60)
DEFAULT_FPS: int = 24
MAX_RECOMMENDED_FPS: int = 60
ANIMATION_MODES: Tuple[str, ...] = ("auto", "story_beats", "lip_sync_cel", "cel_frames")
MAX_STORY_CUT_RATE_PER_SEC: float = 1.2
_MIDDLE_CAMERA_MOVES: Tuple[str, ...] = ("slow_push_in", "drift_up_charge", "gentle_pan_in")
_ALLOWED_XFADE_TRANSITIONS: Tuple[str, ...] = (
    "fade",
    "fadewhite",
    "fadeblack",
    "dissolve",
    "smoothleft",
    "smoothright",
    "wipeleft",
    "wiperight",
    "slideleft",
    "slideright",
    "slideup",
    "zoomin",
    "none",
)
CADENCE_PRESETS: Dict[str, float] = {
    "speech_022": 0.22,
    "on_6s": 0.25,
    "on_4s": 0.167,
    "on_3s": 0.125,
    "on_2s": 0.083,
    "on_1s": 0.042,
}
DEFAULT_CEL_PRESET: str = "limited_anime"
CEL_FRAME_PRESETS: Dict[str, Dict[str, Any]] = {
    "limited_anime": {
        "frames_per_shot": 4,
        "hold_frames": 6,
        "shot_transition": "fade",
        "label": "Limited anime (4 pose/shot, on 6s @24fps)",
    },
    "cel_classic": {
        "frames_per_shot": 8,
        "hold_frames": 4,
        "shot_transition": "fade",
        "label": "Cel klasik (8 pose/shot, on 4s @24fps)",
    },
    "tv_on_2s": {
        "frames_per_shot": 12,
        "hold_frames": 2,
        "shot_transition": "none",
        "label": "TV anime on 2s (12 pose/shot, 12 unik/dtk @24fps)",
    },
}


def _cel_motion_phases(frames_per_shot: int) -> Tuple[str, ...]:
    n = int(frames_per_shot)
    if n == 4:
        return ("anticipation", "motion_in", "peak_action", "follow_through")
    if n == 8:
        return (
            "anticipation",
            "motion_start",
            "breakdown_1",
            "accel",
            "peak_action",
            "impact_hold",
            "recoil",
            "follow_through",
        )
    if n == 12:
        return (
            "hold_setup",
            "anticipation_1",
            "anticipation_2",
            "motion_start",
            "breakdown_1",
            "breakdown_2",
            "accel",
            "peak_action",
            "impact_hold",
            "overshoot",
            "recoil",
            "follow_through",
        )
    return tuple(f"phase_{i + 1}" for i in range(max(1, n)))


def build_cel_shot_waves(
    scenes: Sequence[Dict[str, Any]],
    anchor_prompt: str = "",
    cel_preset: str = DEFAULT_CEL_PRESET,
    max_calls_per_wave: int = 4,
    anchor_locked: bool = False,
    improve_mode: str = "auto",
) -> Dict[str, Any]:
    """Expand scenes into ordered cel-animation motion-phase waves with <=4 calls per wave (QA-07)."""
    if cel_preset not in CEL_FRAME_PRESETS:
        valid = ", ".join(CEL_FRAME_PRESETS.keys())
        raise ValueError(f"Unknown cel_preset {cel_preset!r}; valid presets: {valid}")
    max_calls = int(max_calls_per_wave)
    if max_calls < 1 or max_calls > 4:
        raise ValueError(f"max_calls_per_wave must be in 1..4 (QA-07), got {max_calls_per_wave!r}")

    preset = CEL_FRAME_PRESETS[cel_preset]
    fpshot = int(preset["frames_per_shot"])
    hold_frames = int(preset["hold_frames"])
    phases = _cel_motion_phases(fpshot)

    directed_scenes = [dict(sc) for sc in scenes if isinstance(sc, dict)]
    auto_mode = str(improve_mode or "auto").strip().lower() != "manual"
    if auto_mode and directed_scenes:
        missing = any(
            not (
                isinstance(sc.get("camera"), dict)
                and sc["camera"].get("shot_size")
                and sc["camera"].get("camera_angle")
                and sc["camera"].get("camera_height")
            )
            for sc in directed_scenes
        )
        if missing:
            shot_plan = plan_shot_sequence(directed_scenes, improve_mode="auto")
            directed_scenes = apply_shot_plan_to_scenes(directed_scenes, shot_plan)

    frame_items: List[Dict[str, Any]] = []
    global_idx = 0
    prev_target: Optional[str] = None
    for shot_idx, sc in enumerate(directed_scenes):
        shot_id = str(sc.get("scene_id") or f"S{shot_idx + 1:02d}")
        raw_visual = str(sc.get("visual_prompt") or sc.get("card_headline") or "").strip()
        vis_clause = f" Scene visual: {raw_visual}." if raw_visual else ""
        cam = sc.get("camera") if isinstance(sc.get("camera"), dict) else {}
        travel_bridge = str(cam.get("transition_from_prev") or "").strip().lower() == "travel_bridge" or str(
            cam.get("process_phase") or ""
        ).strip().lower() == "travel_or_process"
        cam_directive = format_camera_prompt_directive(cam)
        for frame_idx, phase in enumerate(phases):
            step_num = frame_idx + 1
            target_id = f"{shot_id}_F{frame_idx:02d}"
            auto_cut = auto_mode and frame_idx == 0
            if travel_bridge:
                lock_clause = (
                    "Edit previous frame: keep S00 identity and outfit; unlock camera and background so the subject "
                    f"travels through space with parallax; Camera blocking: {cam_directive}; "
                )
            elif auto_cut:
                lock_clause = (
                    "Edit from S00: keep S00 identity and outfit; hold lighting continuity; "
                    f"cut to a new shot camera: {cam_directive}; Camera blocking: {cam_directive}; "
                )
            elif auto_mode:
                lock_clause = (
                    "Edit previous frame: keep S00 identity and outfit; hold lighting continuity; "
                    f"hold this shot camera: {cam_directive}; Camera blocking: {cam_directive}; "
                )
            else:
                lock_clause = (
                    "Edit previous frame: keep S00 identity and outfit; hold lighting continuity; "
                )
            prompt = (
                f"{lock_clause}advance character/prop motion phase to {phase} (step {step_num}/{fpshot}) "
                f"from the previous pose; no teleport.{vis_clause}"
            )
            depends_on = "S00" if (prev_target is None or auto_cut) else prev_target
            frame_items.append(
                {
                    "wave_index": 0,
                    "call_index": 0,
                    "shot_id": shot_id,
                    "shot_index": shot_idx,
                    "frame_index": frame_idx,
                    "global_index": global_idx,
                    "phase": phase,
                    "depends_on": depends_on,
                    "target_id": target_id,
                    "prompt": prompt,
                }
            )
            prev_target = target_id
            global_idx += 1

    all_items: List[Dict[str, Any]] = []
    if not anchor_locked:
        s00_text = str(anchor_prompt or "").strip() or (
            "Master character and palette reference sheet (no text, no speech bubbles), neutral studio lighting"
        )
        all_items.append(
            {
                "wave_index": 0,
                "call_index": 1,
                "shot_id": "S00",
                "shot_index": -1,
                "frame_index": 0,
                "global_index": -1,
                "phase": "anchor",
                "depends_on": None,
                "prompt": s00_text,
            }
        )
    all_items.extend(frame_items)

    waves: List[List[Dict[str, Any]]] = []
    for start in range(0, len(all_items), max_calls):
        wave_idx = len(waves)
        chunk: List[Dict[str, Any]] = []
        for offset, item in enumerate(all_items[start : start + max_calls]):
            entry = dict(item)
            entry["wave_index"] = wave_idx
            entry["call_index"] = offset + 1
            chunk.append(entry)
        waves.append(chunk)

    return {
        "cel_preset": cel_preset,
        "frames_per_shot": fpshot,
        "hold_frames": hold_frames,
        "total_shots": len(scenes),
        "total_frames": len(frame_items),
        "total_image_calls": len(all_items),
        "total_waves": len(waves),
        "max_calls_per_wave": max_calls,
        "waves": waves,
    }


def _transition_frame_count(transition: str, fps: int, fallback_frames: int = 6) -> int:
    name = str(transition or "none").strip().lower()
    if name in ("", "none"):
        return 0
    dur = transition_duration_sec(name, fps=fps)
    if dur <= 0.0:
        return max(0, int(fallback_frames))
    return max(2, int(round(dur * max(1, int(fps)))))


def _allocate_integer_frames(total: int, weights: Sequence[int]) -> List[int]:
    """Split `total` frames across buckets proportionally with >=1 frame per bucket and exact sum."""
    n = len(weights)
    if n <= 0:
        return []
    if total < n:
        raise ValueError(f"Cannot allocate {total} frames across {n} items (need >= 1 per item)")
    safe_w = [max(1, int(w)) for w in weights]
    weight_sum = sum(safe_w)
    remaining = total - n
    counts = [1] * n
    remainders: List[Tuple[float, int]] = []
    used = 0
    for i, w in enumerate(safe_w):
        exact = (remaining * w) / float(weight_sum)
        add = int(exact)
        counts[i] += add
        used += add
        remainders.append((exact - add, i))
    leftover = remaining - used
    remainders.sort(key=lambda pair: (-pair[0], pair[1]))
    for i in range(leftover):
        counts[remainders[i % n][1]] += 1
    return counts


def build_cel_frame_schedule(
    keyframes: Sequence[Path],
    total_frames: int,
    fps: int = DEFAULT_FPS,
    shot_counts: Optional[Sequence[int]] = None,
    shot_transition_frames: int = 4,
    cel_preset: str = DEFAULT_CEL_PRESET,
    shot_weights: Optional[Sequence[float]] = None,
) -> List[Dict[str, Any]]:
    """Build a crisp stepped cel-frame schedule partitioned into shots with optional shot-boundary fades."""
    if cel_preset not in CEL_FRAME_PRESETS:
        valid = ", ".join(CEL_FRAME_PRESETS.keys())
        raise ValueError(f"Unknown cel_preset {cel_preset!r}; valid presets: {valid}")
    paths = [str(Path(p)) for p in keyframes]
    n_kf = len(paths)
    if n_kf < 2:
        raise ValueError("build_cel_frame_schedule requires at least 2 keyframes")
    tot = int(total_frames)
    if tot < 2:
        raise ValueError("total_frames must be >= 2")
    if tot < n_kf:
        raise ValueError(f"total_frames ({tot}) must be >= number of keyframes ({n_kf})")
    fps_i = int(fps)
    if fps_i <= 0:
        raise ValueError("fps must be > 0")

    preset = CEL_FRAME_PRESETS[cel_preset]
    fpshot = int(preset["frames_per_shot"])
    shot_trans = str(preset["shot_transition"])

    groups: List[int] = []
    if shot_counts is not None:
        raw_counts = [int(c) for c in shot_counts]
        if not raw_counts or any(c < 1 for c in raw_counts):
            raise ValueError("shot_counts must be non-empty positive integers")
        if sum(raw_counts) != n_kf:
            raise ValueError(
                f"shot_counts sum ({sum(raw_counts)}) must equal len(keyframes) ({n_kf})"
            )
        groups = raw_counts
    else:
        chunk_sz = min(fpshot, n_kf)
        rem = n_kf
        while rem > 0:
            take = min(chunk_sz, rem)
            groups.append(take)
            rem -= take
        if len(groups) >= 2 and groups[-1] == 1:
            groups[-2] += 1
            groups.pop()

    if shot_weights is not None and len(list(shot_weights)) == len(groups):
        weight_ints = [max(1, int(round(float(w) * 100.0))) for w in shot_weights]
        shot_frame_totals = _allocate_integer_frames(tot, weight_ints)
    else:
        shot_frame_totals = _allocate_integer_frames(tot, groups)
    trans_f = max(0, int(shot_transition_frames))

    schedule: List[Dict[str, Any]] = []
    cursor_frame = 0
    global_idx = 0
    kf_cursor = 0
    for shot_idx, count in enumerate(groups):
        shot_total = shot_frame_totals[shot_idx]
        frame_durations = _allocate_integer_frames(shot_total, [1] * count)
        for frame_in_shot in range(count):
            dur_f = frame_durations[frame_in_shot]
            start_f = cursor_frame
            end_f = cursor_frame + dur_f
            cursor_frame = end_f
            if frame_in_shot == 0:
                role = "shot_start"
            elif frame_in_shot == count - 1:
                role = "shot_end"
            else:
                role = "cel_step"
            if shot_idx >= 1 and frame_in_shot == 0 and trans_f > 0 and shot_trans != "none":
                prev_shot_len = shot_frame_totals[shot_idx - 1]
                if prev_shot_len > trans_f and shot_total > trans_f:
                    transition_in = shot_trans
                else:
                    transition_in = "none"
            else:
                transition_in = "none"
            start_s = start_f / float(fps_i)
            end_s = end_f / float(fps_i)
            schedule.append(
                {
                    "index": global_idx,
                    "path": paths[kf_cursor],
                    "shot_index": shot_idx,
                    "frame_in_shot": frame_in_shot,
                    "start_frame": start_f,
                    "end_frame": end_f,
                    "duration_frames": dur_f,
                    "start_sec": round(start_s, 6),
                    "end_sec": round(end_s, 6),
                    "duration_sec": round(end_s - start_s, 6),
                    "role": role,
                    "transition_in": transition_in,
                }
            )
            global_idx += 1
            kf_cursor += 1

    return schedule


def resolve_cadence_swap_interval(
    cadence: Optional[str] = None,
    swap_interval_sec: float = 0.22,
) -> float:
    """Resolve pose swap interval in seconds from a cadence preset name or explicit float."""
    if cadence is not None:
        key = str(cadence).strip()
        if key not in CADENCE_PRESETS:
            valid = ", ".join(CADENCE_PRESETS.keys())
            raise ValueError(f"Unknown cadence preset {cadence!r}; valid presets: {valid}")
        return float(CADENCE_PRESETS[key])
    val = float(swap_interval_sec)
    if val <= 0.0:
        raise ValueError(f"swap_interval_sec must be > 0, got {swap_interval_sec!r}")
    return val


def fps_warning_for(fps: int) -> Optional[str]:
    """Return warning message when FPS exceeds social/frame-sequence recommendations."""
    fps_i = int(fps)
    if fps_i > MAX_RECOMMENDED_FPS:
        return (
            f"fps={fps_i} exceeds MAX_RECOMMENDED_FPS={MAX_RECOMMENDED_FPS}; "
            "social platforms cap output at 30-60fps and high FPS bloats RSS/file size "
            "without adding expression to pose keyframes."
        )
    return None


def _resolve_data_dir(data_dir: Optional[Path] = None) -> Path:
    if data_dir is not None:
        return Path(data_dir).expanduser()
    env_dir = os.environ.get("MUSE7_DATA_DIR", "").strip()
    if env_dir:
        return Path(env_dir).expanduser()
    return Path.home() / ".muse7"


def _resolve_tmp_dir(data_dir: Optional[Path] = None, tmp_dir: Optional[Path] = None) -> Path:
    resolved = Path(tmp_dir).expanduser() if tmp_dir is not None else (_resolve_data_dir(data_dir) / "tmp")
    resolved.mkdir(parents=True, exist_ok=True)
    return resolved


def _make_coordinator(data_dir: Path) -> WaveCoordinator:
    limits = Muse7Config().get_resource_limits()
    return WaveCoordinator(
        data_dir=data_dir,
        governor=ResourceGovernor(limits=limits),
        reaper=ResourceReaper(data_dir),
        taint_guard=TaintGuard(),
        rss_budget_mib=float(limits.get("rss_budget_mib", 235)),
    )


def _ffmpeg_bin() -> str:
    path = shutil.which("ffmpeg")
    if not path:
        raise RuntimeError("ffmpeg binary not found on PATH")
    return path


def _escape_concat_path(path: Path) -> str:
    raw = str(path).replace("'", "'\\''")
    return f"'{raw}'"


def _escape_ass_filter_path(path: Path) -> str:
    raw = str(path)
    raw = raw.replace("\\", "\\\\")
    raw = raw.replace(":", "\\:")
    raw = raw.replace("'", "\\'")
    raw = raw.replace("[", "\\[")
    raw = raw.replace("]", "\\]")
    return raw


def _escape_ass_text(text: str) -> str:
    out = str(text).replace("\\", "\\\\")
    out = out.replace("{", "\\{").replace("}", "\\}")
    out = out.replace("\r\n", "\n").replace("\r", "\n").replace("\n", "\\N")
    return out


def _format_ass_time(sec: float) -> str:
    clamped = max(0.0, float(sec))
    total_cs = int(round(clamped * 100.0))
    hours = total_cs // 360000
    rem = total_cs % 360000
    minutes = rem // 6000
    rem = rem % 6000
    seconds = rem // 100
    centis = rem % 100
    return f"{hours}:{minutes:02d}:{seconds:02d}.{centis:02d}"


def _mean_abs_diff_bytes(a: bytes, b: bytes) -> float:
    n = min(len(a), len(b))
    if n <= 0:
        return 0.0
    total = 0
    for idx in range(n):
        diff = a[idx] - b[idx]
        total += diff if diff >= 0 else -diff
    return float(total) / float(n)


def _tile_top2_avg_diff(a: bytes, b: bytes, size: int = _THUMB_SIZE, grid: int = _TILE_GRID) -> float:
    tile_sz = size // grid
    if tile_sz <= 0:
        return _mean_abs_diff_bytes(a, b)
    tile_means: List[float] = []
    tile_area = float(tile_sz * tile_sz)
    for ty in range(grid):
        y0 = ty * tile_sz
        for tx in range(grid):
            x0 = tx * tile_sz
            s = 0
            for dy in range(tile_sz):
                row_off = (y0 + dy) * size + x0
                for dx in range(tile_sz):
                    diff = a[row_off + dx] - b[row_off + dx]
                    s += diff if diff >= 0 else -diff
            tile_means.append(float(s) / tile_area)
    if not tile_means:
        return 0.0
    tile_means.sort(reverse=True)
    top_k = tile_means[:2]
    return sum(top_k) / float(len(top_k))


def recommended_keyframe_count(duration_sec: float) -> Tuple[int, int]:
    """Return recommended (min, max) distinct keyframe count for a target video duration."""
    dur = float(duration_sec)
    if dur <= 6.0:
        return (4, 6)
    if dur <= 12.0:
        return (6, 12)
    if dur <= 30.0:
        return (12, 20)
    return (
        min(24, max(12, int(dur * 0.5))),
        min(32, max(20, int(dur * 0.75))),
    )


def measure_distinct_keyframes(
    paths: Sequence[Path],
    *,
    min_mean_abs_diff: float = 2.0,
    min_tile_diff: float = 10.0,
) -> List[Path]:
    """Filter keyframes to visually distinct images using lazy PIL grayscale tiles or SHA-256 fallback."""
    validated: List[Path] = []
    for raw in paths:
        safe = assert_safe_media_path(Path(raw))
        if not safe.is_file() or safe.stat().st_size <= 0:
            raise ValueError(f"Keyframe missing or empty: {safe}")
        validated.append(safe)

    if not validated:
        return []

    pil_image: Any = None
    try:
        from PIL import Image  # type: ignore[import-not-found]

        pil_image = Image
    except ImportError:
        pil_image = None

    kept_paths: List[Path] = []
    if pil_image is None:
        seen_hashes: set = set()
        for path in validated:
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            if digest not in seen_hashes:
                seen_hashes.add(digest)
                kept_paths.append(path)
        return kept_paths

    kept_thumbs: List[bytes] = []
    for path in validated:
        with pil_image.open(path) as img:
            gray = img.convert("L")
            resized = gray.resize((_THUMB_SIZE, _THUMB_SIZE))
            thumb_bytes = resized.tobytes()

        is_distinct = True
        for prev in kept_thumbs:
            global_diff = _mean_abs_diff_bytes(thumb_bytes, prev)
            top2_diff = _tile_top2_avg_diff(thumb_bytes, prev, size=_THUMB_SIZE, grid=_TILE_GRID)
            if global_diff < float(min_mean_abs_diff) and top2_diff < float(min_tile_diff):
                is_distinct = False
                break

        if is_distinct:
            kept_paths.append(path)
            kept_thumbs.append(thumb_bytes)

    return kept_paths


def resample_motion_progress_frames(
    paths: Sequence[Path],
    target_count: int,
) -> List[Path]:
    """Pick frames by motion progress using consecutive visual diffs (mawari-style diff_prev)."""
    validated: List[Path] = []
    for raw in paths:
        safe = assert_safe_media_path(Path(raw))
        if not safe.is_file() or safe.stat().st_size <= 0:
            raise ValueError(f"Keyframe missing or empty: {safe}")
        validated.append(safe)
    want = max(1, int(target_count))
    if len(validated) <= want:
        return list(validated)

    thumbs: List[bytes] = []
    pil_image: Any = None
    try:
        from PIL import Image  # type: ignore[import-not-found]

        pil_image = Image
    except ImportError:
        pil_image = None
    for path in validated:
        opened = False
        if pil_image is not None:
            try:
                with pil_image.open(path) as img:
                    thumbs.append(img.convert("L").resize((_THUMB_SIZE, _THUMB_SIZE)).tobytes())
                opened = True
            except (OSError, ValueError):
                opened = False
        if not opened:
            thumbs.append(hashlib.sha256(path.read_bytes()).digest())
            pil_image = None

    diffs: List[float] = [0.0]
    for idx in range(1, len(thumbs)):
        if pil_image is None:
            diffs.append(0.0 if thumbs[idx] == thumbs[idx - 1] else 1.0)
        else:
            diffs.append(_mean_abs_diff_bytes(thumbs[idx], thumbs[idx - 1]))
    progress = [0.0]
    for delta in diffs[1:]:
        progress.append(progress[-1] + max(0.0, float(delta)))
    total = progress[-1] if progress[-1] > 0 else float(len(validated) - 1)
    chosen: List[int] = [0]
    for step in range(1, want - 1):
        goal = total * (float(step) / float(want - 1))
        best = min(range(len(progress)), key=lambda i: abs(progress[i] - goal))
        if best not in chosen:
            chosen.append(best)
    if (len(validated) - 1) not in chosen:
        chosen.append(len(validated) - 1)
    chosen = sorted(set(chosen))
    while len(chosen) < want:
        for idx in range(len(validated)):
            if idx not in chosen:
                chosen.append(idx)
                break
        chosen = sorted(chosen)
    return [validated[i] for i in chosen[:want]]


def classify_keyframe_motion(
    paths: Sequence[Path],
    *,
    full_pose_mad: float = 8.0,
) -> str:
    """Classify keyframes as 'story_beats' (full-pose/framing shifts) or 'lip_sync_cel' (locked body)."""
    if len(paths) < 2:
        return "story_beats"

    pil_image: Any = None
    try:
        from PIL import Image  # type: ignore[import-not-found]

        pil_image = Image
    except ImportError:
        return "story_beats"

    thumbs: List[bytes] = []
    for raw in paths:
        safe = assert_safe_media_path(Path(raw))
        with pil_image.open(safe) as img:
            gray = img.convert("L")
            resized = gray.resize((_THUMB_SIZE, _THUMB_SIZE))
            thumbs.append(resized.tobytes())

    diffs: List[float] = []
    for idx in range(len(thumbs) - 1):
        diffs.append(_mean_abs_diff_bytes(thumbs[idx], thumbs[idx + 1]))
    if not diffs:
        return "story_beats"

    diffs.sort()
    mid = len(diffs) // 2
    if len(diffs) % 2 == 1:
        median_mad = diffs[mid]
    else:
        median_mad = (diffs[mid - 1] + diffs[mid]) / 2.0

    return "story_beats" if median_mad >= float(full_pose_mad) else "lip_sync_cel"


def build_story_beat_schedule(
    keyframe_paths: Sequence[Path],
    duration_sec: float,
    fps: int = 24,
    subtitles: Optional[Sequence[Dict[str, Any]]] = None,
    *,
    transition_frames: int = 6,
    improve_mode: str = "manual",
) -> List[Dict[str, Any]]:
    """Map keyframes sequentially ONCE across the timeline with distinct camera moves and transitions."""
    paths = [str(Path(p)) for p in keyframe_paths]
    k = len(paths)
    if k < 2:
        raise ValueError("build_story_beat_schedule requires at least 2 distinct keyframes")
    dur = float(duration_sec)
    if dur <= 0.0:
        raise ValueError("duration_sec must be > 0")
    fps_i = int(fps)
    if fps_i <= 0:
        raise ValueError("fps must be > 0")

    total_frames = max(k, int(round(dur * fps_i)))
    min_beat_frames = max(max(0, int(transition_frames)) + 2, 12)
    if str(improve_mode or "manual").strip().lower() != "manual":
        comfort_frames = int(round(1.4 * fps_i))
        if total_frames >= k * comfort_frames:
            min_beat_frames = max(min_beat_frames, comfort_frames)

    starts: List[int] = [0] * k
    used_subtitles = False
    if subtitles and len(subtitles) >= k:
        n_subs = len(subtitles)
        cand_starts: List[int] = [0]
        valid = True
        for i in range(1, k):
            g_start = (i * n_subs) // k
            entry = subtitles[g_start]
            if not isinstance(entry, dict) or "start" not in entry:
                valid = False
                break
            t_start = max(0.0, float(entry["start"]))
            f_start = int(round(t_start * fps_i))
            cand_starts.append(f_start)
        if valid:
            starts[0] = 0
            for i in range(1, k):
                lo = starts[i - 1] + 1
                hi = total_frames - (k - i)
                starts[i] = max(lo, min(hi, cand_starts[i]))
            used_subtitles = True

    if not used_subtitles:
        starts = [(i * total_frames) // k for i in range(k)]

    if total_frames >= k * min_beat_frames:
        for i in range(1, k):
            lo = starts[i - 1] + min_beat_frames
            hi = total_frames - (k - i) * min_beat_frames
            if starts[i] < lo:
                starts[i] = lo
            elif starts[i] > hi:
                starts[i] = hi

    schedule: List[Dict[str, Any]] = []
    for i in range(k):
        start_f = starts[i]
        end_f = starts[i + 1] if i + 1 < k else total_frames
        start_s = start_f / float(fps_i)
        end_s = end_f / float(fps_i)
        if i == 0:
            role = "intro"
            camera_move = "reveal_pull_out"
            transition_in = "none"
        elif i == k - 1:
            role = "outro"
            camera_move = "impact_push_in" if k >= 3 else "slow_push_in"
            transition_in = "fadewhite" if k >= 3 else "fade"
        else:
            role = "beat"
            camera_move = _MIDDLE_CAMERA_MOVES[(i - 1) % len(_MIDDLE_CAMERA_MOVES)]
            transition_in = "fade"
        schedule.append(
            {
                "path": paths[i],
                "start_frame": start_f,
                "end_frame": end_f,
                "start_sec": round(start_s, 6),
                "end_sec": round(end_s, 6),
                "duration_sec": round(end_s - start_s, 6),
                "role": role,
                "camera_move": camera_move,
                "transition_in": transition_in,
            }
        )
    return schedule


def _build_beat_camera_filter(
    camera_move: str,
    width: int,
    height: int,
    n_frames: int,
    fps: int,
    intensity: str = "brutal",
    improve_mode: str = "manual",
    color_grade_id: str = "",
    impact_flash: bool = False,
    film_grain: bool = False,
    vignette: bool = False,
    beat_intensity: str = "",
) -> str:
    """Build single-image perspective filter for true floating-point sub-pixel eased camera motion."""
    if str(improve_mode or "manual").strip().lower() == "auto":
        vf = build_vfx_camera_filter(
            camera_move,
            width,
            height,
            n_frames,
            fps,
            intensity=intensity,
        )
        grade = build_color_grade_filter(
            color_grade_id or "doc_golden",
            beat_intensity=beat_intensity,
            film_grain=film_grain,
            vignette=vignette,
            impact_flash=impact_flash,
        )
        return f"{vf},{grade}"
    w = int(width)
    h = int(height)
    frames = max(1, int(n_frames))
    fps_i = max(1, int(fps))
    denom = max(1, frames - 1)
    u = f"min(in/{denom}\\,1)"
    p = f"(0.5-0.5*cos(PI*{u}))"
    breathe = f"sin(2*PI*in/{max(1.0, fps_i * 3.2):.3f})"

    move = str(camera_move).strip()
    if move == "reveal_pull_out":
        z_expr = f"(1.12-0.10*{p})"
        rx_expr = "0.5"
        ry_expr = f"clip(0.5+0.08*{breathe}\\,0\\,1)"
    elif move == "drift_up_charge":
        z_expr = f"(1.02+0.08*{p})"
        rx_expr = "0.5"
        ry_expr = f"clip(0.75-0.55*{p}\\,0\\,1)"
    elif move == "gentle_pan_in":
        z_expr = f"(1.04+0.06*{p})"
        rx_expr = f"clip(0.5+0.25*sin(PI*{u})\\,0\\,1)"
        ry_expr = "0.40"
    elif move == "impact_push_in":
        ease_out = f"(1-(1-{u})*(1-{u}))"
        z_expr = f"(1.00+0.10*{ease_out})"
        rx_expr = "0.5"
        ry_expr = "0.35"
    else:
        z_expr = f"(1.00+0.08*{p})"
        rx_expr = "0.5"
        ry_expr = f"clip(0.35+0.05*{breathe}\\,0\\,1)"

    x0_expr = f"((W-W/{z_expr})*{rx_expr})"
    x1_expr = f"(W/{z_expr}+(W-W/{z_expr})*{rx_expr})"
    y0_expr = f"((H-H/{z_expr})*{ry_expr})"
    y2_expr = f"(H/{z_expr}+(H-H/{z_expr})*{ry_expr})"

    return (
        f"scale={w}:{h}:force_original_aspect_ratio=increase,"
        f"crop={w}:{h},setsar=1,"
        f"perspective=x0='{x0_expr}':y0='{y0_expr}':x1='{x1_expr}':y1='{y0_expr}':"
        f"x2='{x0_expr}':y2='{y2_expr}':x3='{x1_expr}':y3='{y2_expr}':"
        f"sense=source:eval=frame:interpolation=linear,"
        "format=yuv420p,setsar=1"
    )


def _schedule_sfx_scenes(schedule: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    scenes: List[Dict[str, Any]] = []
    for idx, beat in enumerate(schedule):
        scenes.append(
            {
                "scene_id": f"S{idx + 1:02d}",
                "duration_sec": float(beat.get("duration_sec") or 0.0)
                or max(0.2, float(beat.get("end_sec") or 0.0) - float(beat.get("start_sec") or 0.0)),
                "narration": str(beat.get("role") or ""),
                "camera": {
                    "beat_intensity": str(beat.get("beat_intensity") or ""),
                    "process_phase": str(beat.get("role") or ""),
                },
            }
        )
    return scenes


def _apply_audio_mux(
    mux_cmd: List[str],
    *,
    exact_dur: float,
    improve_mode: str,
    intensity: str,
    schedule: Sequence[Dict[str, Any]],
    effective_ass: Optional[Path],
    video_vf: Optional[str] = None,
    copy_video_if_bare: bool = True,
    x264_low_rss: str = "",
    fps_i: int = 24,
    scenes: Optional[Sequence[Dict[str, Any]]] = None,
    sfx_plan: Optional[Dict[str, Any]] = None,
    location_hint: str = "",
) -> None:
    """Append video/audio maps. Auto mode uses the 3-layer SFX mix; manual keeps bare TTS."""
    mix_scenes = [sc for sc in (scenes or []) if isinstance(sc, dict)] or _schedule_sfx_scenes(schedule)
    audio_spec = resolve_audio_filter(
        exact_dur,
        improve_mode=improve_mode,
        scenes=mix_scenes,
        intensity=intensity,
        location_hint=location_hint,
        sfx_plan=sfx_plan if isinstance(sfx_plan, dict) else None,
    )
    if audio_spec.get("mode") == "auto" and audio_spec.get("filter_complex"):
        vf = video_vf
        if vf is None and effective_ass is not None:
            vf = f"ass='{_escape_ass_filter_path(effective_ass)}'"
        if vf:
            fc = f"[0:v]{vf}[vout];{audio_spec['filter_complex']}"
            mux_cmd.extend(
                [
                    "-filter_complex",
                    fc,
                    "-filter_complex_threads",
                    "1",
                    "-map",
                    "[vout]",
                    "-map",
                    f"[{audio_spec['audio_label']}]",
                    "-c:v",
                    "libx264",
                    "-preset",
                    "superfast",
                    "-x264-params",
                    x264_low_rss
                    or f"threads=1:lookahead-threads=1:rc-lookahead=2:ref=1:bframes=0:keyint={fps_i}:min-keyint={fps_i}:scenecut=0",
                    "-crf",
                    "21",
                    "-pix_fmt",
                    "yuv420p",
                    "-r",
                    str(fps_i),
                ]
            )
        else:
            mux_cmd.extend(
                [
                    "-filter_complex",
                    str(audio_spec["filter_complex"]),
                    "-filter_complex_threads",
                    "1",
                    "-map",
                    "0:v:0",
                    "-map",
                    f"[{audio_spec['audio_label']}]",
                ]
            )
            if copy_video_if_bare:
                mux_cmd.extend(["-c:v", "copy"])
        return

    mux_cmd.extend(["-map", "0:v:0", "-map", "1:a:0"])
    vf = video_vf
    if vf is None and effective_ass is not None:
        vf = f"ass='{_escape_ass_filter_path(effective_ass)}'"
    if vf:
        mux_cmd.extend(
            [
                "-vf",
                vf,
                "-c:v",
                "libx264",
                "-preset",
                "superfast",
                "-x264-params",
                x264_low_rss
                or f"threads=1:lookahead-threads=1:rc-lookahead=2:ref=1:bframes=0:keyint={fps_i}:min-keyint={fps_i}:scenecut=0",
                "-crf",
                "21",
                "-pix_fmt",
                "yuv420p",
                "-r",
                str(fps_i),
            ]
        )
    elif copy_video_if_bare:
        mux_cmd.extend(["-c:v", "copy"])
    mux_cmd.extend(
        [
            "-af",
            f"highpass=f=80,apad=whole_dur={exact_dur:.4f},loudnorm=I=-16:TP=-1.5:LRA=11",
        ]
    )


def _render_story_beats_video(
    ffmpeg_bin: str,
    schedule: Sequence[Dict[str, Any]],
    safe_audio: Path,
    safe_out: Path,
    *,
    width: int,
    height: int,
    fps: int,
    exact_dur: float,
    transition_frames: int,
    effective_ass: Optional[Path],
    coordinator: WaveCoordinator,
    tmp_dir: Path,
    improve_mode: str = "manual",
    intensity: str = "brutal",
    scenes: Optional[Sequence[Dict[str, Any]]] = None,
    sfx_plan: Optional[Dict[str, Any]] = None,
    location_hint: str = "",
) -> None:
    """Render each story beat with sub-pixel perspective motion, stitch pairwise via xfade, then mux audio/ASS."""
    if not schedule:
        raise ValueError("story_beats schedule is empty")

    w = int(width)
    h = int(height)
    fps_i = max(1, int(fps))
    min_beat_frames = min(int(b["end_frame"]) - int(b["start_frame"]) for b in schedule)
    planned_trans = [
        _transition_frame_count(str(b.get("transition_in") or "fade"), fps_i, int(transition_frames))
        for b in schedule[1:]
    ]
    max_planned = max(planned_trans) if planned_trans else max(0, int(transition_frames))
    auto_vfx = str(improve_mode or "manual").strip().lower() == "auto"
    base_trans = max_planned if auto_vfx and max_planned > 0 else max(0, int(transition_frames))
    eff_trans = min(max(0, int(base_trans)), max(0, min_beat_frames - 1))

    uid = uuid.uuid4().hex
    scratch: List[Path] = []
    beat_paths: List[Path] = []
    beat_render_frames: List[int] = []
    x264_low_rss = (
        f"threads=1:lookahead-threads=1:rc-lookahead=2:ref=1:bframes=0:"
        f"keyint={fps_i}:min-keyint={fps_i}:scenecut=0"
    )

    try:
        for idx, beat in enumerate(schedule):
            beat_frames = int(beat["end_frame"]) - int(beat["start_frame"])
            next_trans_frames = 0
            if idx < len(schedule) - 1:
                next_name = str(schedule[idx + 1].get("transition_in") or "fade")
                next_trans_frames = _transition_frame_count(next_name, fps_i, int(transition_frames))
                if not auto_vfx:
                    next_trans_frames = eff_trans if next_name != "none" else 0
                next_trans_frames = min(next_trans_frames, max(0, beat_frames - 1), max(0, min_beat_frames - 1))
            overlap_out = next_trans_frames
            n_render = max(1, beat_frames + overlap_out)
            clip_path = tmp_dir / f"beat_{uid}_{idx}.mp4"
            scratch.append(clip_path)
            vf = _build_beat_camera_filter(
                str(beat.get("camera_move", "slow_push_in")),
                w,
                h,
                n_render,
                fps_i,
                intensity=intensity,
                improve_mode=improve_mode,
                color_grade_id=str(beat.get("color_grade_id") or ""),
                impact_flash=bool(beat.get("impact_flash")),
                film_grain=bool(beat.get("film_grain")),
                vignette=bool(beat.get("vignette")),
                beat_intensity=str(beat.get("beat_intensity") or ""),
            )
            if str(improve_mode or "manual").strip().lower() == "auto":
                hold = build_hit_stop_filter(int(beat.get("hit_stop_frames") or 0), fps_i)
                if hold:
                    vf = f"{vf},{hold}"
            cmd = [
                ffmpeg_bin,
                "-nostdin",
                "-protocol_whitelist",
                "file,pipe",
                "-y",
                "-hide_banner",
                "-loglevel",
                "error",
                "-threads",
                "1",
                "-filter_threads",
                "1",
                "-loop",
                "1",
                "-framerate",
                str(fps_i),
                "-i",
                str(beat["path"]),
                "-vf",
                vf,
                "-frames:v",
                str(n_render),
                "-c:v",
                "libx264",
                "-preset",
                "superfast",
                "-x264-params",
                x264_low_rss,
                "-crf",
                "19",
                "-pix_fmt",
                "yuv420p",
                "-r",
                str(fps_i),
                "-an",
                str(clip_path),
            ]
            res = coordinator.run_worker(cmd, timeout_sec=120.0)
            if res.exit_code != 0 or not clip_path.is_file() or clip_path.stat().st_size <= 0:
                raise RuntimeError(f"Story beat {idx} render failed (exit {res.exit_code}): {res.stderr.strip()}")
            beat_paths.append(clip_path)
            beat_render_frames.append(n_render)

        any_xfade = any(
            str(schedule[i].get("transition_in") or "fade") != "none" for i in range(1, len(schedule))
        )
        if (eff_trans == 0 and not auto_vfx) or len(beat_paths) == 1 or (auto_vfx and not any_xfade):
            concat_txt = tmp_dir / f"beats_concat_{uid}.txt"
            stitched = tmp_dir / f"beats_stitched_{uid}.mp4"
            scratch.extend([concat_txt, stitched])
            lines = [f"file {_escape_concat_path(p)}" for p in beat_paths]
            concat_txt.write_text("\n".join(lines) + "\n", encoding="utf-8")
            cmd_concat = [
                ffmpeg_bin,
                "-nostdin",
                "-protocol_whitelist",
                "file,pipe,concat",
                "-y",
                "-hide_banner",
                "-loglevel",
                "error",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(concat_txt),
                "-c",
                "copy",
                str(stitched),
            ]
            res_c = coordinator.run_worker(cmd_concat, timeout_sec=120.0)
            if res_c.exit_code != 0 or not stitched.is_file() or stitched.stat().st_size <= 0:
                raise RuntimeError(f"Story beat concat failed (exit {res_c.exit_code}): {res_c.stderr.strip()}")
            acc_path = stitched
        else:
            acc_path = beat_paths[0]
            acc_frames = beat_render_frames[0]
            for idx in range(1, len(beat_paths)):
                trans_name = str(schedule[idx].get("transition_in", "fade")).strip()
                pair_frames = _transition_frame_count(trans_name, fps_i, int(transition_frames))
                if not auto_vfx:
                    pair_frames = 0 if trans_name == "none" else eff_trans
                pair_frames = min(pair_frames, max(0, beat_render_frames[idx] - 1), max(0, acc_frames - 1))
                if trans_name == "none" or pair_frames <= 0:
                    acc_next = tmp_dir / f"beats_acc_{uid}_{idx}.mp4"
                    scratch.append(acc_next)
                    list_txt = tmp_dir / f"beats_join_{uid}_{idx}.txt"
                    scratch.append(list_txt)
                    list_txt.write_text(
                        f"file {_escape_concat_path(acc_path)}\nfile {_escape_concat_path(beat_paths[idx])}\n",
                        encoding="utf-8",
                    )
                    cmd_join = [
                        ffmpeg_bin, "-nostdin", "-protocol_whitelist", "file,pipe,concat",
                        "-y", "-hide_banner", "-loglevel", "error",
                        "-f", "concat", "-safe", "0", "-i", str(list_txt),
                        "-c", "copy", str(acc_next),
                    ]
                    res_j = coordinator.run_worker(cmd_join, timeout_sec=120.0)
                    if res_j.exit_code != 0 or not acc_next.is_file() or acc_next.stat().st_size <= 0:
                        raise RuntimeError(
                            f"Story beat join {idx} failed (exit {res_j.exit_code}): {res_j.stderr.strip()}"
                        )
                    for old_p in (acc_path, beat_paths[idx]):
                        old_p.unlink(missing_ok=True)
                    acc_path = acc_next
                    acc_frames = acc_frames + beat_render_frames[idx]
                    continue
                if trans_name not in _ALLOWED_XFADE_TRANSITIONS:
                    trans_name = "fade"
                xd = pair_frames / float(fps_i)
                offset = max(0.0, (acc_frames - pair_frames) / float(fps_i))
                acc_next = tmp_dir / f"beats_acc_{uid}_{idx}.mp4"
                scratch.append(acc_next)
                cmd_xfade = [
                    ffmpeg_bin,
                    "-nostdin",
                    "-protocol_whitelist",
                    "file,pipe",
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
                    "-i",
                    str(acc_path),
                    "-i",
                    str(beat_paths[idx]),
                    "-filter_complex",
                    f"[0:v][1:v]xfade=transition={trans_name}:duration={xd:.4f}:offset={offset:.4f},format=yuv420p[v]",
                    "-map",
                    "[v]",
                    "-c:v",
                    "libx264",
                    "-preset",
                    "superfast",
                    "-x264-params",
                    x264_low_rss,
                    "-crf",
                    "19",
                    "-pix_fmt",
                    "yuv420p",
                    "-r",
                    str(fps_i),
                    "-an",
                    str(acc_next),
                ]
                res_x = coordinator.run_worker(cmd_xfade, timeout_sec=120.0)
                if res_x.exit_code != 0 or not acc_next.is_file() or acc_next.stat().st_size <= 0:
                    raise RuntimeError(
                        f"Story beat xfade {idx} failed (exit {res_x.exit_code}): {res_x.stderr.strip()}"
                    )
                for old_p in (acc_path, beat_paths[idx]):
                    try:
                        if old_p.exists():
                            old_p.unlink()
                    except OSError:
                        pass
                acc_path = acc_next
                acc_frames = acc_frames + beat_render_frames[idx] - pair_frames

        safe_out.parent.mkdir(parents=True, exist_ok=True)
        mux_cmd = [
            ffmpeg_bin,
            "-nostdin",
            "-protocol_whitelist",
            "file,pipe",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-threads",
            "1",
            "-filter_threads",
            "1",
            "-i",
            str(acc_path),
            "-i",
            str(safe_audio),
        ]
        _apply_audio_mux(
            mux_cmd,
            exact_dur=exact_dur,
            improve_mode=improve_mode,
            intensity=intensity,
            schedule=schedule,
            effective_ass=effective_ass,
            copy_video_if_bare=True,
            x264_low_rss=x264_low_rss,
            fps_i=fps_i,
            scenes=scenes,
            sfx_plan=sfx_plan,
            location_hint=location_hint,
        )
        mux_cmd.extend(
            [
                "-c:a",
                "aac",
                "-ar",
                "48000",
                "-ac",
                "2",
                "-b:a",
                "128k",
                "-t",
                f"{exact_dur:.4f}",
                "-movflags",
                "+faststart",
                str(safe_out),
            ]
        )
        res_m = coordinator.run_worker(mux_cmd, timeout_sec=120.0)
        if res_m.exit_code != 0 or not safe_out.is_file() or safe_out.stat().st_size <= 0:
            raise RuntimeError(f"Story beat final mux failed (exit {res_m.exit_code}): {res_m.stderr.strip()}")
    finally:
        for fpath in scratch:
            try:
                if fpath.exists():
                    fpath.unlink()
            except OSError:
                pass


def _render_cel_frames_video(
    ffmpeg_bin: str,
    schedule: Sequence[Dict[str, Any]],
    safe_audio: Path,
    safe_out: Path,
    *,
    width: int,
    height: int,
    fps: int,
    exact_dur: float,
    shot_transition_frames: int,
    effective_ass: Optional[Path],
    coordinator: WaveCoordinator,
    tmp_dir: Path,
    improve_mode: str = "auto",
    intensity: str = "brutal",
    scenes: Optional[Sequence[Dict[str, Any]]] = None,
    sfx_plan: Optional[Dict[str, Any]] = None,
    location_hint: str = "",
) -> None:
    """Render stepped cel-frame shots via FFmpeg concat (rostrum-locked), with optional shot-boundary xfade."""
    if not schedule:
        raise ValueError("cel_frames schedule is empty")

    w = int(width)
    h = int(height)
    fps_i = max(1, int(fps))
    total_frames = int(schedule[-1]["end_frame"])
    auto_vfx = str(improve_mode or "auto").strip().lower() != "manual"

    # Partition schedule into ordered shots.
    shots: List[List[Dict[str, Any]]] = []
    for entry in schedule:
        s_idx = int(entry.get("shot_index", 0))
        if not shots or int(shots[-1][0].get("shot_index", 0)) != s_idx:
            shots.append([dict(entry)])
        else:
            shots[-1].append(dict(entry))

    has_shot_xfade = (
        len(shots) > 1
        and int(shot_transition_frames) >= 2
        and any(str(s[0].get("transition_in", "none")) != "none" for s in shots[1:])
    )
    if auto_vfx and len(shots) >= 1:
        has_shot_xfade = len(shots) > 1 and int(shot_transition_frames) >= 2
    use_per_shot_render = len(shots) > 1 and (auto_vfx or has_shot_xfade)
    eff_trans = 0
    if has_shot_xfade:
        min_shot_frames = min(sum(int(e["duration_frames"]) for e in s) for s in shots)
        planned = [
            _transition_frame_count(str(s[0].get("transition_in") or "fade"), fps_i, int(shot_transition_frames))
            for s in shots[1:]
        ]
        max_planned = max(planned) if planned else int(shot_transition_frames)
        base_trans = max_planned if auto_vfx and max_planned > 0 else int(shot_transition_frames)
        eff_trans = min(max(0, int(base_trans)), max(0, min_shot_frames - 1))
        if eff_trans < 2:
            has_shot_xfade = False
            eff_trans = 0

    uid = uuid.uuid4().hex
    scratch: List[Path] = []
    x264_low_rss = (
        f"threads=1:lookahead-threads=1:rc-lookahead=2:ref=1:bframes=0:"
        f"keyint={fps_i}:min-keyint={fps_i}:scenecut=0"
    )
    rostrum_vf = f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1,format=yuv420p"

    def _shot_vf(shot_entries: Sequence[Dict[str, Any]], n_frames: int) -> str:
        base = f"fps={fps_i}:round=near,{rostrum_vf}"
        if not auto_vfx:
            return base
        head = shot_entries[0] if shot_entries else {}
        move = str(head.get("camera_move") or "slow_push_in")
        cam_vf = build_vfx_camera_filter(move, w, h, max(1, int(n_frames)), fps_i, intensity=intensity)
        grade = build_color_grade_filter(
            str(head.get("color_grade_id") or "doc_golden"),
            beat_intensity=str(head.get("beat_intensity") or ""),
            film_grain=bool(head.get("film_grain")),
            vignette=bool(head.get("vignette")),
            impact_flash=bool(head.get("impact_flash")),
        )
        hold = build_hit_stop_filter(int(head.get("hit_stop_frames") or 0), fps_i)
        shot_dur = max(1, int(n_frames)) / float(fps_i)
        parts = [f"fps={fps_i}:round=near", cam_vf]
        if hold:
            parts.append(hold)
            parts.append(f"trim=duration={shot_dur:.4f}")
            parts.append("setpts=PTS-STARTPTS")
        parts.append(grade)
        vf = ",".join(parts)
        if "zoompan" in vf:
            raise RuntimeError("zoompan is forbidden on cel frame sequences")
        return vf

    def _write_shot_concat(entries: Sequence[Dict[str, Any]], txt_path: Path, extra_tail_frames: int) -> None:
        lines: List[str] = []
        for pos, ent in enumerate(entries):
            dur_f = int(ent["duration_frames"])
            if extra_tail_frames > 0 and pos == len(entries) - 1:
                dur_f += extra_tail_frames
            dur_s = dur_f / float(fps_i)
            lines.append(f"file {_escape_concat_path(Path(ent['path']))}")
            lines.append(f"duration {dur_s:.6f}")
        lines.append(f"file {_escape_concat_path(Path(entries[-1]['path']))}")
        txt_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    try:
        if not use_per_shot_render:
            concat_txt = tmp_dir / f"cel_concat_{uid}.txt"
            acc_path = tmp_dir / f"cel_all_{uid}.mp4"
            scratch.extend([concat_txt, acc_path])
            _write_shot_concat(schedule, concat_txt, extra_tail_frames=0)
            cmd_all = [
                ffmpeg_bin,
                "-nostdin",
                "-protocol_whitelist",
                "file,pipe,concat",
                "-y",
                "-hide_banner",
                "-loglevel",
                "error",
                "-threads",
                "1",
                "-filter_threads",
                "1",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(concat_txt),
                "-vf",
                _shot_vf(schedule, total_frames),
                "-frames:v",
                str(total_frames),
                "-c:v",
                "libx264",
                "-preset",
                "superfast",
                "-x264-params",
                x264_low_rss,
                "-crf",
                "19",
                "-pix_fmt",
                "yuv420p",
                "-r",
                str(fps_i),
                "-an",
                str(acc_path),
            ]
            res_all = coordinator.run_worker(cmd_all, timeout_sec=120.0)
            if res_all.exit_code != 0 or not acc_path.is_file() or acc_path.stat().st_size <= 0:
                raise RuntimeError(
                    f"cel_frames concat render failed (exit {res_all.exit_code}): {res_all.stderr.strip()}"
                )
        else:
            shot_paths: List[Path] = []
            shot_render_frames: List[int] = []
            for s_idx, shot_entries in enumerate(shots):
                shot_base_frames = sum(int(e["duration_frames"]) for e in shot_entries)
                next_trans = (
                    str(shots[s_idx + 1][0].get("transition_in", "none"))
                    if s_idx < len(shots) - 1
                    else "none"
                )
                next_frames = _transition_frame_count(next_trans, fps_i, int(shot_transition_frames))
                if not auto_vfx:
                    next_frames = eff_trans if next_trans != "none" else 0
                next_frames = min(next_frames, max(0, shot_base_frames - 1), max(0, eff_trans if not auto_vfx else next_frames))
                overlap_out = next_frames if next_trans != "none" else 0
                n_render = max(1, shot_base_frames + overlap_out)
                concat_txt = tmp_dir / f"cel_shot_{uid}_{s_idx}.txt"
                clip_path = tmp_dir / f"cel_shot_{uid}_{s_idx}.mp4"
                scratch.extend([concat_txt, clip_path])
                _write_shot_concat(shot_entries, concat_txt, extra_tail_frames=overlap_out)
                cmd_shot = [
                    ffmpeg_bin,
                    "-nostdin",
                    "-protocol_whitelist",
                    "file,pipe,concat",
                    "-y",
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-threads",
                    "1",
                    "-filter_threads",
                    "1",
                    "-f",
                    "concat",
                    "-safe",
                    "0",
                    "-i",
                    str(concat_txt),
                    "-vf",
                    _shot_vf(shot_entries, n_render),
                    "-frames:v",
                    str(n_render),
                    "-c:v",
                    "libx264",
                    "-preset",
                    "superfast",
                    "-x264-params",
                    x264_low_rss,
                    "-crf",
                    "19",
                    "-pix_fmt",
                    "yuv420p",
                    "-r",
                    str(fps_i),
                    "-an",
                    str(clip_path),
                ]
                res_s = coordinator.run_worker(cmd_shot, timeout_sec=120.0)
                if res_s.exit_code != 0 or not clip_path.is_file() or clip_path.stat().st_size <= 0:
                    raise RuntimeError(
                        f"cel_frames shot {s_idx} render failed (exit {res_s.exit_code}): {res_s.stderr.strip()}"
                    )
                shot_paths.append(clip_path)
                shot_render_frames.append(n_render)

            acc_path = shot_paths[0]
            acc_frames = shot_render_frames[0]
            for s_idx in range(1, len(shot_paths)):
                trans_name = str(shots[s_idx][0].get("transition_in", "none")).strip()
                acc_next = tmp_dir / f"cel_acc_{uid}_{s_idx}.mp4"
                scratch.append(acc_next)
                if trans_name == "none":
                    list_txt = tmp_dir / f"cel_join_{uid}_{s_idx}.txt"
                    scratch.append(list_txt)
                    list_txt.write_text(
                        f"file {_escape_concat_path(acc_path)}\nfile {_escape_concat_path(shot_paths[s_idx])}\n",
                        encoding="utf-8",
                    )
                    cmd_join = [
                        ffmpeg_bin,
                        "-nostdin",
                        "-protocol_whitelist",
                        "file,pipe,concat",
                        "-y",
                        "-hide_banner",
                        "-loglevel",
                        "error",
                        "-f",
                        "concat",
                        "-safe",
                        "0",
                        "-i",
                        str(list_txt),
                        "-c",
                        "copy",
                        str(acc_next),
                    ]
                    res_j = coordinator.run_worker(cmd_join, timeout_sec=120.0)
                    if res_j.exit_code != 0 or not acc_next.is_file() or acc_next.stat().st_size <= 0:
                        raise RuntimeError(
                            f"cel_frames join {s_idx} failed (exit {res_j.exit_code}): {res_j.stderr.strip()}"
                        )
                    next_frames = acc_frames + shot_render_frames[s_idx]
                else:
                    if trans_name not in _ALLOWED_XFADE_TRANSITIONS:
                        trans_name = "fade"
                    pair_frames = _transition_frame_count(trans_name, fps_i, int(shot_transition_frames))
                    if not auto_vfx:
                        pair_frames = eff_trans
                    pair_frames = min(pair_frames, max(0, shot_render_frames[s_idx] - 1), max(0, acc_frames - 1))
                    if pair_frames < 2:
                        pair_frames = min(eff_trans, max(0, acc_frames - 1), max(0, shot_render_frames[s_idx] - 1))
                    xd = pair_frames / float(fps_i)
                    offset = max(0.0, (acc_frames - pair_frames) / float(fps_i))
                    cmd_xfade = [
                        ffmpeg_bin,
                        "-nostdin",
                        "-protocol_whitelist",
                        "file,pipe",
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
                        "-i",
                        str(acc_path),
                        "-i",
                        str(shot_paths[s_idx]),
                        "-filter_complex",
                        f"[0:v][1:v]xfade=transition={trans_name}:duration={xd:.4f}:offset={offset:.4f},format=yuv420p[v]",
                        "-map",
                        "[v]",
                        "-c:v",
                        "libx264",
                        "-preset",
                        "superfast",
                        "-x264-params",
                        x264_low_rss,
                        "-crf",
                        "19",
                        "-pix_fmt",
                        "yuv420p",
                        "-r",
                        str(fps_i),
                        "-an",
                        str(acc_next),
                    ]
                    res_x = coordinator.run_worker(cmd_xfade, timeout_sec=120.0)
                    if res_x.exit_code != 0 or not acc_next.is_file() or acc_next.stat().st_size <= 0:
                        raise RuntimeError(
                            f"cel_frames xfade {s_idx} failed (exit {res_x.exit_code}): {res_x.stderr.strip()}"
                        )
                    next_frames = acc_frames + shot_render_frames[s_idx] - pair_frames
                for old_p in (acc_path, shot_paths[s_idx]):
                    try:
                        if old_p.exists():
                            old_p.unlink()
                    except OSError:
                        pass
                acc_path = acc_next
                acc_frames = next_frames

        safe_out.parent.mkdir(parents=True, exist_ok=True)
        mux_cmd = [
            ffmpeg_bin,
            "-nostdin",
            "-protocol_whitelist",
            "file,pipe",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-threads",
            "1",
            "-filter_threads",
            "1",
            "-i",
            str(acc_path),
            "-i",
            str(safe_audio),
        ]
        _apply_audio_mux(
            mux_cmd,
            exact_dur=exact_dur,
            improve_mode=improve_mode,
            intensity=intensity,
            schedule=schedule,
            effective_ass=effective_ass,
            copy_video_if_bare=True,
            x264_low_rss=x264_low_rss,
            fps_i=fps_i,
            scenes=scenes,
            sfx_plan=sfx_plan,
            location_hint=location_hint,
        )
        mux_cmd.extend(
            [
                "-frames:v",
                str(total_frames),
                "-c:a",
                "aac",
                "-ar",
                "48000",
                "-ac",
                "2",
                "-b:a",
                "128k",
                "-t",
                f"{exact_dur:.4f}",
                "-movflags",
                "+faststart",
                str(safe_out),
            ]
        )
        res_m = coordinator.run_worker(mux_cmd, timeout_sec=120.0)
        if res_m.exit_code != 0 or not safe_out.is_file() or safe_out.stat().st_size <= 0:
            raise RuntimeError(f"cel_frames final mux failed (exit {res_m.exit_code}): {res_m.stderr.strip()}")
    finally:
        for fpath in scratch:
            try:
                if fpath.exists():
                    fpath.unlink()
            except OSError:
                pass


def derive_speech_intervals(
    audio_path: Path,
    *,
    min_silence_dur: float = 0.20,
) -> Tuple[float, List[Tuple[float, float]]]:
    """Invert silencedetect intervals into active (start, end) speech windows."""
    silences, duration = detect_silence_intervals(Path(audio_path), min_dur=float(min_silence_dur))
    dur = float(duration)
    if dur <= 0.0:
        return (0.0, [])

    if not silences:
        return (dur, [(0.0, round(dur, 4))])

    ordered = sorted(
        (max(0.0, min(dur, float(s))), max(0.0, min(dur, float(e))))
        for s, e in silences
        if float(e) > float(s)
    )

    speech: List[Tuple[float, float]] = []
    cursor = 0.0
    for s_start, s_end in ordered:
        if s_start - cursor >= 0.05:
            speech.append((round(cursor, 4), round(s_start, 4)))
        if s_end > cursor:
            cursor = s_end
    if dur - cursor >= 0.05:
        speech.append((round(cursor, 4), round(dur, 4)))

    return (dur, speech)


def _in_speech(t_sec: float, intervals: Sequence[Tuple[float, float]]) -> bool:
    for start, end in intervals:
        if float(start) <= t_sec < float(end):
            return True
    return False


def build_pose_schedule(
    keyframe_paths: Sequence[Path],
    duration_sec: float,
    fps: int = 24,
    speech_intervals: Optional[Sequence[Tuple[float, float]]] = None,
    *,
    swap_interval_sec: float = 0.22,
) -> List[Dict[str, Any]]:
    """Build exact integer-frame pose swap schedule covering the entire timeline."""
    paths = [str(Path(p)) for p in keyframe_paths]
    if len(paths) < 2:
        raise ValueError("build_pose_schedule requires at least 2 distinct keyframes")
    dur = float(duration_sec)
    if dur <= 0.0:
        raise ValueError("duration_sec must be > 0")
    fps_i = int(fps)
    if fps_i <= 0:
        raise ValueError("fps must be > 0")

    total_frames = max(2, int(round(dur * fps_i)))
    if total_frames == 2:
        return [
            {
                "path": paths[0],
                "start_frame": 0,
                "end_frame": 1,
                "start_sec": 0.0,
                "end_sec": round(1.0 / fps_i, 6),
                "duration_sec": round(1.0 / fps_i, 6),
                "role": "intro",
            },
            {
                "path": paths[-1],
                "start_frame": 1,
                "end_frame": 2,
                "start_sec": round(1.0 / fps_i, 6),
                "end_sec": round(2.0 / fps_i, 6),
                "duration_sec": round(1.0 / fps_i, 6),
                "role": "outro",
            },
        ]

    edge_cap = min(int(round(0.25 * fps_i)), max(1, total_frames // 8))
    intro_frames = edge_cap
    outro_frames = edge_cap
    if intro_frames + outro_frames >= total_frames:
        intro_frames = 1
        outro_frames = 1

    mid_start = intro_frames
    mid_end = total_frames - outro_frames
    middle_pool = paths[1:-1] if len(paths) >= 3 else list(paths)

    swap_frames = max(2, int(round(float(swap_interval_sec) * fps_i)))
    hold_swap_period = max(2, int(round(1.3 * fps_i)))
    hold_blip_frames = min(swap_frames, max(2, hold_swap_period // 4))
    hold_pose = paths[0]
    alt_hold_pool = [p for p in paths if p != hold_pose] or [paths[-1]]

    frame_paths: List[str] = [""] * total_frames
    frame_roles: List[str] = [""] * total_frames

    for f in range(intro_frames):
        frame_paths[f] = paths[0]
        frame_roles[f] = "intro"

    speak_run = 0
    speak_idx = 0
    hold_run = 0
    hold_alt_idx = 0
    use_all_speech = speech_intervals is None
    active_intervals: Sequence[Tuple[float, float]] = speech_intervals or ()

    for f in range(mid_start, mid_end):
        t_mid = (f + 0.5) / float(fps_i)
        is_speaking = True if use_all_speech else _in_speech(t_mid, active_intervals)
        if is_speaking:
            if speak_run > 0 and speak_run % swap_frames == 0:
                speak_idx = (speak_idx + 1) % len(middle_pool)
            chosen = middle_pool[speak_idx]
            if len(middle_pool) > 1 and f > 0 and chosen == frame_paths[f - 1] and speak_run % swap_frames == 0:
                speak_idx = (speak_idx + 1) % len(middle_pool)
                chosen = middle_pool[speak_idx]
            frame_paths[f] = chosen
            frame_roles[f] = "speak"
            speak_run += 1
            hold_run = 0
        else:
            phase = hold_run % hold_swap_period
            if hold_run >= hold_swap_period and phase < hold_blip_frames:
                if phase == 0:
                    hold_alt_idx = (hold_alt_idx + 1) % len(alt_hold_pool)
                frame_paths[f] = alt_hold_pool[hold_alt_idx]
                frame_roles[f] = "hold"
            else:
                frame_paths[f] = hold_pose
                frame_roles[f] = "hold"
            hold_run += 1
            speak_run = 0

    for f in range(mid_end, total_frames):
        frame_paths[f] = paths[-1]
        frame_roles[f] = "outro"

    # Merge adjacent frames with the same path so every boundary is a real pose swap.
    schedule: List[Dict[str, Any]] = []
    run_start = 0
    for f in range(1, total_frames + 1):
        if f == total_frames or frame_paths[f] != frame_paths[run_start]:
            start_s = run_start / float(fps_i)
            end_s = f / float(fps_i)
            schedule.append(
                {
                    "path": frame_paths[run_start],
                    "start_frame": run_start,
                    "end_frame": f,
                    "start_sec": round(start_s, 6),
                    "end_sec": round(end_s, 6),
                    "duration_sec": round(end_s - start_s, 6),
                    "role": "outro" if f == total_frames else frame_roles[run_start],
                }
            )
            run_start = f

    return schedule


def write_simple_ass(
    subtitles: Sequence[Dict[str, Any]],
    out_path: Path,
    width: int,
    height: int,
) -> Path:
    """Write a UTF-8 ASS v4+ subtitle file tuned for portrait or landscape safe zones."""
    w = int(width)
    h = int(height)
    if w <= 0 or h <= 0:
        raise ValueError("Subtitle canvas width and height must be > 0")

    portrait = h > w
    if portrait:
        margin_v = int(0.14 * h)
        margin_l = int(0.08 * w)
        margin_r = int(0.15 * w)
        fontsize = max(24, int(h * 0.038))
    else:
        margin_v = int(0.08 * h)
        margin_l = int(0.06 * w)
        margin_r = int(0.06 * w)
        fontsize = max(22, int(h * 0.055))

    header = (
        "[Script Info]\n"
        "ScriptType: v4.00+\n"
        f"PlayResX: {w}\n"
        f"PlayResY: {h}\n"
        "ScaledBorderAndShadow: yes\n"
        "\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, "
        "Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
        f"Style: Default,DejaVu Sans,{fontsize},&H00FFFFFF,&H0000FFFF,&H00000000,&H80000000,"
        f"-1,0,0,0,100,100,0,0,1,3,1,2,{margin_l},{margin_r},{margin_v},1\n"
        "\n"
        "[Events]\n"
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )

    events: List[str] = []
    for idx, entry in enumerate(subtitles):
        if not isinstance(entry, dict):
            raise ValueError(f"Subtitle entry {idx} must be a dict")
        start = float(entry.get("start", -1.0))
        end = float(entry.get("end", -1.0))
        text = entry.get("text")
        if start < 0.0 or end <= start:
            raise ValueError(f"Subtitle entry {idx} has invalid timing ({start}, {end})")
        if not isinstance(text, str) or not text.strip():
            raise ValueError(f"Subtitle entry {idx} has empty text")
        escaped = _escape_ass_text(text.strip())
        events.append(
            f"Dialogue: 0,{_format_ass_time(start)},{_format_ass_time(end)},Default,,0,0,0,,{{\\fad(80,80)}}{escaped}"
        )

    dest = Path(out_path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(header + "\n".join(events) + ("\n" if events else ""), encoding="utf-8")
    return dest


def _extract_gray_frame_raw(
    ffmpeg_bin: str,
    mp4_path: Path,
    time_sec: float,
    raw_out: Path,
    coordinator: WaveCoordinator,
    size: int = _THUMB_SIZE,
) -> Optional[bytes]:
    cmd = [
        ffmpeg_bin,
        "-nostdin",
        "-protocol_whitelist",
        "file,pipe",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-threads",
        "1",
        "-i",
        str(mp4_path),
        "-ss",
        f"{max(0.0, float(time_sec)):.4f}",
        "-frames:v",
        "1",
        "-vf",
        f"scale={size}:{size},format=gray",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "gray",
        str(raw_out),
    ]
    res = coordinator.run_worker(cmd, timeout_sec=30.0)
    if res.exit_code != 0 or not raw_out.is_file() or raw_out.stat().st_size == 0:
        return None
    return raw_out.read_bytes()


def verify_pose_motion(
    mp4_path: Path,
    schedule: Sequence[Dict[str, Any]],
    fps: int = 24,
    *,
    min_mean_abs_diff: float = 1.5,
    animation_mode: str = "lip_sync_cel",
    duration_sec: Optional[float] = None,
    transition_frames: int = 0,
    coordinator: Optional[WaveCoordinator] = None,
    tmp_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Verify rendered MP4 exhibits real frame deltas across scheduled swaps without pathological strobing."""
    safe_mp4 = assert_safe_media_path(Path(mp4_path))
    work_tmp = _resolve_tmp_dir(tmp_dir=tmp_dir)
    coord = coordinator if coordinator is not None else _make_coordinator(work_tmp.parent)
    ffmpeg_bin = _ffmpeg_bin()
    fps_f = float(max(1, int(fps)))

    candidates: List[float] = []
    num_swaps = 0
    for idx in range(len(schedule) - 1):
        curr = schedule[idx]
        nxt = schedule[idx + 1]
        if str(curr.get("path")) != str(nxt.get("path")):
            num_swaps += 1
            t_swap = float(nxt.get("start_sec", 0.0))
            if t_swap >= 1.5 / fps_f:
                candidates.append(t_swap)

    eff_dur = (
        float(duration_sec)
        if duration_sec is not None
        else (float(schedule[-1].get("end_sec", 0.0)) if schedule else 0.0)
    )
    cut_rate_per_sec = round(float(num_swaps) / eff_dur, 4) if eff_dur > 0.0 else 0.0
    strobe_warning: Optional[str] = None
    errors: List[str] = []
    strobe_fail = False
    if animation_mode == "story_beats":
        if cut_rate_per_sec > MAX_STORY_CUT_RATE_PER_SEC:
            strobe_warning = (
                f"cut_rate={cut_rate_per_sec:.2f} cut/s exceeds "
                f"MAX_STORY_CUT_RATE_PER_SEC={MAX_STORY_CUT_RATE_PER_SEC:.2f} cut/s"
            )
        if cut_rate_per_sec > 2.0:
            strobe_fail = True
            errors.append(
                f"Strobe cut rate detected: {cut_rate_per_sec:.2f} cut/s (> 2.0 cut/s) in story_beats mode"
            )
    elif animation_mode == "cel_frames":
        from studio.anti_rewind import validate_cel_schedule

        gate = validate_cel_schedule(schedule, enforce_min_hold=True)
        if not gate.get("ok"):
            strobe_fail = True
            first = (gate.get("issues") or [{}])[0]
            strobe_warning = str(first.get("message") or "MOTION-01/MOTION-02 cel sequence failed")
            if "ping-pong" not in strobe_warning.lower() and "rewind" not in strobe_warning.lower():
                strobe_warning = f"ping-pong/anti-rewind: {strobe_warning}"
            errors.append(strobe_warning)
            for item in (gate.get("issues") or [])[1:]:
                errors.append(str(item.get("message") or item))

    chosen: List[float] = []
    if len(candidates) <= 3:
        chosen = list(candidates)
    else:
        n = len(candidates)
        chosen = [candidates[0], candidates[n // 2], candidates[n - 1]]

    scratch: List[Path] = []
    swap_checks: List[Dict[str, Any]] = []
    max_diff = 0.0

    if not chosen:
        errors.append("No eligible pose swap boundaries found in schedule")
        return {
            "ok": False,
            "swap_checks": [],
            "max_swap_diff": 0.0,
            "cut_rate_per_sec": cut_rate_per_sec,
            "strobe_warning": strobe_warning,
            "errors": errors,
        }

    trans_sec = max(0.0, float(transition_frames) / fps_f)
    try:
        for i, t_swap in enumerate(chosen):
            uid = uuid.uuid4().hex
            raw_a = work_tmp / f"pose_chk_{uid}_a.gray"
            raw_b = work_tmp / f"pose_chk_{uid}_b.gray"
            scratch.extend([raw_a, raw_b])
            if animation_mode == "story_beats":
                t_before = max(0.0, t_swap - 0.15)
                t_after = t_swap + max(0.35, trans_sec + 0.15)
                if eff_dur > 0.0:
                    t_after = min(t_after, max(t_swap + 0.05, eff_dur - 1.0 / fps_f))
            else:
                t_before = max(0.0, t_swap - 1.0 / fps_f)
                t_after = t_swap + 1.0 / fps_f
            bytes_a = _extract_gray_frame_raw(ffmpeg_bin, safe_mp4, t_before, raw_a, coord)
            bytes_b = _extract_gray_frame_raw(ffmpeg_bin, safe_mp4, t_after, raw_b, coord)
            if bytes_a is None or bytes_b is None:
                errors.append(f"Failed to extract frames around swap boundary {i} ({t_swap:.3f}s)")
                continue
            diff = round(_mean_abs_diff_bytes(bytes_a, bytes_b), 4)
            if diff > max_diff:
                max_diff = diff
            swap_checks.append(
                {
                    "swap_sec": round(t_swap, 4),
                    "before_sec": round(t_before, 4),
                    "after_sec": round(t_after, 4),
                    "mean_abs_diff": diff,
                }
            )
    finally:
        for fpath in scratch:
            try:
                if fpath.exists():
                    fpath.unlink()
            except OSError:
                pass

    ok = len(swap_checks) > 0 and max_diff >= float(min_mean_abs_diff) and not strobe_fail
    if not ok and not errors:
        errors.append(
            f"Pose motion check failed: max_swap_diff={max_diff:.4f} < {float(min_mean_abs_diff):.4f}"
        )
    return {
        "ok": ok,
        "swap_checks": swap_checks,
        "max_swap_diff": round(max_diff, 4),
        "cut_rate_per_sec": cut_rate_per_sec,
        "strobe_warning": strobe_warning,
        "errors": errors,
    }


def build_keyframe_contact_sheet(
    paths: Sequence[Path],
    out_path: Path,
    *,
    coordinator: Optional[WaveCoordinator] = None,
    tmp_dir: Optional[Path] = None,
) -> Path:
    """Build a grid JPEG contact sheet from source keyframes via FFmpeg concat + tile."""
    if not paths:
        raise ValueError("build_keyframe_contact_sheet requires at least 1 keyframe path")
    safe_paths = [assert_safe_media_path(Path(p)) for p in paths]
    dest = Path(out_path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    work_tmp = _resolve_tmp_dir(tmp_dir=tmp_dir)
    coord = coordinator if coordinator is not None else _make_coordinator(work_tmp.parent)
    ffmpeg_bin = _ffmpeg_bin()

    n = len(safe_paths)
    cols = min(4, max(2, int(math.ceil(math.sqrt(float(n))))))
    rows = int(math.ceil(float(n) / float(cols)))

    concat_path = work_tmp / f"kf_sheet_{uuid.uuid4().hex}.txt"
    try:
        lines: List[str] = []
        for p in safe_paths:
            lines.append(f"file {_escape_concat_path(p)}")
            lines.append("duration 1.0")
        lines.append(f"file {_escape_concat_path(safe_paths[-1])}")
        concat_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

        clean_cmd = [
            ffmpeg_bin,
            "-nostdin",
            "-protocol_whitelist",
            "file,pipe,concat",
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
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_path),
            "-vf",
            f"scale=360:360:force_original_aspect_ratio=decrease,pad=360:360:(ow-iw)/2:(oh-ih)/2,tile={cols}x{rows}",
            "-frames:v",
            "1",
            "-q:v",
            "3",
            str(dest),
        ]
        res = coord.run_worker(clean_cmd, timeout_sec=60.0)
        if res.exit_code != 0 or not dest.is_file() or dest.stat().st_size <= 0:
            raise RuntimeError(f"Keyframe contact sheet failed (exit {res.exit_code}): {res.stderr.strip()}")
        return dest
    finally:
        try:
            if concat_path.exists():
                concat_path.unlink()
        except OSError:
            pass


def render_frame_sequence(
    keyframes: Sequence[Path],
    audio_path: Path,
    out_path: Path,
    *,
    duration_sec: Optional[float] = None,
    fps: int = DEFAULT_FPS,
    width: int = 720,
    height: int = 1280,
    subtitles: Optional[Sequence[Dict[str, Any]]] = None,
    ass_path: Optional[Path] = None,
    contact_sheet_path: Optional[Path] = None,
    crossfade_frames: int = 6,
    swap_interval_sec: float = 0.22,
    cadence: Optional[str] = None,
    animation_mode: str = "auto",
    shot_counts: Optional[Sequence[int]] = None,
    cel_preset: str = DEFAULT_CEL_PRESET,
    strict_frame_target: bool = False,
    data_dir: Optional[Path] = None,
    min_audio_max_volume_db: float = -30.0,
    improve_mode: str = "auto",
    cinematic_intensity: str = "brutal",
    episode: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Render an audio-synced MP4 from distinct keyframes via story_beats, lip_sync_cel, or cel_frames."""
    resolved_data = _resolve_data_dir(data_dir)
    tmp_dir = _resolve_tmp_dir(data_dir=resolved_data)
    coordinator = _make_coordinator(resolved_data)
    errors: List[str] = []
    scratch: List[Path] = []
    fps_i = int(fps)
    fps_warning = fps_warning_for(fps_i)
    resolved_swap_interval = float(swap_interval_sec)
    resolved_mode = str(animation_mode).strip()
    eff_crossfade = max(0, int(crossfade_frames))

    def _fail(
        msg: str,
        *,
        distinct_count: int = 0,
        rec_range: Tuple[int, int] = (0, 0),
        tier_warning: Optional[str] = None,
        input_db: Optional[float] = None,
        qa_report: Optional[Dict[str, Any]] = None,
        pose_motion: Optional[Dict[str, Any]] = None,
        target_dur: float = 0.0,
        total_frames: int = 0,
        cs_out: Optional[str] = None,
        cut_rate: float = 0.0,
        strobe_warn: Optional[str] = None,
        sched: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        err_list = list(errors)
        if msg and msg not in err_list:
            err_list.append(msg)
        return {
            "ok": False,
            "out_path": str(out_path),
            "width": int(width),
            "height": int(height),
            "fps": fps_i,
            "fps_warning": fps_warning,
            "animation_mode": resolved_mode,
            "crossfade_frames": eff_crossfade,
            "cadence_swap_interval_sec": resolved_swap_interval,
            "cut_rate_per_sec": cut_rate,
            "strobe_warning": strobe_warn,
            "schedule": sched or [],
            "duration_sec": round(target_dur, 4),
            "total_frames": int(total_frames),
            "distinct_keyframes": int(distinct_count),
            "recommended_range": [rec_range[0], rec_range[1]],
            "tier_warning": tier_warning,
            "input_max_volume_db": input_db,
            "qa_report": qa_report,
            "pose_motion": pose_motion,
            "contact_sheet_path": cs_out,
            "errors": err_list,
        }

    if resolved_mode not in ANIMATION_MODES:
        return _fail(
            f"Invalid animation_mode {animation_mode!r}; valid modes: {', '.join(ANIMATION_MODES)}"
        )

    try:
        resolved_swap_interval = resolve_cadence_swap_interval(
            cadence=cadence,
            swap_interval_sec=swap_interval_sec,
        )
    except ValueError as exc:
        return _fail(str(exc))

    try:
        safe_audio = assert_safe_media_path(Path(audio_path))
        safe_out = assert_safe_media_path(Path(out_path))
    except (ValueError, PermissionError) as exc:
        return _fail(str(exc))

    if not safe_audio.is_file() or safe_audio.stat().st_size <= 0:
        return _fail(f"Audio file missing or empty: {safe_audio}")

    input_db = probe_input_max_volume_db(safe_audio)
    if input_db is None or input_db <= float(min_audio_max_volume_db):
        return _fail(
            f"Input audio is silent or unreadable (max_volume_db={input_db}, min={min_audio_max_volume_db})",
            input_db=input_db,
        )

    try:
        distinct_paths = measure_distinct_keyframes(keyframes)
    except (ValueError, PermissionError, OSError) as exc:
        return _fail(f"Keyframe validation failed: {exc}", input_db=input_db)

    if len(distinct_paths) < 2:
        return _fail(
            f"Need at least 2 distinct keyframes, got {len(distinct_paths)}",
            distinct_count=len(distinct_paths),
            input_db=input_db,
        )

    if resolved_mode == "auto":
        resolved_mode = classify_keyframe_motion(distinct_paths)

    try:
        probed_dur, speech_intervals = derive_speech_intervals(safe_audio)
    except (RuntimeError, ValueError, OSError) as exc:
        return _fail(f"Speech interval detection failed: {exc}", distinct_count=len(distinct_paths), input_db=input_db)

    target_dur = float(duration_sec) if duration_sec is not None else float(probed_dur)
    if target_dur <= 0.0:
        return _fail(
            f"Invalid target duration: {target_dur}",
            distinct_count=len(distinct_paths),
            input_db=input_db,
        )

    rec_min, rec_max = recommended_keyframe_count(target_dur)
    tier_warning: Optional[str] = None
    cel_shot_count: Optional[int] = None
    directed_episode: Optional[Dict[str, Any]] = dict(episode) if isinstance(episode, dict) else None
    directing_mode = resolve_directing_mode(directed_episode, improve_mode)
    if directing_mode != "manual":
        n_shots = 0
        if shot_counts is not None:
            n_shots = len(list(shot_counts))
        elif resolved_mode == "cel_frames":
            n_shots = max(1, (len(distinct_paths) + 3) // 4)
        if directed_episode is None and resolved_mode == "cel_frames" and n_shots >= 4:
            return _fail(
                "CAM-03: auto cel_frames render with 4+ shots requires a directed episode "
                "with shot grammar, VFX plan, and SFX plan",
                distinct_count=len(distinct_paths),
                rec_range=(rec_min, rec_max),
                input_db=input_db,
                target_dur=target_dur,
            )
        if directed_episode is None and n_shots > 0:
            directed_episode = synthetic_episode_from_shots(
                n_shots,
                improve_mode="auto",
                intensity=str(cinematic_intensity or "brutal"),
            )
        if directed_episode is not None:
            try:
                directed_episode = prepare_directed_episode(
                    directed_episode,
                    improve_mode="auto",
                    intensity=str(cinematic_intensity or "brutal"),
                )
            except ValueError as exc:
                return _fail(
                    str(exc),
                    distinct_count=len(distinct_paths),
                    rec_range=(rec_min, rec_max),
                    input_db=input_db,
                    target_dur=target_dur,
                )
            improve_mode = "auto"
    if resolved_mode == "cel_frames":
        if cel_preset not in CEL_FRAME_PRESETS:
            valid = ", ".join(CEL_FRAME_PRESETS.keys())
            return _fail(
                f"Unknown cel_preset {cel_preset!r}; valid presets: {valid}",
                distinct_count=len(distinct_paths),
                rec_range=(rec_min, rec_max),
                input_db=input_db,
                target_dur=target_dur,
            )
        preset_cfg = CEL_FRAME_PRESETS[cel_preset]
        if shot_counts is not None:
            target_min = int(preset_cfg["frames_per_shot"]) * max(1, len(shot_counts))
        else:
            target_min = max(4, int(round(target_dur * (fps_i / float(preset_cfg["hold_frames"])) * 0.5)))
        if len(distinct_paths) < target_min:
            msg = (
                f"cel_frames preset {cel_preset!r} expects at least {target_min} distinct keyframes "
                f"for {target_dur:.2f}s @ {fps_i}fps, got {len(distinct_paths)}"
            )
            if strict_frame_target:
                raise ValueError(msg)
            tier_warning = msg
    elif len(distinct_paths) < rec_min:
        tier_warning = (
            f"Provided {len(distinct_paths)} distinct keyframes for {target_dur:.2f}s video; "
            f"recommended range is {rec_min}-{rec_max}."
        )

    try:
        if resolved_mode == "story_beats":
            schedule = build_story_beat_schedule(
                distinct_paths,
                target_dur,
                fps=fps_i,
                subtitles=subtitles,
                transition_frames=eff_crossfade,
                improve_mode=str(improve_mode or "auto"),
            )
            if str(improve_mode or "auto").strip().lower() == "auto":
                schedule = apply_comfort_pacing(schedule, improve_mode="auto")
                schedule = plan_beat_vfx(
                    schedule,
                    improve_mode="auto",
                    intensity=str(cinematic_intensity or "brutal"),
                )
        elif resolved_mode == "cel_frames":
            est_total_frames = max(len(distinct_paths), int(round(target_dur * fps_i)))
            shot_weights = None
            src_for_weights = directed_episode if isinstance(directed_episode, dict) else episode
            if isinstance(src_for_weights, dict):
                ep_scenes_w = [sc for sc in (src_for_weights.get("scenes") or []) if isinstance(sc, dict)]
                if shot_counts is not None and len(ep_scenes_w) == len(list(shot_counts)):
                    shot_weights = [max(0.85, float(sc.get("duration_sec") or 2.0)) for sc in ep_scenes_w]
            schedule = build_cel_frame_schedule(
                distinct_paths,
                est_total_frames,
                fps=fps_i,
                shot_counts=shot_counts,
                shot_transition_frames=eff_crossfade,
                cel_preset=cel_preset,
                shot_weights=shot_weights,
            )
            cel_shot_count = len({int(s["shot_index"]) for s in schedule})
            if str(improve_mode or "auto").strip().lower() != "manual":
                shot_beats: List[Dict[str, Any]] = []
                shot_ids = sorted({int(s["shot_index"]) for s in schedule})
                ep_scenes = []
                src_ep = directed_episode if isinstance(directed_episode, dict) else episode
                if isinstance(src_ep, dict):
                    ep_scenes = [sc for sc in (src_ep.get("scenes") or []) if isinstance(sc, dict)]
                for shot_idx in shot_ids:
                    cam = {}
                    if shot_idx < len(ep_scenes) and isinstance(ep_scenes[shot_idx].get("camera"), dict):
                        cam = ep_scenes[shot_idx]["camera"]
                    scene = ep_scenes[shot_idx] if shot_idx < len(ep_scenes) else {}
                    shot_beats.append(
                        {
                            "role": "intro" if shot_idx == 0 else ("outro" if shot_idx == shot_ids[-1] else "beat"),
                            "beat_intensity": str(cam.get("beat_intensity") or ""),
                            "camera_move": str(cam.get("motion") or ""),
                            "narration": str(scene.get("narration") or ""),
                            "visual_prompt": str(scene.get("visual_prompt") or ""),
                            "process_phase": str(cam.get("process_phase") or ""),
                            "shot_size": str(cam.get("shot_size") or ""),
                            "duration_sec": float(scene.get("duration_sec") or 0.0),
                            "camera": cam,
                        }
                    )
                planned_vfx = plan_beat_vfx(
                    shot_beats,
                    improve_mode="auto",
                    intensity=str(cinematic_intensity or "brutal"),
                    style_preset=str((directed_episode or {}).get("style_preset") or "") if isinstance(directed_episode, dict) else "",
                )
                vfx_by_shot = {shot_ids[i]: planned_vfx[i] for i in range(min(len(shot_ids), len(planned_vfx)))}
                annotated: List[Dict[str, Any]] = []
                for entry in schedule:
                    item = dict(entry)
                    beat = vfx_by_shot.get(int(item.get("shot_index", 0))) or {}
                    if int(item.get("frame_in_shot", 0)) == 0 and beat:
                        if beat.get("transition_in"):
                            item["transition_in"] = beat.get("transition_in")
                        if beat.get("transition_dur_sec") not in (None, ""):
                            item["transition_dur_sec"] = beat.get("transition_dur_sec")
                    for key in (
                        "camera_move",
                        "color_grade_id",
                        "hit_stop_frames",
                        "impact_flash",
                        "film_grain",
                        "vignette",
                        "beat_intensity",
                        "transition_dur_sec",
                    ):
                        if beat.get(key) not in (None, ""):
                            item[key] = beat.get(key)
                    annotated.append(item)
                schedule = annotated
        else:
            schedule = build_pose_schedule(
                distinct_paths,
                target_dur,
                fps=fps_i,
                speech_intervals=speech_intervals if speech_intervals else None,
                swap_interval_sec=resolved_swap_interval,
            )
    except ValueError as exc:
        return _fail(
            str(exc),
            distinct_count=len(distinct_paths),
            rec_range=(rec_min, rec_max),
            tier_warning=tier_warning,
            input_db=input_db,
            target_dur=target_dur,
        )

    total_frames = int(schedule[-1]["end_frame"]) if schedule else 0
    exact_dur = total_frames / float(fps_i) if total_frames > 0 else target_dur

    uid = uuid.uuid4().hex
    effective_ass: Optional[Path] = None
    cs_out_str: Optional[str] = None

    try:
        if ass_path is not None:
            effective_ass = assert_safe_media_path(Path(ass_path))
        elif subtitles:
            effective_ass = tmp_dir / f"frameseq_{uid}.ass"
            write_simple_ass(subtitles, effective_ass, width=int(width), height=int(height))
            scratch.append(effective_ass)

        w = int(width)
        h = int(height)
        safe_out.parent.mkdir(parents=True, exist_ok=True)
        ffmpeg_bin = _ffmpeg_bin()

        if resolved_mode == "story_beats":
            _render_story_beats_video(
                ffmpeg_bin,
                schedule,
                safe_audio,
                safe_out,
                width=w,
                height=h,
                fps=fps_i,
                exact_dur=exact_dur,
                transition_frames=eff_crossfade,
                effective_ass=effective_ass,
                coordinator=coordinator,
                tmp_dir=tmp_dir,
                improve_mode=str(improve_mode or "auto"),
                intensity=str(cinematic_intensity or "brutal"),
                scenes=(directed_episode or {}).get("scenes") if isinstance(directed_episode, dict) else None,
                sfx_plan=(directed_episode or {}).get("sfx_plan") if isinstance(directed_episode, dict) else None,
                location_hint=str((directed_episode or {}).get("location") or "") if isinstance(directed_episode, dict) else "",
            )
        elif resolved_mode == "cel_frames":
            _render_cel_frames_video(
                ffmpeg_bin,
                schedule,
                safe_audio,
                safe_out,
                width=w,
                height=h,
                fps=fps_i,
                exact_dur=exact_dur,
                shot_transition_frames=eff_crossfade,
                effective_ass=effective_ass,
                coordinator=coordinator,
                tmp_dir=tmp_dir,
                improve_mode=str(improve_mode or "auto"),
                intensity=str(cinematic_intensity or "brutal"),
                scenes=(directed_episode or {}).get("scenes") if isinstance(directed_episode, dict) else None,
                sfx_plan=(directed_episode or {}).get("sfx_plan") if isinstance(directed_episode, dict) else None,
                location_hint=str((directed_episode or {}).get("location") or "") if isinstance(directed_episode, dict) else "",
            )
        else:
            concat_file = tmp_dir / f"frameseq_{uid}.txt"
            scratch.append(concat_file)
            lines: List[str] = []
            for entry in schedule:
                lines.append(f"file {_escape_concat_path(Path(entry['path']))}")
                lines.append(f"duration {float(entry['duration_sec']):.6f}")
            lines.append(f"file {_escape_concat_path(Path(schedule[-1]['path']))}")
            concat_file.write_text("\n".join(lines) + "\n", encoding="utf-8")

            vf_parts: List[str] = [
                f"fps={fps_i}:round=near",
                f"scale={w}:{h}:force_original_aspect_ratio=increase",
                f"crop={w}:{h}",
                "setsar=1",
                (
                    f"scale=w='trunc({w}*(1+0.05*min(t/{exact_dur:.4f},1))/2)*2':"
                    f"h='trunc({h}*(1+0.05*min(t/{exact_dur:.4f},1))/2)*2':"
                    "eval=frame:flags=fast_bilinear"
                ),
                f"crop={w}:{h}",
                "setsar=1",
            ]
            if effective_ass is not None:
                vf_parts.append(f"ass='{_escape_ass_filter_path(effective_ass)}'")
            vf_chain = ",".join(vf_parts)

            cmd = [
                ffmpeg_bin,
                "-nostdin",
                "-protocol_whitelist",
                "file,pipe,concat",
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
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(concat_file),
                "-i",
                str(safe_audio),
            ]
            if str(improve_mode or "auto").strip().lower() == "auto":
                grade = build_color_grade_filter("doc_golden", film_grain=True)
                vf_chain = f"{vf_chain},{grade}"
            _apply_audio_mux(
                cmd,
                exact_dur=exact_dur,
                improve_mode=str(improve_mode or "auto"),
                intensity=str(cinematic_intensity or "brutal"),
                schedule=schedule,
                effective_ass=None,
                video_vf=vf_chain,
                copy_video_if_bare=False,
                fps_i=fps_i,
                scenes=(directed_episode or {}).get("scenes") if isinstance(directed_episode, dict) else None,
                sfx_plan=(directed_episode or {}).get("sfx_plan") if isinstance(directed_episode, dict) else None,
                location_hint=str((directed_episode or {}).get("location") or "") if isinstance(directed_episode, dict) else "",
            )
            cmd.extend(
                [
                "-c:a",
                "aac",
                "-ar",
                "48000",
                "-ac",
                "2",
                "-b:a",
                "128k",
                "-t",
                f"{exact_dur:.4f}",
                "-movflags",
                "+faststart",
                str(safe_out),
                ]
            )
            render_res = coordinator.run_worker(cmd, timeout_sec=120.0)
            if render_res.exit_code != 0 or not safe_out.is_file() or safe_out.stat().st_size <= 0:
                return _fail(
                    f"FFmpeg render failed (exit {render_res.exit_code}): {render_res.stderr.strip()}",
                    distinct_count=len(distinct_paths),
                    rec_range=(rec_min, rec_max),
                    tier_warning=tier_warning,
                    input_db=input_db,
                    target_dur=exact_dur,
                    total_frames=total_frames,
                    sched=schedule,
                )

        if contact_sheet_path is not None:
            cs_path = build_keyframe_contact_sheet(
                distinct_paths,
                Path(contact_sheet_path),
                coordinator=coordinator,
                tmp_dir=tmp_dir,
            )
            cs_out_str = str(cs_path)

        qa_obj = verify_rendered_video(
            safe_out,
            expected_width=w,
            expected_height=h,
            expected_fps=fps_i,
            audio_mode="tts",
            require_audio=True,
        )
        qa_dict = qa_obj.to_dict() if hasattr(qa_obj, "to_dict") else dict(qa_obj)
        pose_motion = verify_pose_motion(
            safe_out,
            schedule,
            fps=fps_i,
            animation_mode=resolved_mode,
            duration_sec=exact_dur,
            transition_frames=(eff_crossfade if resolved_mode == "story_beats" else 0),
            coordinator=coordinator,
            tmp_dir=tmp_dir,
        )

        if not bool(qa_dict.get("ok")):
            errors.extend([str(e) for e in (qa_dict.get("errors") or ["media_qa_failed"])])
        if not bool(pose_motion.get("ok")):
            errors.extend([str(e) for e in (pose_motion.get("errors") or ["pose_motion_failed"])])

        ok = bool(qa_dict.get("ok")) and bool(pose_motion.get("ok"))
        result: Dict[str, Any] = {
            "ok": ok,
            "out_path": str(safe_out),
            "width": w,
            "height": h,
            "fps": fps_i,
            "fps_warning": fps_warning,
            "animation_mode": resolved_mode,
            "crossfade_frames": eff_crossfade,
            "cadence_swap_interval_sec": resolved_swap_interval,
            "cut_rate_per_sec": pose_motion.get("cut_rate_per_sec", 0.0),
            "strobe_warning": pose_motion.get("strobe_warning"),
            "schedule": schedule,
            "duration_sec": round(exact_dur, 4),
            "total_frames": total_frames,
            "distinct_keyframes": len(distinct_paths),
            "recommended_range": [rec_min, rec_max],
            "tier_warning": tier_warning,
            "input_max_volume_db": input_db,
            "qa_report": qa_dict,
            "pose_motion": pose_motion,
            "contact_sheet_path": cs_out_str,
            "errors": errors,
        }
        if resolved_mode == "cel_frames":
            result["cel_preset"] = cel_preset
            result["shot_count"] = cel_shot_count if cel_shot_count is not None else 0
        return result
    except Exception as exc:
        return _fail(
            f"render_frame_sequence error: {exc}",
            distinct_count=len(distinct_paths),
            rec_range=(rec_min, rec_max),
            tier_warning=tier_warning,
            input_db=input_db,
            target_dur=exact_dur,
            total_frames=total_frames,
            cs_out=cs_out_str,
            sched=schedule,
        )
    finally:
        for fpath in scratch:
            try:
                if fpath.exists():
                    fpath.unlink()
            except OSError:
                pass
