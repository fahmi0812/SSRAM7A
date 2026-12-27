#!/usr/bin/env python3
"""Pre-render linter for declarative motion-2d timelines. Fail-closed."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from onetake import holds_ok, is_monotonic, waypoints_from_timeline  # noqa: E402
from props import prop_ids  # noqa: E402
from rig import VISEMES, continuity_errors, pose_angles, solve  # noqa: E402

SCHEMA_PATH = ROOT / "timeline_schema.json"
MIN_DIALOGUE_LINT = 1.8
CALM_SHAKE_MAX = 0.35
MIN_POSE_HOLD = 0.55
STROBE_HOLD = 0.45
ROLE_ORDER = {"prep": 0, "action": 1, "peak": 2, "settle": 3}


def load_timeline(path: str | Path) -> dict:
    raw = Path(path).read_text(encoding="utf-8")
    text = raw.strip()
    if text.startswith("<"):
        start = text.find("{")
        end = text.rfind("}")
        if start < 0 or end < 0:
            raise ValueError("HTML timeline missing embedded JSON object")
        text = text[start : end + 1]
    return json.loads(text)


def _issue(code: str, message: str, **extra) -> dict:
    out = {"code": code, "message": message}
    out.update(extra)
    return out


def _beats(timeline: dict) -> list[dict]:
    beats = []
    for scene in timeline.get("scenes") or []:
        for beat in scene.get("beats") or []:
            item = dict(beat)
            item["_scene"] = scene.get("id")
            beats.append(item)
    return beats


def _pose_id(item) -> str:
    if isinstance(item, dict):
        for key in ("id", "pose", "pose_id", "name"):
            if item.get(key):
                return str(item[key])
        return ""
    return str(item)


def _hold_sec(item, default: float) -> float:
    if not isinstance(item, dict):
        return float(default)
    for key in ("hold_sec", "duration_sec", "hold", "duration"):
        if item.get(key) is not None:
            try:
                return float(item[key])
            except (TypeError, ValueError):
                return float(default)
    return float(default)


def _rewind(ids: list[str]) -> bool:
    for i in range(len(ids) - 2):
        if ids[i] and ids[i] == ids[i + 2] and ids[i] != ids[i + 1]:
            return True
    seen = {}
    for i, pid in enumerate(ids):
        if pid in seen and i > 0 and ids[i - 1] != pid:
            return True
        if pid:
            seen[pid] = i
    return False


def _role_rewind(poses: list) -> bool:
    last = -1
    for item in poses:
        if not isinstance(item, dict):
            continue
        role = str(item.get("role") or item.get("phase") or "").strip().lower()
        if role not in ROLE_ORDER:
            continue
        rank = ROLE_ORDER[role]
        if rank < last:
            return True
        last = rank
    return False


def _lint_beat_poses(beat: dict, bid: str, dur: float) -> list[dict]:
    issues: list[dict] = []
    seq = beat.get("pose_sequence") or beat.get("cels") or beat.get("poses")
    cyclic = bool(beat.get("allow_cyclic"))
    if seq:
        ids = [_pose_id(p) for p in seq]
        if _rewind(ids) and not cyclic:
            issues.append(
                _issue(
                    "MOTION-01",
                    f"beat {bid} ping-pong/rewind pose sequence {' -> '.join(ids)}",
                    beat=bid,
                )
            )
        if _role_rewind(list(seq)) and not cyclic:
            issues.append(_issue("MOTION-01", f"beat {bid} role order rewound", beat=bid))
        for idx, pose in enumerate(seq):
            hold = _hold_sec(pose, default=dur / max(len(seq), 1))
            if hold + 1e-9 < MIN_POSE_HOLD or hold + 1e-9 < STROBE_HOLD:
                issues.append(
                    _issue(
                        "MOTION-02",
                        f"beat {bid} pose {_pose_id(pose) or idx} hold {hold:.2f}s < {MIN_POSE_HOLD:.2f}s",
                        beat=bid,
                        hold_sec=hold,
                    )
                )
    elif dur + 1e-9 < MIN_POSE_HOLD:
        issues.append(
            _issue(
                "MOTION-02",
                f"beat {bid} pose hold {dur:.2f}s < {MIN_POSE_HOLD:.2f}s",
                beat=bid,
                hold_sec=dur,
            )
        )
    return issues


def _lint_scene_pose_progression(timeline: dict) -> list[dict]:
    issues: list[dict] = []
    for scene in timeline.get("scenes") or []:
        ids: list[str] = []
        cyclic = bool(scene.get("allow_cyclic"))
        for beat in scene.get("beats") or []:
            if beat.get("allow_cyclic"):
                cyclic = True
            seq = beat.get("pose_sequence") or beat.get("cels") or beat.get("poses")
            if seq:
                ids.extend(_pose_id(p) for p in seq)
                continue
            actors = beat.get("actors") or []
            if actors:
                ids.append(str(actors[0].get("pose") or "idle"))
        if ids and _rewind(ids) and not cyclic:
            issues.append(
                _issue(
                    "MOTION-01",
                    f"scene {scene.get('id', '?')} ping-pong/rewind {' -> '.join(ids)}",
                    scene=scene.get("id"),
                )
            )
    return issues


def _camera_style(timeline: dict) -> str:
    improve = timeline.get("improve") or {}
    raw = (
        timeline.get("camera_style")
        or (timeline.get("camera") or {}).get("style")
        or improve.get("camera_style")
        or improve.get("camera")
        or ""
    )
    return str(raw).strip().lower()


def _lint_onetake_camera(timeline: dict) -> list[dict]:
    style = _camera_style(timeline)
    wants = "onetake" in style or "one take" in style or "one-take" in style or bool(timeline.get("onetake"))
    if not wants:
        return []
    issues: list[dict] = []
    waypoints = waypoints_from_timeline(timeline)
    if len(waypoints) < 2:
        issues.append(_issue("MOTION-01", "onetake camera needs at least 2 waypoints"))
        return issues
    if not is_monotonic(waypoints):
        issues.append(_issue("MOTION-01", "onetake camera ping-pong/rewind waypoints"))
    if not holds_ok(waypoints, MIN_POSE_HOLD):
        issues.append(_issue("MOTION-02", f"onetake camera hold < {MIN_POSE_HOLD:.2f}s"))
    times = [float(wp["t"]) for wp in waypoints]
    for i in range(1, len(times)):
        if times[i] + 1e-9 < times[i - 1]:
            issues.append(_issue("MOTION-01", "onetake camera timestamps rewind"))
            break
    return issues


def lint_timeline(timeline: dict, viewport: tuple[int, int] | None = None) -> dict:
    issues: list[dict] = []
    if not isinstance(timeline, dict):
        return {"ok": False, "issues": [_issue("schema", "timeline must be an object")]}

    for key in ("version", "mode", "width", "height", "fps", "duration", "scenes"):
        if key not in timeline:
            issues.append(_issue("schema", f"missing required field {key}"))

    mode = timeline.get("mode")
    if mode not in ("3A", "3B", "3C", "3D"):
        issues.append(_issue("schema", f"invalid mode {mode}"))

    width = int(timeline.get("width") or 0)
    height = int(timeline.get("height") or 0)
    if viewport:
        width, height = viewport
    if width <= 0 or height <= 0:
        issues.append(_issue("schema", "invalid viewport"))

    known_props = prop_ids()
    known_props.update({"ply2d_vehicle", "ply2d_building", "ply2d_product", "ply2d_prop"})
    beats = _beats(timeline)
    if not beats:
        issues.append(_issue("schema", "timeline has no beats"))

    # Overlapping dialogue tracks
    tracks: dict[str, list[tuple[float, float, str]]] = {}
    for beat in beats:
        dialogue = (beat.get("dialogue") or "").strip()
        if not dialogue:
            continue
        track = beat.get("track") or "dialogue"
        tracks.setdefault(track, []).append((float(beat["start"]), float(beat["end"]), beat.get("id", "?")))
    for track, spans in tracks.items():
        ordered = sorted(spans, key=lambda s: s[0])
        for i in range(1, len(ordered)):
            prev, cur = ordered[i - 1], ordered[i]
            if cur[0] < prev[1] - 1e-9:
                issues.append(
                    _issue(
                        "overlap_dialogue",
                        f"overlapping dialogue on track {track}: {prev[2]} and {cur[2]}",
                        track=track,
                    )
                )

    for beat in beats:
        start = float(beat.get("start", 0))
        end = float(beat.get("end", 0))
        dur = end - start
        dialogue = (beat.get("dialogue") or "").strip()
        bid = beat.get("id", "?")

        if dur <= 0:
            issues.append(_issue("short_dialogue", f"beat {bid} has zero/negative duration", beat=bid))
        if dialogue and dur < MIN_DIALOGUE_LINT:
            issues.append(
                _issue(
                    "short_dialogue",
                    f"beat {bid} dialogue duration {dur:.2f}s < {MIN_DIALOGUE_LINT}s",
                    beat=bid,
                    duration=dur,
                )
            )

        if dialogue:
            visemes = beat.get("visemes") or []
            if not visemes:
                issues.append(_issue("missing_visemes", f"beat {bid} dialogue missing visemes", beat=bid))
            else:
                for cue in visemes:
                    v = cue.get("viseme") if isinstance(cue, dict) else None
                    if v not in VISEMES:
                        issues.append(_issue("missing_visemes", f"beat {bid} invalid viseme {v}", beat=bid))

        shake = float(beat.get("shake") or 0)
        cam = beat.get("camera") or {}
        shake = max(shake, float(cam.get("shake") or 0), float((timeline.get("camera") or {}).get("shake") or 0))
        calm = bool(beat.get("calm", True if dialogue else False))
        if calm and shake > CALM_SHAKE_MAX:
            issues.append(
                _issue(
                    "calm_shake",
                    f"beat {bid} excessive shake {shake} on calm beat",
                    beat=bid,
                    shake=shake,
                )
            )

        for actor in beat.get("actors") or []:
            x = float(actor.get("x", 0))
            y = float(actor.get("y", 0))
            if x < 0 or y < 0 or x > width or y > height:
                issues.append(
                    _issue(
                        "oob_actor",
                        f"actor {actor.get('id', '?')} out of bounds ({x},{y}) viewport {width}x{height}",
                        beat=bid,
                    )
                )
            pose_name = actor.get("pose") or "idle"
            try:
                angles = pose_angles(pose_name) if pose_name in (
                    "idle", "walk_a", "walk_b", "point", "gesture", "sit", "wave"
                ) else pose_angles("idle")
            except KeyError:
                issues.append(_issue("schema", f"unknown pose {pose_name}", beat=bid))
                angles = pose_angles("idle")
            scale = float(actor.get("scale") or 1.0)
            joints = solve(angles, root=(x, y), scale=scale)
            detached = continuity_errors(joints, scale=scale)
            if detached:
                issues.append(_issue("detached_joints", f"actor {actor.get('id')} detached joints", beat=bid, errors=detached))
            explicit = actor.get("joints")
            if isinstance(explicit, dict) and explicit:
                rebuilt = {}
                for name, xy in explicit.items():
                    if isinstance(xy, (list, tuple)) and len(xy) >= 2:
                        rebuilt[name] = (float(xy[0]), float(xy[1]))
                if rebuilt:
                    bad = continuity_errors(rebuilt, scale=scale)
                    if bad:
                        issues.append(
                            _issue("detached_joints", f"actor {actor.get('id')} explicit joints detached", beat=bid)
                        )

        for prop in beat.get("props") or []:
            pid = prop.get("id") if isinstance(prop, dict) else prop
            if pid not in known_props:
                issues.append(_issue("invalid_prop", f"invalid prop id {pid}", beat=bid, prop=pid))

        issues.extend(_lint_beat_poses(beat, bid, dur))

    issues.extend(_lint_scene_pose_progression(timeline))
    issues.extend(_lint_onetake_camera(timeline))
    angles = timeline.get("ply2d_angles") or timeline.get("turntable_angles")
    if isinstance(angles, list) and len(angles) >= 2:
        try:
            nums = [float(a) for a in angles]
        except (TypeError, ValueError):
            issues.append(_issue("MOTION-01", "ply2d turntable angles must be numeric"))
            nums = []
        if nums:
            direction = 0
            for i in range(1, len(nums)):
                delta = nums[i] - nums[i - 1]
                if abs(delta) < 1e-9:
                    issues.append(_issue("MOTION-02", "ply2d turntable angle stalled"))
                    break
                step = 1 if delta > 0 else -1
                if direction == 0:
                    direction = step
                elif step != direction:
                    issues.append(_issue("MOTION-01", "ply2d ping-pong/rewind rotation"))
                    break

    return {
        "ok": len(issues) == 0,
        "issues": issues,
        "beats": len(beats),
        "mode": mode,
        "schema": str(SCHEMA_PATH.name),
    }


def lint_path(path: str | Path) -> dict:
    try:
        timeline = load_timeline(path)
    except Exception as exc:  # fail-closed
        return {"ok": False, "issues": [_issue("schema", f"cannot parse timeline: {exc}")]}
    return lint_timeline(timeline)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Lint a motion-2d timeline")
    parser.add_argument("timeline", nargs="?", help="JSON or HTML timeline path")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    if not args.timeline:
        print(json.dumps({"ok": True, "linter": "motion-2d", "schema": str(SCHEMA_PATH)}))
        return 0
    result = lint_path(args.timeline)
    print(json.dumps(result, indent=2))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
