"""Deterministic 3D shot choreography for Muse7 production modes."""
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from studio.contracts import CameraSpec
from studio.presets import load_camera_grammar
from studio.vfx_director import (
    is_calm_beat,
    is_impact_beat,
    sanitize_camera_move,
    smooth_opposing_zoom,
)

SHOT_SIZES: Tuple[str, ...] = ("ews", "ws", "mws", "ms", "mcu", "cu", "ecu", "macro")
CAMERA_ANGLES: Tuple[str, ...] = (
    "frontal",
    "three_quarter_left",
    "three_quarter_right",
    "profile",
    "ots",
    "reverse_shot",
    "low_angle",
    "high_angle",
    "top_down",
    "dutch",
    "pov",
)
CAMERA_HEIGHTS: Tuple[str, ...] = ("eye_level", "low", "high", "overhead", "ground_level")
LENS_MM_CHOICES: Tuple[int, ...] = (24, 35, 50, 85, 100)
AXIS_SIDES: Tuple[str, ...] = ("left_to_right", "right_to_left", "neutral")
BEAT_INTENSITIES: Tuple[str, ...] = ("calm", "build", "impact", "climax", "release")

_SHOT_SIZE_LABEL = {
    "ews": "extreme wide establishing shot",
    "ws": "wide shot",
    "mws": "medium-wide shot",
    "ms": "medium shot",
    "mcu": "medium close-up",
    "cu": "close-up",
    "ecu": "extreme close-up",
    "macro": "macro insert shot",
}
_ANGLE_LABEL = {
    "frontal": "frontal camera",
    "three_quarter_left": "three-quarter left camera",
    "three_quarter_right": "three-quarter right camera",
    "profile": "strict profile camera",
    "ots": "over-the-shoulder camera",
    "reverse_shot": "reverse-shot camera",
    "low_angle": "low-angle camera looking up",
    "high_angle": "high-angle camera looking down",
    "top_down": "90-degree top-down camera",
    "dutch": "controlled dutch-angle camera",
    "pov": "point-of-view camera",
}
_HEIGHT_LABEL = {
    "eye_level": "eye-level height",
    "low": "low camera height",
    "high": "high camera height",
    "overhead": "overhead camera height",
    "ground_level": "ground-level camera height",
}
_PHASE_GRAMMAR: Dict[str, Tuple[Tuple[str, str, str, int, str], ...]] = {
    "setup": (
        ("ws", "three_quarter_left", "eye_level", 35, "calm"),
        ("mws", "low_angle", "low", 24, "build"),
        ("ws", "three_quarter_right", "eye_level", 35, "calm"),
        ("mws", "high_angle", "high", 35, "calm"),
    ),
    "travel_or_process": (
        ("mws", "profile", "eye_level", 35, "build"),
        ("ms", "ots", "eye_level", 50, "build"),
        ("mws", "pov", "eye_level", 24, "build"),
        ("ms", "three_quarter_left", "eye_level", 35, "build"),
    ),
    "action": (
        ("ms", "low_angle", "low", 35, "build"),
        ("cu", "dutch", "eye_level", 50, "build"),
        ("macro", "pov", "eye_level", 100, "build"),
        ("mcu", "three_quarter_right", "low", 50, "build"),
    ),
    "dialogue": (
        ("mcu", "three_quarter_left", "eye_level", 50, "calm"),
        ("ms", "ots", "eye_level", 50, "calm"),
        ("cu", "reverse_shot", "eye_level", 85, "calm"),
        ("mws", "three_quarter_right", "eye_level", 35, "calm"),
    ),
    "impact": (
        ("cu", "low_angle", "low", 50, "impact"),
        ("ecu", "dutch", "low", 85, "climax"),
        ("macro", "pov", "ground_level", 100, "impact"),
        ("ms", "high_angle", "high", 35, "impact"),
    ),
    "climax": (
        ("ecu", "low_angle", "low", 85, "climax"),
        ("cu", "dutch", "eye_level", 50, "climax"),
        ("macro", "pov", "ground_level", 100, "climax"),
        ("mcu", "reverse_shot", "eye_level", 85, "climax"),
    ),
    "reaction": (
        ("cu", "reverse_shot", "eye_level", 85, "release"),
        ("mcu", "three_quarter_right", "eye_level", 50, "release"),
        ("cu", "high_angle", "high", 50, "release"),
        ("ms", "ots", "eye_level", 50, "calm"),
    ),
    "outro": (
        ("mcu", "three_quarter_left", "eye_level", 50, "release"),
        ("cu", "reverse_shot", "eye_level", 85, "release"),
        ("ms", "high_angle", "high", 35, "calm"),
        ("mws", "three_quarter_right", "eye_level", 35, "release"),
    ),
}
_CARD_FOR_GRAMMAR: Dict[Tuple[str, str], str] = {
    ("cu", "frontal"): "AV001",
    ("mcu", "three_quarter_right"): "AV002",
    ("macro", "frontal"): "AV003",
    ("macro", "pov"): "AV003",
    ("cu", "profile"): "AV006",
    ("mws", "profile"): "AV006",
    ("ms", "profile"): "AV007",
    ("cu", "low_angle"): "AV008",
    ("ms", "low_angle"): "AV008",
    ("cu", "high_angle"): "AV009",
    ("ms", "ots"): "AV010",
    ("mws", "ots"): "AV010",
    ("mcu", "three_quarter_left"): "AV011",
    ("ws", "three_quarter_left"): "AV011",
    ("mcu", "frontal"): "AV018",
    ("cu", "reverse_shot"): "AV010",
    ("ws", "three_quarter_right"): "AV002",
    ("mws", "three_quarter_left"): "AV011",
    ("mws", "low_angle"): "AV008",
    ("ecu", "dutch"): "AV012",
    ("cu", "dutch"): "AV013",
    ("ws", "top_down"): "AV049",
    ("mws", "top_down"): "AV049",
    ("ms", "pov"): "AV028",
    ("mws", "pov"): "AV021",
}
_MOTION_FOR_PHASE: Dict[str, Tuple[str, ...]] = {
    "setup": ("reveal_pull_out", "slow_push_in", "static_hold"),
    "travel_or_process": ("gentle_pan_in", "slow_push_in", "reveal_pull_out"),
    "action": ("crash_zoom_in", "impact_push_in", "gentle_pan_in"),
    "impact": ("crash_zoom_in", "trauma_shake", "impact_push_in"),
    "climax": ("trauma_shake", "crash_zoom_in", "impact_push_in"),
    "reaction": ("static_hold", "slow_push_in", "gentle_pan_in"),
    "outro": ("slow_push_in", "reveal_pull_out", "static_hold"),
    "dialogue": ("slow_push_in", "static_hold", "gentle_pan_in"),
}
_GRAMMAR_MOTION_FALLBACK = {
    "reveal_pull_out": "pull_out_reveal",
    "slow_push_in": "push_in_subtle",
    "static_hold": "static_breathing",
    "whip_pan_right": "pan_right_editorial",
    "whip_pan_left": "pan_left_editorial",
    "gentle_pan_in": "pan_right_editorial",
    "crash_zoom_in": "push_in_subtle",
    "trauma_shake": "subtle_handheld",
    "micro_handheld": "subtle_handheld",
    "impact_push_in": "push_in_subtle",
}


