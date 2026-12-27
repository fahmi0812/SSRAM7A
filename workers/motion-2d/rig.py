#!/usr/bin/env python3
"""Deterministic Forward Kinematics stickman rig.

Parent-child chain (lengths never change):
  pelvis -> spine -> neck -> head
  spine  -> shoulder -> elbow -> hand
  pelvis -> hip -> knee -> foot

Child joints are placed at a fixed bone length from the parent, so limbs
cannot detach across poses, walk cycles, gestures, pointing, or sitting.
"""

from __future__ import annotations

import argparse
import json
import math
from typing import Iterable

# Screen coordinates: +x right, +y down. 0 deg = +x, 90 deg = +y.

BONE_LENGTHS = {
    "spine": 52.0,
    "neck": 16.0,
    "head": 22.0,
    "clavicle_l": 16.0,
    "clavicle_r": 16.0,
    "upper_arm_l": 30.0,
    "upper_arm_r": 30.0,
    "forearm_l": 28.0,
    "forearm_r": 28.0,
    "hip_l": 10.0,
    "hip_r": 10.0,
    "thigh_l": 36.0,
    "thigh_r": 36.0,
    "shin_l": 34.0,
    "shin_r": 34.0,
}

# (joint, parent, bone_name or None for root)
HIERARCHY = (
    ("pelvis", None, None),
    ("spine", "pelvis", "spine"),
    ("neck", "spine", "neck"),
    ("head", "neck", "head"),
    ("shoulder_l", "spine", "clavicle_l"),
    ("elbow_l", "shoulder_l", "upper_arm_l"),
    ("hand_l", "elbow_l", "forearm_l"),
    ("shoulder_r", "spine", "clavicle_r"),
    ("elbow_r", "shoulder_r", "upper_arm_r"),
    ("hand_r", "elbow_r", "forearm_r"),
    ("hip_l", "pelvis", "hip_l"),
    ("knee_l", "hip_l", "thigh_l"),
    ("foot_l", "knee_l", "shin_l"),
    ("hip_r", "pelvis", "hip_r"),
    ("knee_r", "hip_r", "thigh_r"),
    ("foot_r", "knee_r", "shin_r"),
)

PARENT = {j: p for j, p, _ in HIERARCHY}
BONE_OF = {j: b for j, _, b in HIERARCHY if b}

VISEMES = ("A", "E", "I", "O", "U", "M", "rest")

VISEME_MOUTH = {
    "A": {"w": 11.0, "h": 9.0, "open": 1.0},
    "E": {"w": 13.0, "h": 5.0, "open": 0.55},
    "I": {"w": 12.0, "h": 3.5, "open": 0.35},
    "O": {"w": 7.0, "h": 8.0, "open": 0.85},
    "U": {"w": 6.0, "h": 6.5, "open": 0.7},
    "M": {"w": 10.0, "h": 1.6, "open": 0.05},
    "rest": {"w": 9.0, "h": 2.2, "open": 0.12},
}

