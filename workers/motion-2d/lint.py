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

from props import prop_ids  # noqa: E402
from rig import VISEMES, continuity_errors, pose_angles, solve  # noqa: E402

SCHEMA_PATH = ROOT / "timeline_schema.json"
MIN_DIALOGUE_LINT = 1.8
CALM_SHAKE_MAX = 0.35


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
