"""CPU-safe motivated camera dynamics, pacing, transitions, and color grade."""
from typing import Any, Dict, List, Optional, Sequence, Tuple

from studio.presets import load_color_grade

INTENSITY_SCALE: Dict[str, float] = {"brutal": 1.0, "cinematic": 0.62, "subtle": 0.34}
# Auto-mode camera travel is ~45% slower than the previous frantic defaults.
MOTION_SPEED_SCALE: float = 0.55
TTS_BREATHING_PAUSE_SEC: float = 0.42
SHAKE_DECAY_SEC: float = 0.35
SHAKE_MAX_SEC: float = 0.45
DIALOGUE_SHOT_FLOOR_SEC: float = 2.0
DIALOGUE_SHOT_CEIL_SEC: float = 3.5
INSERT_SHOT_FLOOR_SEC: float = 1.4
INSERT_SHOT_CEIL_SEC: float = 2.0
IMPACT_MONTAGE_FLOOR_SEC: float = 0.85
SHAKE_MOVES = frozenset({"trauma_shake", "micro_handheld"})
CALM_ROLES = frozenset(
    {
        "intro",
        "setup",
        "beat",
        "dialogue",
        "narration",
        "establishing",
        "reaction",
        "outro",
        "travel_or_process",
        "shot_start",
        "shot_end",
        "cel_step",
    }
)
IMPACT_TOKENS = (
    "impact",
    "climax",
    "ledak",
    "ledakan",
    "explosion",
    "explode",
    "hantam",
    "pukul",
    "tabrak",
    "hit",
    "blast",
)
ZOOM_IN_MOVES = frozenset(
    {"crash_zoom_in", "slow_push_in", "impact_push_in", "gentle_pan_in", "drift_up_charge"}
)
ZOOM_OUT_MOVES = frozenset({"reveal_pull_out"})
MOTIVATED_MOVES: Tuple[str, ...] = (
    "static_hold",
    "micro_handheld",
    "crash_zoom_in",
    "trauma_shake",
    "whip_pan_left",
    "whip_pan_right",
    "slow_push_in",
    "reveal_pull_out",
    "drift_up_charge",
    "gentle_pan_in",
    "impact_push_in",
)
MOTIVATED_TRANSITIONS: Tuple[str, ...] = (
    "none",
    "wipeleft",
    "wiperight",
    "slideleft",
    "slideright",
    "slideup",
    "smoothleft",
    "smoothright",
    "zoomin",
    "fadeblack",
    "fadewhite",
    "fade",
)
_CALM_MOVES: Tuple[str, ...] = ("slow_push_in", "gentle_pan_in", "static_hold", "reveal_pull_out")
_PHASE_MOVES: Dict[str, Tuple[str, ...]] = {
    "intro": ("reveal_pull_out", "slow_push_in", "static_hold"),
    "setup": ("reveal_pull_out", "slow_push_in", "static_hold"),
    "beat": ("slow_push_in", "gentle_pan_in", "static_hold", "reveal_pull_out"),
    "dialogue": ("slow_push_in", "static_hold", "gentle_pan_in"),
    "action": ("crash_zoom_in", "impact_push_in", "gentle_pan_in"),
    "impact": ("trauma_shake", "crash_zoom_in", "impact_push_in"),
    "climax": ("trauma_shake", "crash_zoom_in", "impact_push_in"),
    "outro": ("slow_push_in", "static_hold", "reveal_pull_out"),
    "reaction": ("static_hold", "slow_push_in", "gentle_pan_in"),
}
_PHASE_TRANSITIONS: Dict[str, Tuple[str, ...]] = {
    "intro": ("none",),
    "setup": ("smoothleft", "slideup"),
    "beat": ("smoothleft", "slideup", "smoothright"),
    "dialogue": ("smoothleft", "slideup"),
    "action": ("smoothleft", "slideup"),
    "impact": ("none", "fadewhite"),
    "climax": ("fadewhite", "none"),
    "reaction": ("smoothleft", "fade", "slideup"),
    "outro": ("fade", "fadeblack"),
}
_STYLE_GRADE = {
    "cyber-forensics": "cyber_cool",
    "chalk-doodle": "chalk_matte",
    "paper-comic": "paper_warm",
    "retro-console": "retro_crt",
    "line-diagram": "diagram_crisp",
    "clay-diorama": "clay_soft",
    "micro-drama": "drama_chiaroscuro",
    "warm-documentary": "doc_golden",
    "impasto-storybook": "impasto_rich",
    "editorial-map": "map_archival",
}