def _default_assets_dir() -> Path:
    return Path(__file__).resolve().parent.parent / "assets"


def _load_json(path: Path) -> Dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return raw if isinstance(raw, dict) else {}


def load_adjustview_cards(assets_dir: Optional[Path] = None) -> Dict[str, Dict[str, Any]]:
    """Load the 108-card AdjustView catalog keyed by card id."""
    root = Path(assets_dir).resolve() if assets_dir is not None else _default_assets_dir()
    raw = _load_json(root / "adjustview_catalog.json")
    cards = raw.get("cards") if isinstance(raw.get("cards"), list) else []
    out: Dict[str, Dict[str, Any]] = {}
    for card in cards:
        if isinstance(card, dict) and card.get("id"):
            out[str(card["id"])] = card
    return out


def load_playbook(assets_dir: Optional[Path] = None) -> Dict[str, Any]:
    """Load cinematography playbook metadata used for camera-function cues."""
    root = Path(assets_dir).resolve() if assets_dir is not None else _default_assets_dir()
    return _load_json(root / "cinematography_playbook.json")


def _scene_camera(scene: Any) -> Dict[str, Any]:
    if isinstance(scene, dict):
        cam = scene.get("camera")
        return cam if isinstance(cam, dict) else {}
    cam_obj = getattr(scene, "camera", None)
    if isinstance(cam_obj, CameraSpec):
        return cam_obj.to_dict()
    if isinstance(cam_obj, dict):
        return cam_obj
    return {}


def _scene_text(scene: Any) -> str:
    if isinstance(scene, dict):
        return " ".join(
            str(scene.get(k) or "")
            for k in ("narration", "visual_prompt", "card_headline", "card_subtext")
        )
    return " ".join(
        str(getattr(scene, k, "") or "")
        for k in ("narration", "visual_prompt", "card_headline", "card_subtext")
    )


