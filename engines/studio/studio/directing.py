"""Fail-closed auto directing: inject camera/VFX/SFX plans and enforce cinematic gates."""
from typing import Any, Dict, List, Optional, Sequence

from studio.camera_director import (
    _motion_payload,
    apply_shot_plan_to_scenes,
    load_camera_grammar,
    plan_shot_sequence,
)
from studio.sfx_director import contains_forbidden_sfx, plan_sfx
from studio.vfx_director import (
    SHAKE_MOVES,
    TTS_BREATHING_PAUSE_SEC,
    apply_comfort_pacing,
    is_impact_beat,
    plan_beat_vfx,
    sanitize_camera_move,
    shot_duration_floor_sec,
    smooth_opposing_zoom,
    zoom_direction,
)

INSERT_SIZES = frozenset({"macro", "ecu"})
REACTION_ANGLES = frozenset({"ots", "reverse_shot"})
COMIC_TRACKS = frozenset({"komik", "komik_bersuara", "comic", "manhwa"})
MULTI_BEAT_MARKERS = (
    "guild",
    "rank",
    "lencana",
    "badge",
    "papan",
    "gulungan",
    "scroll",
    "kristal",
    "crystal",
    "ledak",
    "ledakan",
    "mantra",
    "amber",
    "cliffhanger",
)


def resolve_directing_mode(episode: Optional[Dict[str, Any]] = None, improve_mode: Optional[str] = None) -> str:
    """Manual is an explicit opt-out. Missing mode is auto and fail-closed."""
    if improve_mode is not None and str(improve_mode).strip():
        raw = str(improve_mode).strip().lower()
    elif isinstance(episode, dict) and episode.get("improve_mode") is not None:
        raw = str(episode.get("improve_mode") or "").strip().lower()
    else:
        raw = "auto"
    return "manual" if raw == "manual" else "auto"


def _scenes(episode: Dict[str, Any]) -> List[Dict[str, Any]]:
    return [sc for sc in (episode.get("scenes") or []) if isinstance(sc, dict)]


def _camera(scene: Dict[str, Any]) -> Dict[str, Any]:
    cam = scene.get("camera")
    return cam if isinstance(cam, dict) else {}


def scene_has_grammar(scene: Dict[str, Any]) -> bool:
    cam = _camera(scene)
    return bool(cam.get("shot_size") and cam.get("camera_angle") and cam.get("camera_height"))


def _episode_text(episode: Dict[str, Any]) -> str:
    parts = [str(episode.get("title") or ""), str(episode.get("topic") or "")]
    for sc in _scenes(episode):
        parts.append(str(sc.get("narration") or ""))
        parts.append(str(sc.get("visual_prompt") or ""))
        parts.append(str(sc.get("card_headline") or ""))
    beats = episode.get("story_beats")
    if isinstance(beats, list):
        parts.extend(str(item) for item in beats)
    return " ".join(parts).lower()


def is_comic_episode(episode: Dict[str, Any]) -> bool:
    track = str(
        episode.get("production_track")
        or episode.get("creator_track")
        or episode.get("track")
        or ""
    ).strip().lower()
    if track in COMIC_TRACKS:
        return True
    mode = str(episode.get("animation_mode") or "").strip().lower()
    return mode == "cel_frames"


def is_undersegmented_multibeat(episode: Dict[str, Any]) -> bool:
    scenes = _scenes(episode)
    if len(scenes) >= 6:
        return False
    beats = episode.get("story_beats")
    if isinstance(beats, list) and len(beats) > len(scenes) and len(scenes) >= 3:
        return True
    if is_comic_episode(episode) and 3 <= len(scenes) < 6:
        return True
    text = _episode_text(episode)
    hits = sum(1 for marker in MULTI_BEAT_MARKERS if marker in text)
    return hits >= 4 and 3 <= len(scenes) < 6