def intensity_scale(intensity: str) -> float:
    return float(INTENSITY_SCALE.get(str(intensity or "brutal").strip().lower(), 1.0))


def motion_speed_scale(intensity: str = "brutal") -> float:
    """Return intensity-scaled camera travel; auto defaults stay ~45% slower than legacy."""
    return float(intensity_scale(intensity) * MOTION_SPEED_SCALE)


def pick_color_grade_id(style_preset: str = "", mood: str = "") -> str:
    mood_l = str(mood or "").strip().lower()
    if mood_l in ("dramatic", "tense"):
        return "drama_chiaroscuro"
    if mood_l in ("cute_wholesome", "funny_absurd"):
        return "paper_warm"
    return _STYLE_GRADE.get(str(style_preset or "").strip(), "doc_golden")


def _beat_blob(beat: Dict[str, Any]) -> str:
    parts = [
        str(beat.get("role") or ""),
        str(beat.get("beat_intensity") or ""),
        str(beat.get("process_phase") or ""),
        str(beat.get("narration") or ""),
        str(beat.get("visual_prompt") or ""),
        str(beat.get("camera_move") or ""),
        str(beat.get("shot_size") or ""),
    ]
    cam = beat.get("camera") if isinstance(beat.get("camera"), dict) else {}
    parts.extend(
        str(cam.get(k) or "")
        for k in ("beat_intensity", "process_phase", "shot_size", "motion")
    )
    return " ".join(parts).lower()


def is_impact_beat(beat: Dict[str, Any]) -> bool:
    """True only for explosion/hit/climax beats that may use a short shake burst."""
    intensity = str(beat.get("beat_intensity") or "").strip().lower()
    role = str(beat.get("role") or "").strip().lower()
    cam = beat.get("camera") if isinstance(beat.get("camera"), dict) else {}
    cam_intensity = str(cam.get("beat_intensity") or "").strip().lower()
    if intensity in ("impact", "climax") or cam_intensity in ("impact", "climax"):
        return True
    if role in ("impact", "climax"):
        return True
    process = str(beat.get("process_phase") or cam.get("process_phase") or "").strip().lower()
    visual = str(beat.get("visual_prompt") or "").lower()
    blob = f"{role} {process} {visual} {str(beat.get('narration') or '').lower()}"
    strong = ("ledak", "ledakan", "explosion", "explode", "hantam", "pukul", "tabrak", "blast")
    return any(tok in blob for tok in strong)


def is_insert_beat(beat: Dict[str, Any]) -> bool:
    shot_size = str(beat.get("shot_size") or "").strip().lower()
    cam = beat.get("camera") if isinstance(beat.get("camera"), dict) else {}
    if not shot_size:
        shot_size = str(cam.get("shot_size") or "").strip().lower()
    role = str(beat.get("role") or "").strip().lower()
    return shot_size in ("macro", "ecu") or role in ("reaction", "insert")


def is_calm_beat(beat: Dict[str, Any]) -> bool:
    """Dialogue, narration, establishing, setup, and other non-impact beats stay shake-free."""
    if is_impact_beat(beat):
        return False
    role = str(beat.get("role") or "").strip().lower()
    intensity = str(beat.get("beat_intensity") or "").strip().lower()
    if intensity in ("calm", "release", "build", ""):
        return True
    if role in CALM_ROLES or role in ("", "beat"):
        return True
    narration = str(beat.get("narration") or "").strip()
    return bool(narration)


