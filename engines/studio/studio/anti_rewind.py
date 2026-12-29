"""Fail-closed MOTION-01 / MOTION-02 anti-rewind and anti-ping-pong gates."""
import hashlib
import json
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

MOTION_01 = "MOTION-01"
MOTION_02 = "MOTION-02"
MIN_HOLD_SEC = 0.55
STROBE_HOLD_SEC = 0.45
SAMPLE_FPS = 5.0
HASH_MATCH_MAX = 8
HASH_DIFF_MIN = 4
ROLE_ORDER = {
    "prep": 0,
    "anticipation": 0,
    "hold_setup": 0,
    "action": 1,
    "motion_in": 1,
    "motion_start": 1,
    "peak": 2,
    "peak_action": 2,
    "settle": 3,
    "follow_through": 3,
    "recoil": 3,
}


def _issue(code: str, message: str, **extra: Any) -> Dict[str, Any]:
    out = {"code": code, "message": message}
    out.update(extra)
    return out


def _pose_id(item: Any) -> str:
    if isinstance(item, dict):
        for key in ("id", "pose", "pose_id", "cel", "path", "name"):
            val = item.get(key)
            if val not in (None, ""):
                return str(val)
        return ""
    return str(item)


def _hold_sec(item: Any, default: float = 0.0) -> float:
    if not isinstance(item, dict):
        return float(default)
    for key in ("hold_sec", "duration_sec", "hold", "duration"):
        if item.get(key) is not None:
            try:
                return float(item[key])
            except (TypeError, ValueError):
                return float(default)
    start = item.get("start_sec", item.get("start"))
    end = item.get("end_sec", item.get("end"))
    if start is not None and end is not None:
        try:
            return max(0.0, float(end) - float(start))
        except (TypeError, ValueError):
            return float(default)
    return float(default)


def _role(item: Any) -> str:
    if isinstance(item, dict):
        return str(item.get("role") or item.get("phase") or "").strip().lower()
    return ""


def _allow_cyclic(shot: Any) -> bool:
    if isinstance(shot, dict):
        return bool(shot.get("allow_cyclic"))
    return False


def _normalize_shots(sequence: Any) -> List[Dict[str, Any]]:
    if sequence is None:
        return []
    if isinstance(sequence, dict):
        if sequence.get("shots"):
            return [dict(s) if isinstance(s, dict) else {"poses": s} for s in sequence["shots"]]
        if sequence.get("poses") or sequence.get("cels") or sequence.get("pose_sequence"):
            poses = sequence.get("poses") or sequence.get("cels") or sequence.get("pose_sequence")
            return [{"id": sequence.get("id") or "shot", "poses": list(poses), "allow_cyclic": sequence.get("allow_cyclic")}]
        return [sequence]
    if isinstance(sequence, (list, tuple)):
        if sequence and isinstance(sequence[0], dict) and (
            sequence[0].get("poses") or sequence[0].get("cels") or sequence[0].get("pose_sequence")
        ):
            return [dict(s) for s in sequence]
        return [{"id": "shot", "poses": list(sequence)}]
    return []


def _shot_poses(shot: Dict[str, Any]) -> List[Any]:
    poses = shot.get("poses") or shot.get("cels") or shot.get("pose_sequence") or shot.get("schedule") or []
    return list(poses)


def _rewind_hits(ids: Sequence[str]) -> List[Tuple[int, str]]:
    hits: List[Tuple[int, str]] = []
    seen_at: Dict[str, int] = {}
    for i, pid in enumerate(ids):
        if not pid:
            continue
        if pid in seen_at and seen_at[pid] < i - 0:
            # Returning to an earlier pose after leaving it.
            if i >= 1 and ids[i - 1] != pid:
                hits.append((i, pid))
        seen_at[pid] = i
    # Explicit A-B-A triplets even if the first-seen map missed a wrap.
    for i in range(len(ids) - 2):
        if ids[i] and ids[i] == ids[i + 2] and ids[i] != ids[i + 1]:
            hits.append((i + 2, ids[i]))
    # Unique preserving order
    uniq: List[Tuple[int, str]] = []
    seen = set()
    for item in hits:
        if item not in seen:
            seen.add(item)
            uniq.append(item)
    return uniq


def _role_regression(poses: Sequence[Any]) -> Optional[str]:
    last = -1
    last_role = ""
    for item in poses:
        role = _role(item)
        if role not in ROLE_ORDER:
            continue
        rank = ROLE_ORDER[role]
        if rank < last:
            return f"role {role} rewinds after {last_role}"
        last = rank
        last_role = role
    return None