def infer_beat_phase(index: int, total: int, scene: Any) -> str:
    """Map a scene onto setup/travel/action/impact/climax/reaction/outro."""
    cam = _scene_camera(scene)
    phase = str(cam.get("process_phase") or "").strip().lower()
    text = _scene_text(scene).lower()
    if str(cam.get("beat_intensity") or "").strip().lower() in BEAT_INTENSITIES:
        intensity = str(cam.get("beat_intensity")).strip().lower()
        if intensity == "climax":
            return "climax"
        if intensity == "impact":
            return "impact"
        if intensity == "release":
            return "reaction" if index < total - 1 else "outro"
    if index <= 0:
        return "setup"
    if index >= max(0, total - 1):
        return "outro"
    if phase == "travel_or_process" or str(cam.get("transition_from_prev") or "") == "travel_bridge":
        return "travel_or_process"
    if any(tok in text for tok in ("klimaks", "climax", "puncak", "reveal")):
        return "climax"
    if phase == "action" or any(tok in text for tok in ("impact", "hantam", "pukul", "ledak", "tabrak")):
        return "impact" if index >= max(1, total - 2) else "action"
    if any(tok in text for tok in ("reaksi", "reaction", "terdiam", "menatap")):
        return "reaction"
    narration = ""
    if isinstance(scene, dict):
        narration = str(scene.get("narration") or "").strip()
    else:
        narration = str(getattr(scene, "narration", "") or "").strip()
    if narration:
        return "dialogue"
    return "travel_or_process" if phase == "travel_or_process" else "setup"


def _axis_from_scene(scene: Any, previous: str) -> str:
    cam = _scene_camera(scene)
    heading = str(cam.get("heading_dir") or "").strip().upper().replace(" ", "")
    if heading in ("L->R", "LEFT_TO_RIGHT"):
        return "left_to_right"
    if heading in ("R->L", "RIGHT_TO_LEFT"):
        return "right_to_left"
    given = str(cam.get("axis_side") or "").strip().lower()
    if given in AXIS_SIDES:
        return given
    if previous in AXIS_SIDES and previous != "neutral":
        return previous
    return "left_to_right"


def _pick_card(shot_size: str, angle: str, cards: Dict[str, Dict[str, Any]]) -> str:
    card_id = _CARD_FOR_GRAMMAR.get((shot_size, angle), "")
    if card_id and card_id in cards:
        return card_id
    if angle == "top_down":
        for cid, card in cards.items():
            if "overhead" in str(card.get("framing") or "") or "top" in str(card.get("label_en") or "").lower():
                return cid
    if shot_size in ("cu", "ecu", "mcu"):
        return "AV018" if "AV018" in cards else next(iter(cards), "")
    return "AV002" if "AV002" in cards else next(iter(cards), "")