# Local angles in degrees. Spine/neck/head are relative to parent heading.
# Arms/legs are world-ish local offsets from parent bone direction.
POSES = {
    "idle": {
        "spine": -90.0,
        "neck": 0.0,
        "head": 0.0,
        "clavicle_l": 168.0,
        "upper_arm_l": 18.0,
        "forearm_l": 12.0,
        "clavicle_r": 12.0,
        "upper_arm_r": 18.0,
        "forearm_r": 12.0,
        "hip_l": 100.0,
        "thigh_l": 8.0,
        "shin_l": 4.0,
        "hip_r": 80.0,
        "thigh_r": -8.0,
        "shin_r": -4.0,
    },
    "walk_a": {
        "spine": -88.0,
        "neck": 2.0,
        "head": 1.0,
        "clavicle_l": 150.0,
        "upper_arm_l": 28.0,
        "forearm_l": 20.0,
        "clavicle_r": 28.0,
        "upper_arm_r": -22.0,
        "forearm_r": -8.0,
        "hip_l": 118.0,
        "thigh_l": 18.0,
        "shin_l": 22.0,
        "hip_r": 62.0,
        "thigh_r": -16.0,
        "shin_r": 10.0,
    },
    "walk_b": {
        "spine": -92.0,
        "neck": -2.0,
        "head": -1.0,
        "clavicle_l": 186.0,
        "upper_arm_l": -18.0,
        "forearm_l": -6.0,
        "clavicle_r": -6.0,
        "upper_arm_r": 30.0,
        "forearm_r": 18.0,
        "hip_l": 78.0,
        "thigh_l": -14.0,
        "shin_l": 8.0,
        "hip_r": 102.0,
        "thigh_r": 20.0,
        "shin_r": 24.0,
    },
    "point": {
        "spine": -90.0,
        "neck": 4.0,
        "head": 6.0,
        "clavicle_l": 170.0,
        "upper_arm_l": 16.0,
        "forearm_l": 10.0,
        "clavicle_r": -8.0,
        "upper_arm_r": -6.0,
        "forearm_r": -4.0,
        "hip_l": 100.0,
        "thigh_l": 6.0,
        "shin_l": 2.0,
        "hip_r": 80.0,
        "thigh_r": -6.0,
        "shin_r": -2.0,
    },
    "gesture": {
        "spine": -90.0,
        "neck": -3.0,
        "head": -4.0,
        "clavicle_l": 200.0,
        "upper_arm_l": -24.0,
        "forearm_l": -30.0,
        "clavicle_r": -20.0,
        "upper_arm_r": -28.0,
        "forearm_r": -26.0,
        "hip_l": 102.0,
        "thigh_l": 8.0,
        "shin_l": 4.0,
        "hip_r": 78.0,
        "thigh_r": -8.0,
        "shin_r": -4.0,
    },
    "sit": {
        "spine": -82.0,
        "neck": 4.0,
        "head": 2.0,
        "clavicle_l": 150.0,
        "upper_arm_l": 40.0,
        "forearm_l": 50.0,
        "clavicle_r": 30.0,
        "upper_arm_r": 40.0,
        "forearm_r": 50.0,
        "hip_l": 20.0,
        "thigh_l": 70.0,
        "shin_l": 80.0,
        "hip_r": 10.0,
        "thigh_r": 70.0,
        "shin_r": 80.0,
    },
    "wave": {
        "spine": -90.0,
        "neck": 0.0,
        "head": 8.0,
        "clavicle_l": 170.0,
        "upper_arm_l": 14.0,
        "forearm_l": 10.0,
        "clavicle_r": -70.0,
        "upper_arm_r": -20.0,
        "forearm_r": 40.0,
        "hip_l": 100.0,
        "thigh_l": 6.0,
        "shin_l": 2.0,
        "hip_r": 80.0,
        "thigh_r": -6.0,
        "shin_r": -2.0,
    },
}

CONTINUITY_EPS = 1e-4


def clamp01(t: float) -> float:
    if t <= 0.0:
        return 0.0
    if t >= 1.0:
        return 1.0
    return t


def ease_in_out_cubic(t: float) -> float:
    t = clamp01(t)
    if t < 0.5:
        return 4.0 * t * t * t
    return 1.0 - ((-2.0 * t + 2.0) ** 3) / 2.0


def spring(t: float) -> float:
    t = clamp01(t)
    return 1.0 - math.exp(-6.0 * t) * math.cos(8.0 * t)


def hold(t: float) -> float:
    return 0.0 if clamp01(t) < 1.0 else 1.0


EASINGS = {
    "easeInOutCubic": ease_in_out_cubic,
    "spring": spring,
    "hold": hold,
    "linear": clamp01,
}


def apply_easing(name: str, t: float) -> float:
    fn = EASINGS.get(name or "easeInOutCubic", ease_in_out_cubic)
    return fn(t)


def _rad(deg: float) -> float:
    return deg * math.pi / 180.0


