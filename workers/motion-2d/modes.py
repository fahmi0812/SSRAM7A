#!/usr/bin/env python3
"""Build declarative timelines for modes 3A–3D."""

from __future__ import annotations

from onetake import default_waypoints
from rig import visemes_for_text

DEFAULT_SCRIPT_3A = [
    "Kenapa stickman tidak lepas?",
    "Setiap sendi dikunci panjang tulang.",
    "Jadi gerakannya tetap utuh.",
]


def _beat(bid, start, end, dialogue, pose, props, actors_xy, extra=None):
    visemes = visemes_for_text(dialogue, start, end) if dialogue else []
    beat = {
        "id": bid,
        "start": start,
        "end": end,
        "dialogue": dialogue,
        "track": "dialogue",
        "calm": True,
        "shake": 0.0,
        "subtitle": dialogue,
        "visemes": visemes,
        "actors": [
            {
                "id": "hero",
                "x": actors_xy[0],
                "y": actors_xy[1],
                "pose": pose,
                "scale": 1.0,
                "expression": "calm",
            }
        ],
        "props": props,
        "camera": {"framing": "medium", "shake": 0.0},
    }
    if extra:
        beat.update(extra)
    return beat


def build_timeline(
    mode: str = "3A",
    prompt: str = "",
    width: int = 1080,
    height: int = 1920,
    fps: int = 30,
    improve: dict | None = None,
) -> dict:
    mode = (mode or "3A").upper()
    improve = improve or {}
    visual = str(improve.get("visual_layer") or improve.get("visual") or "Standard")
    visual_style = str(improve.get("visual_style") or improve.get("style") or "Clean Vector")
    camera_style = str(improve.get("camera_style") or improve.get("camera") or "Standard")
    style_l = visual_style.lower()
    use_ply2d = (
        visual.lower().find("ply2d") >= 0
        or visual.lower().find("sprite") >= 0
        or style_l.find("ply2d") >= 0
        or style_l.find("sprite") >= 0
        or mode == "3D"
    )
    hand_drawn = "hand" in style_l or "whiteboard" in style_l
    onetake = "onetake" in camera_style.lower() or "one take" in camera_style.lower() or "continuous" in camera_style.lower()
    lines = [s.strip() for s in (prompt or "").split("|") if s.strip()]
    if len(lines) < 3:
        if mode == "3B":
            lines = [
                "Dulu aku takut mulai dari nol.",
                "Lalu aku pecah kerjaan jadi tiga langkah.",
                "Sekarang ceritanya selesai rapi.",
            ]
        elif mode == "3C":
            lines = [
                "Lihat angka ini naik pelan.",
                "Tiga batang, satu kesimpulan.",
                "Itu inti motion infographic.",
            ]
        elif mode == "3D":
            lines = [
                "Kartu depan tampil lebih dekat.",
                "Lapisan belakang bergeser pelan.",
                "Ini showcase 2.5D yang dalam.",
            ]
        else:
            lines = list(DEFAULT_SCRIPT_3A)
            if prompt:
                lines[0] = prompt[:48]

    duration_each = 2.0
    beats = []
    poses = {
        "3A": ["idle", "point", "gesture"],
        "3B": ["idle", "sit", "wave"],
        "3C": ["point", "gesture", "idle"],
        "3D": ["idle", "point", "wave"],
    }[mode]
    prop_sets = {
        "3A": [
            [{"id": "whiteboard", "x": 430, "y": 70}],
            [{"id": "lightbulb", "x": 470, "y": 80}, {"id": "arrow", "x": 400, "y": 150}],
            [{"id": "checkmark", "x": 470, "y": 120}, {"id": "star", "x": 500, "y": 70}],
        ],
        "3B": [
            [{"id": "house", "x": 450, "y": 90}, {"id": "cloud", "x": 80, "y": 40}],
            [{"id": "chair", "x": 250, "y": 230}, {"id": "book", "x": 430, "y": 160}],
            [{"id": "heart", "x": 470, "y": 90}, {"id": "sun", "x": 80, "y": 36}],
        ],
        "3C": [
            [{"id": "chart", "x": 430, "y": 90}] + ([{"id": "ply2d_prop", "x": 360, "y": 150}] if use_ply2d else []),
            [{"id": "chart", "x": 430, "y": 90}, {"id": "arrow", "x": 390, "y": 70}],
            [{"id": "trophy", "x": 470, "y": 100}, {"id": "checkmark", "x": 430, "y": 160}],
        ],
        "3D": [
            [{"id": "laptop", "x": 430, "y": 140}, {"id": "cloud", "x": 70, "y": 30}, {"id": "ply2d_product", "x": 360, "y": 150}],
            [{"id": "phone", "x": 470, "y": 120}, {"id": "coin", "x": 430, "y": 80}, {"id": "ply2d_vehicle", "x": 350, "y": 160}],
            [{"id": "rocket", "x": 470, "y": 70}, {"id": "star", "x": 90, "y": 40}, {"id": "ply2d_building", "x": 340, "y": 140}],
        ],
    }[mode]

    actor_xy = (180.0, 230.0) if mode != "3B" else (200.0, 240.0)
    for i, line in enumerate(lines[:3]):
        start = i * duration_each
        end = start + duration_each
        extra = {}
        if mode == "3C":
            extra["infographic"] = {
                "bars": [0.35 + 0.2 * i, 0.55, 0.25 + 0.15 * i],
                "counter": 12 + i * 17,
                "callout": line,
            }
        if mode == "3D":
            extra["layers"] = [
                {"id": "bg", "depth": 0.35, "prop": "cloud"},
                {"id": "mid", "depth": 0.65, "prop": "house"},
                {"id": "fg", "depth": 1.0, "prop": "hero"},
            ]
        beats.append(_beat(f"beat_{i+1:02d}", start, end, line, poses[i], prop_sets[i], actor_xy, extra))

    title = prompt or {
        "3A": "Stickman Explainer",
        "3B": "Storytime Sketsa",
        "3C": "Motion Infographic",
        "3D": "2.5D Showcase",
    }[mode]

    timeline = {
        "version": 1,
        "mode": mode,
        "title": title,
        "width": width,
        "height": height,
        "fps": fps,
        "duration": 6.0,
        "background": "#f8f6ee" if hand_drawn else "#f8fafc",
        "camera": {
            "framing": "medium",
            "shake": 0.0,
            "parallax": mode == "3D",
            "style": "onetake" if onetake else "standard",
        },
        "audio": {"bed": "synth", "mode": improve.get("audio", "3-Layer Lengkap")},
        "improve": improve,
        "blender_handoff": {"enabled": mode == "3D", "status": "stub"},
        "visual_layer": visual,
        "visual_style": visual_style,
        "camera_style": camera_style,
        "hand_drawn": hand_drawn,
        "ply2d": use_ply2d,
        "ply2d_angles": [i * 45.0 for i in range(8)] if use_ply2d else [],
        "scenes": [
            {
                "id": "scene_01",
                "start": 0.0,
                "end": 6.0,
                "transition": improve.get("transition", "Panel Halus"),
                "beats": beats,
            }
        ],
    }
    if onetake:
        timeline["onetake"] = {"waypoints": default_waypoints(timeline)}
        timeline["camera"]["waypoints"] = timeline["onetake"]["waypoints"]
    return timeline


def shotlist(timeline: dict) -> list[dict]:
    shots = []
    for scene in timeline.get("scenes") or []:
        for beat in scene.get("beats") or []:
            actors = beat.get("actors") or [{}]
            shots.append(
                {
                    "beat": beat.get("id"),
                    "start": beat.get("start"),
                    "end": beat.get("end"),
                    "dialogue": beat.get("dialogue"),
                    "pose": actors[0].get("pose"),
                    "props": [p.get("id") if isinstance(p, dict) else p for p in (beat.get("props") or [])],
                    "camera": (beat.get("camera") or {}).get("framing", "medium"),
                    "angle": "eye-level 3/4",
                }
            )
    return shots