def _finding(rule_id: str, scene_id: str, message: str, fix_hint: str, severity: str) -> Dict[str, Any]:
    return {
        "rule_id": rule_id,
        "severity": severity,
        "scene_id": scene_id,
        "message": message,
        "fix_hint": fix_hint,
    }


def evaluate_directing_gates(
    episode: Dict[str, Any],
    host_batch: Optional[Dict[str, Any]] = None,
    *,
    improve_mode: Optional[str] = None,
    fail_closed: bool = True,
) -> List[Dict[str, Any]]:
    """Return CAM/VFX/SFX/CRITIC-08 findings. Auto mode is ERROR when fail_closed."""
    findings: List[Dict[str, Any]] = []
    scenes = _scenes(episode)
    mode = resolve_directing_mode(episode, improve_mode)
    auto = mode == "auto"
    sev = "ERROR" if (fail_closed and auto and len(scenes) >= 3) else "WARN"
    framing = str(episode.get("framing") or "")
    cameras = [_camera(sc) for sc in scenes]

    if auto:
        for idx, sc in enumerate(scenes):
            if not scene_has_grammar(sc):
                findings.append(
                    _finding(
                        "CAM-03",
                        str(sc.get("scene_id") or f"S{idx + 1:02d}"),
                        "Missing 3D shot grammar (shot_size/camera_angle/camera_height) in auto mode",
                        "Run camera_director.plan_shot_sequence or fill shot grammar fields.",
                        sev,
                    )
                )

    if framing != "faceless_topdown" and cameras:
        frontal = 0
        for cam in cameras:
            angle = str(cam.get("camera_angle") or "")
            height = str(cam.get("camera_height") or "eye_level")
            motion = str(cam.get("motion") or "")
            if angle == "frontal" and height in ("", "eye_level"):
                frontal += 1
            elif not angle and motion in ("static_lock_off", "static_breathing", "push_in_subtle", ""):
                frontal += 1
        if cameras and (frontal / float(len(cameras))) > 0.50:
            findings.append(
                _finding(
                    "CAM-01",
                    "episode",
                    f"Frontal eye-level monotony: {frontal}/{len(cameras)} scenes",
                    "Vary camera_angle and camera_height; keep frontal eye-level at or below 50%.",
                    sev if auto else "WARN",
                )
            )

    for idx in range(1, len(cameras)):
        prev = cameras[idx - 1]
        curr = cameras[idx]
        prev_pair = (str(prev.get("camera_angle") or ""), str(prev.get("shot_size") or ""))
        curr_pair = (str(curr.get("camera_angle") or ""), str(curr.get("shot_size") or ""))
        sid = str(scenes[idx].get("scene_id") or f"S{idx + 1:02d}")
        if prev_pair[0] and prev_pair[1] and prev_pair == curr_pair:
            findings.append(
                _finding(
                    "CAM-02",
                    sid,
                    f"Consecutive identical camera_angle/shot_size {curr_pair}",
                    "Change shot size or camera angle on the next cut.",
                    sev if auto else "WARN",
                )
            )
        cut_marker = str(curr.get("cut_marker") or "").strip()
        prev_axis = str(prev.get("axis_side") or "")
        curr_axis = str(curr.get("axis_side") or "")
        if (
            prev_axis in ("left_to_right", "right_to_left")
            and curr_axis in ("left_to_right", "right_to_left")
            and prev_axis != curr_axis
            and not cut_marker
        ):
            findings.append(
                _finding(
                    "CAM-04",
                    sid,
                    f"Unmotivated 180-degree axis flip {prev_axis} -> {curr_axis}",
                    "Keep axis_side continuous or set cut_marker / neutral bridge.",
                    sev if auto else "WARN",
                )
            )

    sizes = {str(cam.get("shot_size") or "") for cam in cameras if cam.get("shot_size")}
    angles = {str(cam.get("camera_angle") or "") for cam in cameras if cam.get("camera_angle")}
    heights = {str(cam.get("camera_height") or "") for cam in cameras if cam.get("camera_height")}
    if auto and len(scenes) >= 6:
        if not (sizes & INSERT_SIZES):
            findings.append(
                _finding(
                    "CAM-05",
                    "episode",
                    "Missing insert/macro coverage on a multi-shot auto episode",
                    "Add at least one macro or extreme close-up insert shot.",
                    sev,
                )
            )
        if not (angles & REACTION_ANGLES):
            findings.append(
                _finding(
                    "CAM-05",
                    "episode",
                    "Missing OTS/reaction coverage on a multi-shot auto episode",
                    "Add at least one over-the-shoulder or reverse-shot reaction.",
                    sev,
                )
            )
        if len(angles) < 3 or len(sizes) < 3:
            findings.append(
                _finding(
                    "CAM-05",
                    "episode",
                    f"Shot grammar variety too low (angles={len(angles)}, sizes={len(sizes)})",
                    "Use at least 3 camera angles and 3 shot sizes across the episode.",
                    sev,
                )
            )
        if heights and heights <= {"eye_level"}:
            findings.append(
                _finding(
                    "CAM-05",
                    "episode",
                    "All cameras sit at eye_level; missing low/high coverage",
                    "Add a low-angle or high-angle shot.",
                    sev,
                )
            )

    if auto and is_undersegmented_multibeat(episode):
        findings.append(
            _finding(
                "CAM-06",
                "episode",
                f"Under-segmented multi-beat episode: {len(scenes)} shots for a multi-beat story",
                "Split the pilot into at least 6 directed shots covering entry, insert, reaction, and cliffhanger.",
                sev,
            )
        )

    batch = host_batch if isinstance(host_batch, dict) else (
        episode.get("host_batch") if isinstance(episode.get("host_batch"), dict) else {}
    )
    items = batch.get("items") if isinstance(batch.get("items"), list) else []
    if auto and len(scenes) >= 2:
        for item in items:
            if not isinstance(item, dict):
                continue
            prompt = str(item.get("prompt") or "")
            if "background, camera, lighting" in prompt or "Lock first-frame identity, outfit, background, camera" in prompt:
                findings.append(
                    _finding(
                        "CAM-03",
                        str(item.get("target_id") or "episode"),
                        "S00 camera lock leaked across multi-shot prompts in auto mode",
                        "Lock identity/outfit/lighting and re-compose camera per shot.",
                        sev,
                    )
                )
            if prompt and "Camera blocking:" not in prompt and "cut to a new shot camera:" not in prompt:
                role = str(item.get("role") or "")
                if role in ("pose_variant", "hero_spoke") or role.startswith("cel_frame:"):
                    if (
                        "re-compose camera" not in prompt
                        and "shot camera" not in prompt
                        and "lens" not in prompt.lower()
                    ):
                        findings.append(
                            _finding(
                                "CAM-03",
                                str(item.get("target_id") or "episode"),
                                "Image prompt is missing camera blocking in auto mode",
                                "Inject camera_director grammar and AdjustView cues into every shot prompt.",
                                sev,
                            )
                        )

    vfx_plan = episode.get("vfx_plan") if isinstance(episode.get("vfx_plan"), list) else []
    motions = [str(item.get("camera_move") or "") for item in vfx_plan if isinstance(item, dict)]
    if not motions:
        motions = [str(_camera(sc).get("motion") or "") for sc in scenes]
    for idx in range(2, len(motions)):
        if motions[idx] and motions[idx] == motions[idx - 1] == motions[idx - 2]:
            findings.append(
                _finding(
                    "VFX-01",
                    str(scenes[idx].get("scene_id") or f"S{idx + 1:02d}") if idx < len(scenes) else "episode",
                    f"Identical camera motion {motions[idx]!r} across 3 consecutive beats",
                    "Rotate motivated camera moves in auto mode.",
                    sev if auto else "WARN",
                )
            )
    if auto:
        for idx, sc in enumerate(scenes):
            cam = _camera(sc)
            beat = {
                "role": str(cam.get("process_phase") or ""),
                "beat_intensity": str(cam.get("beat_intensity") or ""),
                "narration": str(sc.get("narration") or ""),
                "visual_prompt": str(sc.get("visual_prompt") or ""),
                "shot_size": str(cam.get("shot_size") or ""),
                "camera": cam,
            }
            move = ""
            if idx < len(vfx_plan) and isinstance(vfx_plan[idx], dict):
                move = str(vfx_plan[idx].get("camera_move") or "")
            if not move:
                move = str(cam.get("motion") or "")
            sid = str(sc.get("scene_id") or f"S{idx + 1:02d}")
            if move in SHAKE_MOVES and not is_impact_beat(beat):
                findings.append(
                    _finding(
                        "VFX-03",
                        sid,
                        f"Camera shake {move!r} on a dialogue/calm beat",
                        "Use slow_push_in, gentle_pan_in, or static_hold; reserve trauma_shake for impact.",
                        sev,
                    )
                )
            floor = shot_duration_floor_sec(beat)
            dur = float(sc.get("duration_sec") or 0.0)
            if dur > 0.0 and dur + 1e-6 < floor and not (
                is_impact_beat(beat) and dur + 1e-6 >= 0.85
            ):
                findings.append(
                    _finding(
                        "VFX-04",
                        sid,
                        f"Shot duration {dur:.2f}s is below the {floor:.2f}s comfort floor",
                        "Hold dialogue/establishing shots 2.0-3.5s and inserts/reactions 1.4-2.0s.",
                        sev,
                    )
                )
            if idx > 0:
                prev_move = motions[idx - 1] if idx - 1 < len(motions) else str(_camera(scenes[idx - 1]).get("motion") or "")
                curr_move = move or (motions[idx] if idx < len(motions) else "")
                if zoom_direction(prev_move) in ("in", "out") and zoom_direction(curr_move) in ("in", "out"):
                    if zoom_direction(prev_move) != zoom_direction(curr_move):
                        findings.append(
                            _finding(
                                "VFX-05",
                                sid,
                                f"Opposing zoom reversal {prev_move} -> {curr_move}",
                                "Keep consecutive zooms in the same direction or bridge with a neutral drift.",
                                sev,
                            )
                        )
    if auto and len(scenes) >= 3:
        grades = [str(item.get("color_grade_id") or "") for item in vfx_plan if isinstance(item, dict)]
        transitions = [str(item.get("transition_in") or "") for item in vfx_plan if isinstance(item, dict)]
        comic_xfade = {"smoothleft", "smoothright", "slideup", "fade", "fadewhite", "fadeblack"}
        motivated = [t for t in transitions if t and t != "none"]
        if not vfx_plan or not any(grades) or (
            transitions and len(set(motivated)) <= 1 and len(scenes) >= 6
        ):
            findings.append(
                _finding(
                    "VFX-02",
                    "episode",
                    "Missing color grade or flat uniform transitions in auto mode",
                    "Wire color_grades.json and beat-motivated xfade transitions.",
                    sev,
                )
            )
        if transitions and motivated and not (set(motivated) & comic_xfade) and len(scenes) >= 3:
            findings.append(
                _finding(
                    "VFX-06",
                    "episode",
                    "Auto transitions are hard cuts without comic-native xfade",
                    "Use smoothleft/slideup for panel shifts, fade for mood/epilogue, fadewhite or hard cut on impact.",
                    sev,
                )
            )

    sfx_plan = episode.get("sfx_plan")
    if isinstance(sfx_plan, dict):
        sfx_scan = {k: v for k, v in sfx_plan.items() if k != "forbidden_sfx"}
        sfx_blob = str(sfx_scan) + " " + str(episode.get("sfx") or "")
    else:
        sfx_blob = str(sfx_plan or "") + " " + str(episode.get("sfx") or "")
    for sc in scenes:
        sfx_blob += " " + str(sc.get("sfx") or "")
    if contains_forbidden_sfx(sfx_blob):
        findings.append(
            _finding(
                "SFX-01",
                "episode",
                "forbidden_sfx leak (whoosh/glitch/bass_drop)",
                "Remove whoosh, glitch, and bass_drop from the SFX plan.",
                "ERROR",
            )
        )
    if auto and not isinstance(episode.get("sfx_plan"), dict):
        findings.append(
            _finding(
                "SFX-02",
                "episode",
                "Missing audio/SFX plan in auto mode",
                "Attach sfx_director.plan_sfx output on the episode.",
                sev,
            )
        )
    elif auto and isinstance(sfx_plan, dict):
        layers = sfx_plan.get("layers") or ()
        if tuple(layers) != ("ambience", "foley_stinger", "tension_duck") and list(layers) != [
            "ambience",
            "foley_stinger",
            "tension_duck",
        ]:
            findings.append(
                _finding(
                    "SFX-02",
                    "episode",
                    "SFX plan is missing the 3-layer ambience/foley/tension stack",
                    "Rebuild sfx_plan with ambience bed, diegetic Foley/stingers, and tension ducking.",
                    sev,
                )
            )

    if auto and len(scenes) >= 3:
        reasons: List[str] = []
        if len(angles) < 2:
            reasons.append("camera_angle variety < 2")
        if len(sizes) < 2:
            reasons.append("shot_size variety < 2")
        motion_set = {str(cam.get("motion") or "") for cam in cameras if cam.get("motion")}
        if len(motion_set) < 2:
            reasons.append("camera motion variety < 2")
        if not isinstance(episode.get("sfx_plan"), dict):
            reasons.append("missing sfx_plan")
        if vfx_plan and not any(str(item.get("color_grade_id") or "") for item in vfx_plan if isinstance(item, dict)):
            reasons.append("missing color grade")
        if reasons:
            findings.append(
                _finding(
                    "CRITIC-08",
                    "episode",
                    "Cinematography and audiovisual variety is too flat: " + ", ".join(reasons),
                    "Auto-direct 3D shot grammar, motivated VFX, color grade, and 3-layer SFX.",
                    sev,
                )
            )
    return findings