def polar(origin: tuple[float, float], length: float, angle_deg: float) -> tuple[float, float]:
    r = _rad(angle_deg)
    return (origin[0] + length * math.cos(r), origin[1] + length * math.sin(r))


def dist(a: tuple[float, float], b: tuple[float, float]) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def heading(a: tuple[float, float], b: tuple[float, float]) -> float:
    return math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def lerp_pose(a: dict, b: dict, t: float) -> dict:
    keys = set(a) | set(b)
    out = {}
    for k in keys:
        out[k] = lerp(float(a.get(k, 0.0)), float(b.get(k, 0.0)), t)
    return out


def pose_angles(name: str) -> dict:
    if name not in POSES:
        raise KeyError(f"unknown pose {name}")
    return dict(POSES[name])


def solve(
    angles: dict,
    root: tuple[float, float] = (0.0, 0.0),
    scale: float = 1.0,
) -> dict[str, tuple[float, float]]:
    """Place every joint from parent + fixed bone length. Limbs cannot detach."""
    joints: dict[str, tuple[float, float]] = {"pelvis": (float(root[0]), float(root[1]))}
    world_heading = {"pelvis": -90.0}

    for joint, parent, bone in HIERARCHY:
        if parent is None:
            continue
        length = BONE_LENGTHS[bone] * scale
        local = float(angles.get(bone, 0.0))
        parent_heading = world_heading[parent]
        # Spine chain accumulates heading; limbs use local as absolute-ish offset.
        if bone in ("spine", "neck", "head"):
            world = parent_heading + local if bone != "spine" else local
        elif bone.startswith("clavicle") or bone.startswith("hip"):
            world = local
        else:
            world = parent_heading + local
        pos = polar(joints[parent], length, world)
        joints[joint] = pos
        world_heading[joint] = world
    return joints


def continuity_errors(joints: dict[str, tuple[float, float]], scale: float = 1.0) -> list[dict]:
    errors = []
    for joint, parent, bone in HIERARCHY:
        if parent is None:
            continue
        expected = BONE_LENGTHS[bone] * scale
        actual = dist(joints[parent], joints[joint])
        delta = abs(actual - expected)
        if delta >= CONTINUITY_EPS:
            errors.append(
                {
                    "joint": joint,
                    "parent": parent,
                    "bone": bone,
                    "expected": expected,
                    "actual": actual,
                    "delta": delta,
                }
            )
    return errors


def assert_continuity(joints: dict[str, tuple[float, float]], scale: float = 1.0) -> None:
    errs = continuity_errors(joints, scale)
    if errs:
        raise AssertionError(f"detached joints: {errs}")


def letter_viseme(ch: str) -> str:
    c = ch.lower()
    if c in "aáàâä":
        return "A"
    if c in "eéèêë":
        return "E"
    if c in "iíìîïy":
        return "I"
    if c in "oóòôö":
        return "O"
    if c in "uúùûüw":
        return "U"
    if c in "mbp":
        return "M"
    if c.isspace() or c in ".,!?;:":
        return "rest"
    return "E"


def visemes_for_text(text: str, start: float, end: float) -> list[dict]:
    letters = [ch for ch in text if not ch.isspace()]
    if not letters:
        return [{"t": start, "viseme": "rest"}, {"t": end, "viseme": "rest"}]
    dur = max(end - start, 1e-6)
    step = dur / max(len(letters), 1)
    cues = []
    t = start
    for ch in letters:
        cues.append({"t": round(t, 4), "viseme": letter_viseme(ch)})
        t += step
    cues.append({"t": round(end, 4), "viseme": "rest"})
    return cues


def viseme_at(cues: list[dict], t: float) -> str:
    current = "rest"
    for cue in cues:
        if float(cue["t"]) <= t:
            current = cue.get("viseme", "rest")
        else:
            break
    if current not in VISEMES:
        return "rest"
    return current