def validate_pose_sequence(
    sequence: Any,
    *,
    enforce_min_hold: bool = True,
    min_hold_sec: float = MIN_HOLD_SEC,
    cel_animation: bool = False,
) -> Dict[str, Any]:
    """MOTION-01 monotonic progression + MOTION-02 minimum pose hold."""
    issues: List[Dict[str, Any]] = []
    shots = _normalize_shots(sequence)
    if not shots:
        issues.append(_issue(MOTION_01, "pose sequence is empty"))
        return {"ok": False, "issues": issues, "anti_rewind_ok": False}

    board_fps = 0.0
    board_cel = bool(cel_animation)
    if isinstance(sequence, dict):
        try:
            board_fps = float(sequence.get("fps") or 0.0)
        except (TypeError, ValueError):
            board_fps = 0.0
        if sequence.get("cel_animation") or sequence.get("animation"):
            board_cel = True
        if sequence.get("allow_cyclic"):
            for shot in shots:
                shot["allow_cyclic"] = True

    for shot in shots:
        if board_fps and shot.get("fps") is None:
            shot["fps"] = board_fps
        if board_cel:
            cel_animation = True
        poses = _shot_poses(shot)
        sid = str(shot.get("id") or shot.get("shot") or "shot")
        ids = [_pose_id(p) for p in poses]
        if len([x for x in ids if x]) < 1:
            issues.append(_issue(MOTION_01, f"shot {sid} has no poses", shot=sid))
            continue
        cyclic = _allow_cyclic(shot)
        hits = _rewind_hits(ids)
        if hits and not cyclic:
            issues.append(
                _issue(
                    MOTION_01,
                    f"shot {sid} ping-pong/rewind {ids[hits[0][0]]} at index {hits[0][0]} ({' -> '.join(ids)})",
                    shot=sid,
                    sequence=ids,
                )
            )
        regression = _role_regression(poses)
        if regression and not cyclic:
            issues.append(_issue(MOTION_01, f"shot {sid} {regression}", shot=sid))

        unique = {x for x in ids if x}
        fps = 0.0
        if isinstance(shot, dict) and shot.get("fps") is not None:
            try:
                fps = float(shot.get("fps") or 0.0)
            except (TypeError, ValueError):
                fps = 0.0
        frame_animation = False
        if fps > 0 and len(unique) >= 3:
            holds = [_hold_sec(p, default=0.0) for p in poses]
            positive = [h for h in holds if h > 0]
            if positive and all((h * fps) <= 2.0 + 1e-6 for h in positive):
                frame_animation = True
        stills = ((not cel_animation) or len(unique) <= 2) and not frame_animation
        if enforce_min_hold:
            for idx, pose in enumerate(poses):
                hold = _hold_sec(pose, default=0.0)
                if hold <= 0:
                    continue
                too_short = hold + 1e-9 < float(min_hold_sec)
                strobe = hold + 1e-9 < STROBE_HOLD_SEC
                if stills and (too_short or strobe):
                    issues.append(
                        _issue(
                            MOTION_02,
                            f"shot {sid} pose {_pose_id(pose) or idx} hold {hold:.2f}s < {min_hold_sec:.2f}s",
                            shot=sid,
                            hold_sec=hold,
                        )
                    )
                elif strobe and len(unique) <= 2:
                    issues.append(
                        _issue(
                            MOTION_02,
                            f"shot {sid} flipbook strobe hold {hold:.2f}s",
                            shot=sid,
                            hold_sec=hold,
                        )
                    )

    ok = len(issues) == 0
    return {
        "ok": ok,
        "anti_rewind_ok": ok,
        "issues": issues,
        "codes": sorted({i["code"] for i in issues}),
        "shots": len(shots),
    }


def validate_cel_schedule(
    schedule: Sequence[Dict[str, Any]],
    *,
    enforce_min_hold: bool = True,
) -> Dict[str, Any]:
    """Validate a cel_frames schedule grouped by shot_index."""
    shots: Dict[Any, Dict[str, Any]] = {}
    for entry in schedule:
        shot_idx = entry.get("shot_index", 0)
        bucket = shots.setdefault(
            shot_idx,
            {"id": f"shot_{shot_idx}", "poses": [], "allow_cyclic": bool(entry.get("allow_cyclic"))},
        )
        bucket["poses"].append(
            {
                "id": str(entry.get("pose_id") or entry.get("path") or entry.get("index")),
                "path": entry.get("path"),
                "hold_sec": float(entry.get("duration_sec") or 0.0),
                "role": entry.get("role") or entry.get("phase") or "",
            }
        )
        if entry.get("allow_cyclic"):
            bucket["allow_cyclic"] = True
    ordered = [shots[k] for k in sorted(shots, key=lambda x: int(x) if str(x).isdigit() else str(x))]
    return validate_pose_sequence(ordered, enforce_min_hold=enforce_min_hold, cel_animation=True)


def _ffmpeg_bin() -> str:
    path = shutil.which("ffmpeg")
    if not path:
        raise RuntimeError("ffmpeg binary not found on PATH")
    return path


def _dhash_gray(pixels: bytes, width: int = 9, height: int = 8) -> int:
    if len(pixels) < width * height:
        return 0
    bits = 0
    bit = 0
    for y in range(height):
        row = y * width
        for x in range(width - 1):
            left = pixels[row + x]
            right = pixels[row + x + 1]
            if left > right:
                bits |= 1 << bit
            bit += 1
    return bits


def _hamming(a: int, b: int) -> int:
    return int((a ^ b).bit_count())