def directing_errors(findings: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return [item for item in findings if str(item.get("severity") or "") == "ERROR"]


def format_gate_errors(findings: Sequence[Dict[str, Any]]) -> str:
    errors = directing_errors(findings)
    if not errors:
        return ""
    parts = [
        f"{item.get('rule_id')}: {item.get('message')} ({item.get('fix_hint')})"
        for item in errors
    ]
    return "FAIL_CLOSED " + " | ".join(parts)


def enforce_directing_gates(
    episode: Dict[str, Any],
    host_batch: Optional[Dict[str, Any]] = None,
    *,
    improve_mode: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Raise ValueError when auto-mode cinematic gates fail."""
    mode = resolve_directing_mode(episode, improve_mode)
    if mode == "manual":
        return evaluate_directing_gates(episode, host_batch, improve_mode="manual", fail_closed=False)
    findings = evaluate_directing_gates(episode, host_batch, improve_mode="auto", fail_closed=True)
    message = format_gate_errors(findings)
    if message:
        raise ValueError(message)
    return findings


_MOTION_ROTATION = (
    "push_in_subtle",
    "pan_right_editorial",
    "pull_out_reveal",
    "pan_left_editorial",
    "drift_up_hero",
    "lateral_dolly",
    "slow_orbit",
    "drift_down_detail",
)


def _ensure_motion_deltas(scenes: List[Dict[str, Any]], assets_dir: Optional[Any] = None) -> List[Dict[str, Any]]:
    """Fill missing zoom/pan deltas and break consecutive identical motions without rewriting shot grammar."""
    grammar = load_camera_grammar(assets_dir=assets_dir)
    prev_motion = ""
    for idx, scene in enumerate(scenes):
        cam = dict(_camera(scene))
        motion = str(cam.get("motion") or "slow_push_in")
        if prev_motion and motion == prev_motion:
            motion = _MOTION_ROTATION[idx % len(_MOTION_ROTATION)]
            if motion == prev_motion:
                motion = _MOTION_ROTATION[(idx + 1) % len(_MOTION_ROTATION)]
        payload = _motion_payload(motion, grammar)
        z0 = float(cam["zoom_start"]) if cam.get("zoom_start") not in (None, "") else 0.0
        z1 = float(cam["zoom_end"]) if cam.get("zoom_end") not in (None, "") else 0.0
        px0 = float(cam["pan_x_start"]) if cam.get("pan_x_start") not in (None, "") else 0.0
        px1 = float(cam["pan_x_end"]) if cam.get("pan_x_end") not in (None, "") else 0.0
        py0 = float(cam["pan_y_start"]) if cam.get("pan_y_start") not in (None, "") else 0.0
        py1 = float(cam["pan_y_end"]) if cam.get("pan_y_end") not in (None, "") else 0.0
        if abs(z1 - z0) < 0.03 and max(abs(px1 - px0), abs(py1 - py0)) < 0.02:
            for key in (
                "zoom_start",
                "zoom_end",
                "pan_x_start",
                "pan_x_end",
                "pan_y_start",
                "pan_y_end",
                "roll_deg",
            ):
                if payload.get(key) not in (None, ""):
                    cam[key] = payload[key]
        beat = {
            "role": str(cam.get("process_phase") or ""),
            "beat_intensity": str(cam.get("beat_intensity") or ""),
            "narration": str(scene.get("narration") or ""),
            "visual_prompt": str(scene.get("visual_prompt") or ""),
            "shot_size": str(cam.get("shot_size") or ""),
            "camera": cam,
        }
        motion = sanitize_camera_move(motion, beat, fallback=motion)
        if prev_motion:
            motion = smooth_opposing_zoom(prev_motion, motion)
            motion = sanitize_camera_move(motion, beat, fallback=motion)
        cam["motion"] = motion
        scene["camera"] = cam
        prev_motion = motion
    return scenes


def direct_episode(
    episode: Dict[str, Any],
    *,
    improve_mode: Optional[str] = None,
    intensity: Optional[str] = None,
    assets_dir: Optional[Any] = None,
    force: bool = False,
) -> Dict[str, Any]:
    """Inject camera/VFX/SFX plans in auto mode when grammar is missing. Never rewrite a declared lazy plan."""
    out = dict(episode)
    mode = resolve_directing_mode(out, improve_mode)
    out["improve_mode"] = mode
    cine = str(intensity or out.get("cinematic_intensity") or "brutal").strip().lower() or "brutal"
    out["cinematic_intensity"] = cine
    if mode == "manual":
        return out
    scenes = _scenes(out)
    if not scenes:
        return out
    missing_grammar = any(not scene_has_grammar(sc) for sc in scenes)
    if force or missing_grammar:
        plan = plan_shot_sequence(
            scenes,
            mode=str(out.get("production_track") or "ugc"),
            improve_mode="auto",
            intensity=cine,
            framing=str(out.get("framing") or "standard"),
            assets_dir=assets_dir,
        )
        scenes = apply_shot_plan_to_scenes(scenes, plan)
        out["scenes"] = scenes
    scenes = _ensure_motion_deltas(_scenes(out), assets_dir=assets_dir)
    paced_beats = apply_comfort_pacing(
        [
            {
                **sc,
                "role": str(_camera(sc).get("process_phase") or ""),
                "beat_intensity": str(_camera(sc).get("beat_intensity") or ""),
                "shot_size": str(_camera(sc).get("shot_size") or ""),
            }
            for sc in scenes
        ],
        improve_mode="auto",
    )
    for sc, beat in zip(scenes, paced_beats):
        sc["duration_sec"] = float(beat.get("duration_sec") or sc.get("duration_sec") or 2.0)
    out["scenes"] = scenes
    if force or not isinstance(out.get("vfx_plan"), list) or not out.get("vfx_plan"):
        out["vfx_plan"] = plan_beat_vfx(
            [
                {
                    "role": "intro" if i == 0 else ("outro" if i == len(scenes) - 1 else "beat"),
                    "beat_intensity": str(_camera(scenes[i]).get("beat_intensity") or ""),
                    "camera_move": str(_camera(scenes[i]).get("motion") or ""),
                    "narration": str(scenes[i].get("narration") or ""),
                    "visual_prompt": str(scenes[i].get("visual_prompt") or ""),
                    "process_phase": str(_camera(scenes[i]).get("process_phase") or ""),
                    "shot_size": str(_camera(scenes[i]).get("shot_size") or ""),
                    "duration_sec": float(scenes[i].get("duration_sec") or 0.0),
                    "camera": _camera(scenes[i]),
                }
                for i in range(len(scenes))
            ],
            improve_mode="auto",
            intensity=cine,
            style_preset=str(out.get("style_preset") or ""),
            mood=str(out.get("visual_mood") or ""),
        )
        for idx, item in enumerate(out["vfx_plan"]):
            if idx < len(scenes) and isinstance(item, dict):
                cam = dict(_camera(scenes[idx]))
                move = str(item.get("camera_move") or cam.get("motion") or "slow_push_in")
                cam["motion"] = move
                scenes[idx]["camera"] = cam
        out["scenes"] = scenes
    if force or not isinstance(out.get("sfx_plan"), dict):
        pause = TTS_BREATHING_PAUSE_SEC
        spoken = sum(float(sc.get("duration_sec") or 0.0) for sc in scenes)
        gaps = pause * max(0, len(scenes) - 1)
        out["sfx_plan"] = plan_sfx(
            scenes,
            improve_mode="auto",
            intensity=cine,
            location_hint=str(out.get("location") or ""),
            duration_sec=spoken + gaps,
        )
        out["sfx_plan"]["tts_breathing_pause_sec"] = pause
    return out


def prepare_directed_episode(
    episode: Dict[str, Any],
    *,
    improve_mode: Optional[str] = None,
    intensity: Optional[str] = None,
    assets_dir: Optional[Any] = None,
    host_batch: Optional[Dict[str, Any]] = None,
    enforce: bool = True,
) -> Dict[str, Any]:
    """Direct missing grammar, then fail-closed enforce auto gates."""
    directed = direct_episode(
        episode,
        improve_mode=improve_mode,
        intensity=intensity,
        assets_dir=assets_dir,
    )
    if enforce:
        enforce_directing_gates(directed, host_batch, improve_mode=directed.get("improve_mode"))
    return directed


def synthetic_episode_from_shots(
    shot_count: int,
    *,
    improve_mode: str = "auto",
    intensity: str = "brutal",
    production_track: str = "",
    cameras: Optional[Sequence[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Build a minimal episode so frame-seq can direct and gate cel-frame renders."""
    scenes: List[Dict[str, Any]] = []
    for idx in range(max(0, int(shot_count))):
        cam = {}
        if cameras is not None and idx < len(cameras) and isinstance(cameras[idx], dict):
            cam = dict(cameras[idx])
        scenes.append(
            {
                "scene_id": f"S{idx + 1:02d}",
                "duration_sec": 2.0,
                "narration": f"Shot {idx + 1} advances the beat.",
                "visual_prompt": f"Directed shot {idx + 1}",
                "camera": cam,
            }
        )
    episode = {
        "episode_id": "frameseq-synth",
        "title": "Frame sequence",
        "improve_mode": improve_mode,
        "cinematic_intensity": intensity,
        "production_track": production_track,
        "animation_mode": "cel_frames",
        "scenes": scenes,
        "framing": "standard",
    }
    return episode