def shot_duration_floor_sec(beat: Dict[str, Any]) -> float:
    if is_impact_beat(beat) and str(beat.get("role") or "").strip().lower() in ("impact", "climax", "action"):
        return IMPACT_MONTAGE_FLOOR_SEC
    if is_insert_beat(beat):
        return INSERT_SHOT_FLOOR_SEC
    return DIALOGUE_SHOT_FLOOR_SEC


def shot_duration_ceil_sec(beat: Dict[str, Any]) -> float:
    if is_insert_beat(beat) and not is_impact_beat(beat):
        return INSERT_SHOT_CEIL_SEC
    if is_impact_beat(beat):
        return INSERT_SHOT_CEIL_SEC
    return DIALOGUE_SHOT_CEIL_SEC


def transition_duration_sec(transition: str, *, fps: int = 24) -> float:
    name = str(transition or "none").strip().lower()
    fps_i = max(1, int(fps))
    if name in ("", "none"):
        return 0.0
    if name == "fadewhite":
        return 0.12
    if name in ("fade", "fadeblack", "dissolve"):
        return 0.30
    if name in ("smoothleft", "smoothright", "slideup", "slideleft", "slideright"):
        return 0.26
    return max(2.0 / float(fps_i), 0.22)


def zoom_direction(move: str) -> str:
    name = str(move or "").strip()
    if name in ZOOM_IN_MOVES:
        return "in"
    if name in ZOOM_OUT_MOVES:
        return "out"
    return "neutral"


def sanitize_camera_move(move: str, beat: Dict[str, Any], *, fallback: str = "slow_push_in") -> str:
    """Strip shake from calm/dialogue beats; keep decaying trauma only on true impact."""
    name = str(move or fallback).strip() or fallback
    if is_impact_beat(beat):
        if name == "micro_handheld":
            return "trauma_shake"
        return name if name in MOTIVATED_MOVES else fallback
    if name in SHAKE_MOVES or name in ("whip_pan_left", "whip_pan_right", "crash_zoom_in"):
        calm = _CALM_MOVES[0]
        return calm if calm != name else "static_hold"
    return name if name in MOTIVATED_MOVES else fallback


def smooth_opposing_zoom(prev_move: str, move: str) -> str:
    """Avoid zoom-in hard-cutting into zoom-out (or the reverse) on consecutive shots."""
    prev_dir = zoom_direction(prev_move)
    curr_dir = zoom_direction(move)
    if prev_dir in ("in", "out") and curr_dir in ("in", "out") and prev_dir != curr_dir:
        return "static_hold" if str(prev_move) != "static_hold" else "gentle_pan_in"
    return move


def apply_comfort_pacing(
    schedule: Sequence[Dict[str, Any]],
    *,
    improve_mode: str = "auto",
) -> List[Dict[str, Any]]:
    """Raise auto-mode shot durations to readable floors without rewriting manual plans."""
    items = [dict(beat) for beat in schedule]
    if str(improve_mode or "auto").strip().lower() == "manual":
        return items
    for beat in items:
        floor = shot_duration_floor_sec(beat)
        raw = float(beat.get("duration_sec") or 0.0)
        if raw <= 0.0:
            raw = floor
        paced = max(floor, raw)
        # Impact montage may stay under 1.2s; every other beat must clear 1.2s.
        if not is_impact_beat(beat):
            paced = max(paced, 1.2)
        beat["duration_sec"] = round(paced, 3)
        beat["duration_floor_sec"] = floor
        beat["tts_breathing_pause_sec"] = TTS_BREATHING_PAUSE_SEC
    return items