def sample_frame_hashes(
    mp4_path: Path,
    *,
    sample_fps: float = SAMPLE_FPS,
    tmp_dir: Optional[Path] = None,
) -> List[int]:
    """Sample ~5 fps grayscale 9x8 frames with 1-thread FFmpeg and dHash them."""
    safe = Path(mp4_path)
    ffmpeg = _ffmpeg_bin()
    vf = f"fps={float(sample_fps):.3f},scale=9:8:flags=area,format=gray"
    cmd = [
        ffmpeg,
        "-nostdin",
        "-hide_banner",
        "-loglevel",
        "error",
        "-threads",
        "1",
        "-filter_threads",
        "1",
        "-i",
        str(safe),
        "-an",
        "-vf",
        vf,
        "-f",
        "rawvideo",
        "-pix_fmt",
        "gray",
        "pipe:1",
    ]
    try:
        res = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError(f"frame sample failed: {exc}") from exc
    if res.returncode != 0:
        err = (res.stderr or b"").decode("utf-8", "replace").strip()
        raise RuntimeError(f"frame sample ffmpeg exit {res.returncode}: {err}")
    raw = res.stdout or b""
    frame_size = 9 * 8
    hashes: List[int] = []
    for off in range(0, len(raw) - frame_size + 1, frame_size):
        hashes.append(_dhash_gray(raw[off : off + frame_size]))
    _ = tmp_dir  # reserved for callers that want scratch space; sampling is pipe-only
    return hashes


def detect_visual_pingpong(
    hashes: Sequence[int],
    *,
    match_max: int = HASH_MATCH_MAX,
    diff_min: int = HASH_DIFF_MIN,
    min_cycles: int = 2,
) -> Dict[str, Any]:
    """Fail on a stable two-state A-B-A-B run, not on drifting test patterns."""
    hits: List[int] = []
    consecutive = 0
    max_consecutive = 0
    run_start = 0
    best_run: List[int] = []
    for t in range(2, len(hashes)):
        match_prev2 = _hamming(hashes[t], hashes[t - 2]) <= int(match_max)
        differ_prev1 = _hamming(hashes[t], hashes[t - 1]) >= int(diff_min)
        if match_prev2 and differ_prev1:
            hits.append(t)
            if consecutive == 0:
                run_start = t - 2
            consecutive += 1
            if consecutive > max_consecutive:
                max_consecutive = consecutive
                best_run = list(range(max(0, run_start), t + 1))
        else:
            consecutive = 0
    clusters = 0
    switch_ratio = 0.0
    if best_run:
        reps: List[int] = []
        labels: List[int] = []
        for idx in best_run:
            lab = None
            for i, rep in enumerate(reps):
                if _hamming(hashes[idx], rep) <= int(match_max):
                    lab = i
                    break
            if lab is None:
                lab = len(reps)
                reps.append(hashes[idx])
            labels.append(lab)
        clusters = len(reps)
        pairs = max(0, len(labels) - 1)
        switches = sum(1 for i in range(1, len(labels)) if labels[i] != labels[i - 1])
        switch_ratio = (switches / float(pairs)) if pairs else 0.0
    detected = max_consecutive >= int(min_cycles) and clusters == 2 and switch_ratio >= 0.7
    return {
        "detected": detected,
        "hits": hits,
        "max_consecutive_cycles": max_consecutive,
        "frames": len(hashes),
        "code": MOTION_02 if detected else None,
    }


def evaluate_visual_anti_rewind(
    mp4_path: Path,
    *,
    tmp_dir: Optional[Path] = None,
    allow_cyclic: bool = False,
) -> Dict[str, Any]:
    try:
        hashes = sample_frame_hashes(Path(mp4_path), tmp_dir=tmp_dir)
    except (OSError, RuntimeError, ValueError) as exc:
        return {
            "ok": False,
            "anti_rewind_ok": False,
            "issues": [_issue(MOTION_02, f"visual ping-pong sample failed: {exc}")],
        }
    if len(hashes) < 4:
        return {
            "ok": True,
            "anti_rewind_ok": True,
            "issues": [],
            "frames": len(hashes),
            "note": "too few sampled frames for ping-pong window",
        }
    det = detect_visual_pingpong(hashes)
    issues: List[Dict[str, Any]] = []
    if det["detected"] and not allow_cyclic:
        issues.append(
            _issue(
                MOTION_02,
                f"visual A-B-A-B ping-pong detected across {det['max_consecutive_cycles']} consecutive cycles",
                hits=det["hits"],
            )
        )
    ok = not det["detected"]
    return {
        "ok": ok,
        "anti_rewind_ok": ok,
        "issues": issues,
        "visual": det,
        "frames": len(hashes),
    }


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load_storyboard(project: Path) -> Dict[str, Any]:
    root = Path(project)
    for name in ("storyboard.json", "shots.json", "cels.json"):
        p = root / name
        if p.is_file():
            return json.loads(p.read_text(encoding="utf-8"))
    raise FileNotFoundError(f"no storyboard.json in {root}")