def _motion_payload(motion: str, grammar: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    key = motion if motion in grammar else _GRAMMAR_MOTION_FALLBACK.get(motion, "push_in_subtle")
    entry = grammar.get(key) if isinstance(grammar.get(key), dict) else {}
    spec = CameraSpec.from_dict(entry or {"motion": key})
    payload = spec.to_dict()
    payload["motion"] = motion
    return payload


def _is_frontal_eye(angle: str, height: str) -> bool:
    return angle == "frontal" and height in ("", "eye_level")


def plan_shot_sequence(
    scenes: Sequence[Any],
    *,
    mode: str = "ugc",
    improve_mode: str = "auto",
    intensity: str = "brutal",
    framing: str = "standard",
    formula_overrides: Optional[Dict[str, Any]] = None,
    assets_dir: Optional[Path] = None,
) -> List[Dict[str, Any]]:
    """Assign emotion/phase-aware 3D shot choreography across scenes."""
    del mode
    items = list(scenes or [])
    total = len(items)
    grammar = load_camera_grammar(assets_dir=assets_dir)
    cards = load_adjustview_cards(assets_dir=assets_dir)
    playbook = load_playbook(assets_dir=assets_dir)
    functions = playbook.get("camera_functions") if isinstance(playbook.get("camera_functions"), dict) else {}
    manual = str(improve_mode or "auto").strip().lower() == "manual"
    planned: List[Dict[str, Any]] = []
    prev_pair: Optional[Tuple[str, str]] = None
    prev_axis = "left_to_right"
    frontal_count = 0
    max_frontal = max(0, int(total * 0.35))

    for idx, scene in enumerate(items):
        cam_in = _scene_camera(scene)
        phase = infer_beat_phase(idx, total, scene)
        options = _PHASE_GRAMMAR.get(phase) or _PHASE_GRAMMAR["setup"]
        if framing == "faceless_topdown" and phase == "setup":
            chosen = ("ws", "top_down", "overhead", 24, "calm")
        else:
            chosen = options[idx % len(options)]
            for offset in range(len(options)):
                cand = options[(idx + offset) % len(options)]
                pair = (cand[1], cand[0])
                if prev_pair is not None and pair == prev_pair:
                    continue
                if _is_frontal_eye(cand[1], cand[2]) and frontal_count >= max_frontal:
                    continue
                chosen = cand
                break
        shot_size, angle, height, lens_mm, beat_intensity = chosen
        if intensity == "subtle" and angle == "dutch":
            angle = "three_quarter_right"
        if intensity == "cinematic" and shot_size == "macro" and phase not in ("impact", "climax"):
            shot_size = "cu"

        cut_marker = str(cam_in.get("cut_marker") or "").strip()
        axis = _axis_from_scene(scene, prev_axis)
        if (
            not cut_marker
            and prev_axis in ("left_to_right", "right_to_left")
            and axis in ("left_to_right", "right_to_left")
            and axis != prev_axis
        ):
            axis = prev_axis

        motions = _MOTION_FOR_PHASE.get(phase) or ("slow_push_in",)
        motion = motions[idx % len(motions)]
        if idx > 0 and planned and planned[-1].get("motion") == motion and len(motions) > 1:
            motion = motions[(idx + 1) % len(motions)]
        scene_beat = {
            "role": phase,
            "beat_intensity": beat_intensity,
            "narration": _scene_text(scene),
            "camera": cam_in,
        }
        if not is_impact_beat(scene_beat):
            motion = sanitize_camera_move(motion, scene_beat)
        if planned:
            motion = smooth_opposing_zoom(str(planned[-1].get("motion") or ""), motion)
            motion = sanitize_camera_move(motion, scene_beat)

        payload = _motion_payload(motion, grammar)
        if manual:
            preserved = dict(cam_in)
            if not preserved.get("motion"):
                preserved.update({k: payload[k] for k in payload if k not in preserved or preserved.get(k) in (None, "")})
            for key in (
                "shot_size",
                "camera_angle",
                "camera_height",
                "lens_mm",
                "axis_side",
                "adjustview_card_id",
                "beat_intensity",
            ):
                if cam_in.get(key) not in (None, "", 0):
                    preserved[key] = cam_in[key]
            if not preserved.get("motion"):
                preserved["motion"] = payload["motion"]
            planned.append(preserved)
            prev_pair = (
                str(preserved.get("camera_angle") or ""),
                str(preserved.get("shot_size") or ""),
            )
            prev_axis = str(preserved.get("axis_side") or prev_axis)
            if _is_frontal_eye(str(preserved.get("camera_angle") or ""), str(preserved.get("camera_height") or "")):
                frontal_count += 1
            continue

        card_id = str(cam_in.get("adjustview_card_id") or "") or _pick_card(shot_size, angle, cards)
        payload.update(
            {
                "shot_size": shot_size,
                "camera_angle": angle,
                "camera_height": height,
                "lens_mm": int(lens_mm),
                "axis_side": axis,
                "adjustview_card_id": card_id,
                "beat_intensity": beat_intensity,
            }
        )
        if str(cam_in.get("motion") or "").strip():
            payload["motion"] = str(cam_in.get("motion")).strip()
            for mk in (
                "zoom_start",
                "zoom_end",
                "pan_x_start",
                "pan_x_end",
                "pan_y_start",
                "pan_y_end",
                "roll_deg",
            ):
                if cam_in.get(mk) not in (None, ""):
                    payload[mk] = cam_in[mk]
        if formula_overrides and idx == 0 and formula_overrides.get("opening_camera"):
            open_key = str(formula_overrides.get("opening_camera") or "")
            if open_key in grammar:
                opened = CameraSpec.from_dict(grammar[open_key]).to_dict()
                for mk in (
                    "motion",
                    "zoom_start",
                    "zoom_end",
                    "pan_x_start",
                    "pan_x_end",
                    "pan_y_start",
                    "pan_y_end",
                    "roll_deg",
                ):
                    payload[mk] = opened[mk]
        func = functions.get(str(payload.get("motion") or "")) if isinstance(functions, dict) else None
        if isinstance(func, dict) and func.get("dramatic_function"):
            payload["dramatic_function"] = func.get("dramatic_function")
        planned.append(payload)
        prev_pair = (angle, shot_size)
        prev_axis = axis
        if _is_frontal_eye(angle, height):
            frontal_count += 1
    if not manual and total >= 6:
        _ensure_coverage(planned, cards)
    return planned


def _ensure_coverage(planned: List[Dict[str, Any]], cards: Dict[str, Dict[str, Any]]) -> None:
    """Force insert, reaction, and height variety on multi-shot auto plans."""
    if not planned:
        return
    sizes = {str(item.get("shot_size") or "") for item in planned}
    angles = {str(item.get("camera_angle") or "") for item in planned}
    heights = {str(item.get("camera_height") or "") for item in planned}
    if "macro" not in sizes and "ecu" not in sizes:
        idx = min(len(planned) - 2, max(1, len(planned) // 2))
        planned[idx]["shot_size"] = "macro"
        planned[idx]["camera_angle"] = "pov"
        planned[idx]["camera_height"] = "ground_level"
        planned[idx]["lens_mm"] = 100
        planned[idx]["adjustview_card_id"] = _pick_card("macro", "pov", cards)
        planned[idx]["beat_intensity"] = planned[idx].get("beat_intensity") or "build"
    if "ots" not in angles and "reverse_shot" not in angles:
        idx = min(len(planned) - 2, max(1, (len(planned) // 3)))
        if str(planned[idx].get("shot_size") or "") == "macro":
            idx = min(len(planned) - 2, idx + 1)
        planned[idx]["shot_size"] = planned[idx].get("shot_size") or "ms"
        if planned[idx]["shot_size"] in ("macro", "ecu"):
            planned[idx]["shot_size"] = "ms"
        planned[idx]["camera_angle"] = "ots"
        planned[idx]["camera_height"] = "eye_level"
        planned[idx]["lens_mm"] = 50
        planned[idx]["adjustview_card_id"] = _pick_card(str(planned[idx]["shot_size"]), "ots", cards)
    if heights and heights <= {"eye_level", ""}:
        planned[0]["camera_angle"] = "low_angle" if planned[0].get("camera_angle") == "frontal" else planned[0].get("camera_angle")
        planned[0]["camera_height"] = "low"
        if len(planned) > 2:
            planned[-2]["camera_height"] = "high"
            if str(planned[-2].get("camera_angle") or "") in ("", "frontal"):
                planned[-2]["camera_angle"] = "high_angle"


def format_camera_prompt_directive(cam: Any, assets_dir: Optional[Path] = None) -> str:
    """Build a concrete image+video camera blocking string from a CameraSpec or dict."""
    data = cam.to_dict() if isinstance(cam, CameraSpec) else (cam if isinstance(cam, dict) else {})
    shot_size = str(data.get("shot_size") or "").strip()
    angle = str(data.get("camera_angle") or "").strip()
    height = str(data.get("camera_height") or "").strip()
    try:
        lens_mm = int(data.get("lens_mm") or 0)
    except (TypeError, ValueError):
        lens_mm = 0
    axis = str(data.get("axis_side") or "").strip()
    card_id = str(data.get("adjustview_card_id") or "").strip()
    motion = str(data.get("motion") or "").strip()
    parts: List[str] = []
    if shot_size:
        parts.append(_SHOT_SIZE_LABEL.get(shot_size, shot_size.replace("_", " ")))
    if angle:
        parts.append(_ANGLE_LABEL.get(angle, angle.replace("_", " ")))
    if height:
        parts.append(_HEIGHT_LABEL.get(height, height.replace("_", " ")))
    if lens_mm > 0:
        parts.append(f"{lens_mm}mm lens")
    if axis:
        parts.append(f"screen axis {axis.replace('_', ' ')}")
    if motion:
        parts.append(f"motivated camera move {motion.replace('_', ' ')}")
    parts.append("foreground depth with gentle background bokeh")
    parts.append("rim light separating the subject from the background")
    if card_id:
        cards = load_adjustview_cards(assets_dir=assets_dir)
        card = cards.get(card_id) or {}
        cue = str(card.get("prompt_cue") or "").strip()
        if cue:
            parts.append(f"AdjustView {card_id}: {cue}")
    return ", ".join(parts)


def apply_shot_plan_to_scenes(
    scenes: Sequence[Dict[str, Any]],
    plan: Sequence[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Merge planned camera fields onto scene dicts without dropping continuity keys."""
    out: List[Dict[str, Any]] = []
    for idx, scene in enumerate(scenes):
        sc = dict(scene)
        cam = dict(sc.get("camera") or {}) if isinstance(sc.get("camera"), dict) else {}
        if idx < len(plan) and isinstance(plan[idx], dict):
            for key, val in plan[idx].items():
                if val in (None, ""):
                    continue
                cam[key] = val
        sc["camera"] = cam
        out.append(sc)
    return out