EXPRESSIONS = {
    "neutral": {"brow": 0.0, "eye": 1.0, "smile": 0.15, "mouth": "rest"},
    "happy": {"brow": -2.0, "eye": 1.05, "smile": 0.72, "mouth": "E"},
    "excited": {"brow": -3.5, "eye": 1.22, "smile": 0.88, "mouth": "A"},
    "shocked": {"brow": -6.0, "eye": 1.38, "smile": -0.25, "mouth": "O"},
    "smug": {"brow": -1.2, "eye": 0.82, "smile": 0.55, "mouth": "E"},
    "skeptical": {"brow": 3.4, "eye": 0.78, "smile": -0.05, "mouth": "rest"},
    "angry": {"brow": 5.2, "eye": 0.9, "smile": -0.55, "mouth": "E"},
    "furious": {"brow": 6.4, "eye": 1.12, "smile": -0.8, "mouth": "A"},
    "sad": {"brow": 2.6, "eye": 0.88, "smile": -0.45, "mouth": "U"},
    "crying": {"brow": 3.1, "eye": 1.08, "smile": -0.62, "mouth": "O"},
    "confused": {"brow": 2.2, "eye": 1.1, "smile": -0.08, "mouth": "I"},
    "thinking": {"brow": 3.0, "eye": 0.85, "smile": 0.0, "mouth": "rest"},
    "determined": {"brow": 2.8, "eye": 0.96, "smile": 0.08, "mouth": "E"},
    "nervous": {"brow": 1.8, "eye": 1.18, "smile": -0.12, "mouth": "I"},
    "relieved": {"brow": -0.6, "eye": 0.92, "smile": 0.42, "mouth": "E"},
    "proud": {"brow": -1.6, "eye": 1.02, "smile": 0.6, "mouth": "E"},
    "tired": {"brow": 1.4, "eye": 0.62, "smile": -0.1, "mouth": "rest"},
    "bored": {"brow": 0.8, "eye": 0.7, "smile": -0.18, "mouth": "rest"},
    "shy": {"brow": 0.9, "eye": 0.8, "smile": 0.28, "mouth": "U"},
    "laughing": {"brow": -2.8, "eye": 0.55, "smile": 0.95, "mouth": "A"},
    "wink": {"brow": -1.0, "eye": 0.48, "smile": 0.5, "mouth": "E"},
    "deadpan": {"brow": 0.1, "eye": 0.9, "smile": 0.0, "mouth": "rest"},
    "awed": {"brow": -4.2, "eye": 1.3, "smile": 0.2, "mouth": "O"},
    "suspicious": {"brow": 3.8, "eye": 0.74, "smile": -0.15, "mouth": "rest"},
    "panicked": {"brow": -5.0, "eye": 1.42, "smile": -0.35, "mouth": "A"},
    "focused": {"brow": 1.6, "eye": 0.94, "smile": 0.05, "mouth": "E"},
    "playful": {"brow": -1.8, "eye": 1.08, "smile": 0.66, "mouth": "I"},
    "annoyed": {"brow": 4.0, "eye": 0.86, "smile": -0.32, "mouth": "E"},
    "hopeful": {"brow": -0.8, "eye": 1.12, "smile": 0.48, "mouth": "E"},
    "scheming": {"brow": 2.4, "eye": 0.76, "smile": 0.38, "mouth": "U"},
    "zen": {"brow": 0.2, "eye": 0.68, "smile": 0.22, "mouth": "rest"},
}

EXPRESSION_ALIASES = {
    "calm": "neutral",
    "think": "thinking",
    "shock": "shocked",
    "surprise": "shocked",
    "mad": "angry",
}


def expression_names() -> list[str]:
    return list(EXPRESSIONS.keys())


def expression(kind: str = "neutral") -> dict:
    key = EXPRESSION_ALIASES.get(str(kind or "neutral").strip().lower(), str(kind or "neutral").strip().lower())
    return dict(EXPRESSIONS.get(key, EXPRESSIONS["neutral"]))