def plan_beat_vfx(
    schedule: Sequence[Dict[str, Any]],
    *,
    improve_mode: str = "auto",
    intensity: str = "brutal",
    style_preset: str = "",
    mood: str = "",
) -> List[Dict[str, Any]]:
    """Annotate a beat schedule with motivated motion, transitions, grade, hit-stop, and flash."""
    items = [dict(beat) for beat in schedule]
    if str(improve_mode or "auto").strip().lower() != "auto":
        return items
    grade_id = pick_color_grade_id(style_preset, mood)
    prev_moves: List[str] = []
    n = len(items)
    for idx, beat in enumerate(items):
        role = str(beat.get("role") or "beat")
        intensity_tag = str(beat.get("beat_intensity") or "")
        impact = is_impact_beat(beat)
        calm = is_calm_beat(beat)
        narration = str(beat.get("narration") or "").strip()
        if idx == 0:
            phase = "intro"
        elif idx == n - 1:
            phase = "outro"
        elif impact:
            phase = intensity_tag if intensity_tag in ("impact", "climax") else (
                role if role in ("impact", "climax") else "impact"
            )
        elif narration or role in ("dialogue", "narration"):
            phase = "dialogue"
        elif role in _PHASE_MOVES:
            phase = role
        else:
            phase = "beat"
        if calm and phase in ("action", "impact", "climax") and not impact:
            phase = "dialogue" if narration else "beat"
        moves = _PHASE_MOVES.get(phase) or _PHASE_MOVES["beat"]
        if calm:
            moves = tuple(m for m in moves if m not in SHAKE_MOVES) or _CALM_MOVES
        move = moves[idx % len(moves)]
        if len(prev_moves) >= 2 and prev_moves[-1] == move and prev_moves[-2] == move:
            move = moves[(idx + 1) % len(moves)]
        if prev_moves and prev_moves[-1] == move and len(moves) > 1:
            move = moves[(idx + 1) % len(moves)]
        move = sanitize_camera_move(move, beat)
        if prev_moves:
            move = smooth_opposing_zoom(prev_moves[-1], move)
            move = sanitize_camera_move(move, beat)
            if move == prev_moves[-1]:
                for cand in list(moves) + list(_CALM_MOVES) + ["static_hold", "gentle_pan_in", "slow_push_in"]:
                    alt = sanitize_camera_move(cand, beat)
                    alt = smooth_opposing_zoom(prev_moves[-1], alt)
                    alt = sanitize_camera_move(alt, beat)
                    if alt != prev_moves[-1]:
                        move = alt
                        break
        trans_opts = _PHASE_TRANSITIONS.get(phase) or ("smoothleft", "slideup")
        if idx == 0:
            transition = "none"
        elif impact:
            transition = trans_opts[idx % len(trans_opts)]
        elif idx == n - 1 or phase == "outro":
            transition = "fade"
        else:
            transition = trans_opts[idx % len(trans_opts)]
        dramatic = impact
        beat["camera_move"] = move
        beat["transition_in"] = transition
        beat["transition_dur_sec"] = transition_duration_sec(transition)
        beat["color_grade_id"] = grade_id
        beat["hit_stop_frames"] = 3 if dramatic and intensity != "subtle" else (2 if dramatic else 0)
        beat["impact_flash"] = bool(dramatic)
        beat["film_grain"] = bool(dramatic or intensity == "brutal")
        beat["vignette"] = bool(dramatic)
        # Keep cel pose-flipping readable: never boost calm dialogue to on_1s.
        if phase == "climax" and impact:
            beat["cadence_boost"] = "on_2s"
        elif phase in ("action", "impact") and impact:
            beat["cadence_boost"] = "on_2s"
        else:
            beat["cadence_boost"] = ""
        if impact:
            beat["duration_weight"] = 0.92 if intensity == "brutal" else 0.96
        elif phase in ("intro", "setup", "reaction", "outro", "dialogue"):
            beat["duration_weight"] = 1.18
        else:
            beat["duration_weight"] = 1.08
        floor = shot_duration_floor_sec(beat)
        raw_dur = float(beat.get("duration_sec") or 0.0)
        if raw_dur > 0.0:
            beat["duration_sec"] = round(max(raw_dur, floor) if not impact else max(raw_dur, IMPACT_MONTAGE_FLOOR_SEC), 3)
        beat["duration_floor_sec"] = floor
        beat["tts_breathing_pause_sec"] = TTS_BREATHING_PAUSE_SEC
        beat["shake_burst_sec"] = SHAKE_DECAY_SEC if move == "trauma_shake" else 0.0
        prev_moves.append(move)
    return items