def walk_cycle(phase: float) -> dict:
    """phase in [0, 1). Interpolates walk_a <-> walk_b with easeInOutCubic."""
    p = phase % 1.0
    if p < 0.5:
        t = ease_in_out_cubic(p / 0.5)
        return lerp_pose(POSES["walk_a"], POSES["walk_b"], t)
    t = ease_in_out_cubic((p - 0.5) / 0.5)
    return lerp_pose(POSES["walk_b"], POSES["walk_a"], t)


def sample_motion(kind: str, t: float, duration: float) -> dict:
    u = 0.0 if duration <= 0 else clamp01(t / duration)
    if kind == "walk":
        return walk_cycle((t * 1.6) % 1.0)
    if kind == "point":
        return lerp_pose(POSES["idle"], POSES["point"], ease_in_out_cubic(u))
    if kind == "sit":
        return lerp_pose(POSES["idle"], POSES["sit"], ease_in_out_cubic(u))
    if kind == "gesture":
        return lerp_pose(POSES["idle"], POSES["gesture"], spring(u))
    if kind == "wave":
        wobble = 12.0 * math.sin(t * 8.0)
        pose = dict(POSES["wave"])
        pose["forearm_r"] = pose["forearm_r"] + wobble
        return pose
    if kind == "talk":
        pose = dict(POSES["idle"])
        pose["head"] = 3.0 * math.sin(t * 6.0)
        return pose
    return pose_angles("idle")


def self_test() -> dict:
    samples = 0
    max_delta = 0.0
    cases: list[tuple[str, dict]] = []
    for name, pose in POSES.items():
        cases.append((name, pose))
    for i in range(24):
        cases.append((f"walk_{i}", walk_cycle(i / 24.0)))
    for kind in ("point", "sit", "gesture", "wave", "talk"):
        for i in range(8):
            cases.append((f"{kind}_{i}", sample_motion(kind, i / 7.0, 1.0)))

    roots = ((320.0, 240.0), (80.0, 400.0), (500.0, 120.0))
    scales = (1.0, 0.75, 1.25)
    for label, pose in cases:
        for root in roots:
            for scale in scales:
                joints = solve(pose, root=root, scale=scale)
                errs = continuity_errors(joints, scale=scale)
                samples += 1
                for e in errs:
                    max_delta = max(max_delta, e["delta"])
                if errs:
                    return {
                        "ok": False,
                        "samples": samples,
                        "max_delta": max_delta,
                        "errors": errs,
                        "case": label,
                    }
                # Head sits above pelvis in idle-like poses.
                if "head" not in joints or "foot_l" not in joints:
                    return {"ok": False, "error": "missing joints", "case": label}

    viseme_ok = all(v in VISEME_MOUTH for v in VISEMES)
    ease_ok = abs(ease_in_out_cubic(0.0)) < 1e-12 and abs(ease_in_out_cubic(1.0) - 1.0) < 1e-12
    return {
        "ok": viseme_ok and ease_ok and max_delta < CONTINUITY_EPS,
        "samples": samples,
        "max_delta": max_delta,
        "eps": CONTINUITY_EPS,
        "visemes": list(VISEMES),
        "poses": sorted(POSES),
        "bones": BONE_LENGTHS,
    }


def joints_payload(pose_name: str = "idle", root=(320.0, 360.0), scale: float = 1.0) -> dict:
    joints = solve(pose_angles(pose_name), root=root, scale=scale)
    return {
        "pose": pose_name,
        "root": list(root),
        "scale": scale,
        "joints": {k: [round(v[0], 6), round(v[1], 6)] for k, v in joints.items()},
        "continuity": continuity_errors(joints, scale),
    }


def main(argv: Iterable[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="SSRAM motion-2d FK rig")
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--pose", default="idle")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(list(argv) if argv is not None else None)
    if args.self_test:
        result = self_test()
        print(json.dumps(result, indent=2))
        return 0 if result.get("ok") else 1
    payload = joints_payload(args.pose)
    print(json.dumps(payload, indent=2))
    return 0 if not payload["continuity"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