def build_beat_camera_filter(
    camera_move: str,
    width: int,
    height: int,
    n_frames: int,
    fps: int,
    *,
    intensity: str = "brutal",
) -> str:
    """Build a 1-thread perspective camera filter without zoompan."""
    w = int(width)
    h = int(height)
    frames = max(1, int(n_frames))
    fps_i = max(1, int(fps))
    denom = max(1, frames - 1)
    scale = motion_speed_scale(intensity)
    u = f"min(in/{denom}\\,1)"
    p = f"(0.5-0.5*cos(PI*{u}))"
    breathe = f"sin(2*PI*in/{max(1.0, fps_i * 4.4):.3f})"
    decay_frames = max(1.0, fps_i * SHAKE_DECAY_SEC)
    shake_gate = f"lt(in\\,{max(1, int(round(fps_i * SHAKE_MAX_SEC)))})"
    shake_decay = f"({shake_gate}*exp(-in/{decay_frames:.3f}))"
    shake_x = f"({0.016 * scale:.4f}*{shake_decay}*sin(2*PI*in*7/{fps_i}))"
    shake_y = f"({0.012 * scale:.4f}*{shake_decay}*cos(2*PI*in*9/{fps_i}))"
    hand_x = f"({0.004 * scale:.4f}*sin(2*PI*in/{max(2.0, fps_i * 1.4):.3f}))"
    hand_y = f"({0.003 * scale:.4f}*cos(2*PI*in/{max(2.0, fps_i * 1.6):.3f}))"

    move = str(camera_move or "slow_push_in").strip()
    if move == "reveal_pull_out":
        z_expr = f"(1.08-{0.055 * scale:.4f}*{p})"
        rx_expr = "0.5"
        ry_expr = f"clip(0.5+{0.04 * scale:.4f}*{breathe}\\,0\\,1)"
    elif move == "drift_up_charge":
        z_expr = f"(1.02+{0.045 * scale:.4f}*{p})"
        rx_expr = "0.5"
        ry_expr = f"clip(0.62-{0.28 * scale:.4f}*{p}\\,0\\,1)"
    elif move == "gentle_pan_in":
        z_expr = f"(1.03+{0.035 * scale:.4f}*{p})"
        rx_expr = f"clip(0.5+{0.12 * scale:.4f}*sin(PI*{u})\\,0\\,1)"
        ry_expr = "0.42"
    elif move in ("impact_push_in", "crash_zoom_in"):
        ease_out = f"(1-(1-{u})*(1-{u}))"
        punch = 0.09 * scale if move == "crash_zoom_in" else 0.055 * scale
        z_expr = f"(1.00+{punch:.4f}*{ease_out})"
        rx_expr = "0.5"
        ry_expr = "0.38"
    elif move == "whip_pan_left":
        z_expr = f"(1.04+{0.025 * scale:.4f}*{p})"
        rx_expr = f"clip(0.62-{0.22 * scale:.4f}*{p}\\,0\\,1)"
        ry_expr = "0.48"
    elif move == "whip_pan_right":
        z_expr = f"(1.04+{0.025 * scale:.4f}*{p})"
        rx_expr = f"clip(0.38+{0.22 * scale:.4f}*{p}\\,0\\,1)"
        ry_expr = "0.48"
    elif move == "trauma_shake":
        z_expr = f"(1.05+{0.02 * scale:.4f}*{p})"
        rx_expr = f"clip(0.5+{shake_x}\\,0\\,1)"
        ry_expr = f"clip(0.44+{shake_y}\\,0\\,1)"
    elif move == "micro_handheld":
        z_expr = f"(1.03+{0.018 * scale:.4f}*{p})"
        rx_expr = f"clip(0.5+{hand_x}\\,0\\,1)"
        ry_expr = f"clip(0.45+{hand_y}\\,0\\,1)"
    elif move == "static_hold":
        z_expr = f"(1.00+{0.010 * scale:.4f}*{breathe})"
        rx_expr = "0.5"
        ry_expr = "0.45"
    else:
        z_expr = f"(1.00+{0.044 * scale:.4f}*{p})"
        rx_expr = "0.5"
        ry_expr = f"clip(0.38+{0.03 * scale:.4f}*{breathe}\\,0\\,1)"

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


def build_color_grade_filter(
    grade_id: str = "doc_golden",
    *,
    mood: str = "",
    beat_intensity: str = "",
    film_grain: bool = False,
    vignette: bool = False,
    impact_flash: bool = False,
    assets_dir: Optional[Any] = None,
) -> str:
    """Build eq/colorbalance/noise/vignette chain for one beat."""
    try:
        grade = load_color_grade(grade_id, assets_dir=assets_dir)
    except (KeyError, ValueError, FileNotFoundError):
        grade = {"contrast": 1.05, "saturation": 1.06, "brightness": 0.0, "gamma": 1.0}
    contrast = float(grade.get("contrast", 1.0))
    saturation = float(grade.get("saturation", 1.0))
    brightness = float(grade.get("brightness", 0.0))
    gamma = float(grade.get("gamma", 1.0))
    mood_l = str(mood or "").strip().lower()
    if mood_l == "dramatic":
        contrast += 0.04
        brightness -= 0.02
    elif mood_l == "tense":
        saturation -= 0.04
        brightness -= 0.015
    parts = [
        f"eq=contrast={contrast:.3f}:saturation={saturation:.3f}:brightness={brightness:.3f}:gamma={gamma:.3f}"
    ]
    if str(beat_intensity or "") in ("impact", "climax") or mood_l in ("dramatic", "tense"):
        parts.append("colorbalance=rs=0.04:gs=-0.01:bs=-0.03:rm=0.02:bm=-0.02")
    elif mood_l == "cute_wholesome":
        parts.append("colorbalance=rs=0.03:gs=0.01:bs=-0.02")
    if impact_flash:
        parts.append("eq=brightness=0.28:enable='between(n,0,1)'")
    if film_grain:
        parts.append("noise=alls=3:allf=t")
    if vignette:
        parts.append("vignette=PI/5")
    parts.append("format=yuv420p")
    return ",".join(parts)


def build_hit_stop_filter(hit_stop_frames: int, fps: int) -> str:
    """Hold the first impact frames briefly without a long freeze."""
    frames = max(0, min(4, int(hit_stop_frames)))
    if frames <= 0:
        return ""
    hold = frames / float(max(1, int(fps)))
    return f"tpad=stop_mode=clone:stop_duration={hold:.4f}"


def crop_dynamic_filter(width: int, height: int, *, intensity: str = "brutal") -> str:
    """Beat-synced punch-in crop with a small horizontal reframe and color polish."""
    w = int(width)
    h = int(height)
    punch = 1.07 if intensity == "brutal" else (1.05 if intensity == "cinematic" else 1.03)
    shift = 0.010 if intensity != "subtle" else 0.005
    return (
        f"scale={w}:{h}:force_original_aspect_ratio=increase,"
        f"crop={w}:{h},"
        f"scale=iw*{punch:.3f}:ih*{punch:.3f},"
        f"crop={w}:{h}:x='(in_w-{w})/2+{shift:.4f}*in_w*sin(2*PI*t/3.6)':y='(in_h-{h})/2',"
        f"eq=contrast=1.04:saturation=1.05:brightness=0.005,"
        f"scale=out_color_matrix=bt709:out_range=tv,format=yuv420p"
    )
