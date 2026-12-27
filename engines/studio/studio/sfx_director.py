"""Three-layer cinematic sound design: ambience bed, diegetic Foley, tension dip + ducking."""
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

FORBIDDEN_SFX: Tuple[str, ...] = ("whoosh", "glitch", "bass_drop")
ALLOWED_STINGERS: Tuple[str, ...] = (
    "low_impact",
    "sub_thump",
    "crystalline_chime",
    "bell_chime",
    "energy_swell",
    "footstep",
    "cloth_rustle",
    "page_turn",
    "metal_clink",
)
LOCATION_BEDS: Tuple[str, ...] = ("interior_warm", "outdoor_wind", "urban_night", "studio_clean")
MASTER_CHAIN = "alimiter=limit=0.95,loudnorm=I=-16:TP=-1.5:LRA=11"
TTS_BREATHING_PAUSE_SEC = 0.42
BARE_TTS_CHAIN = "highpass=f=80,apad=whole_dur={dur:.4f},loudnorm=I=-16:TP=-1.5:LRA=11"
# Bed amplitude is sized so dialogue gaps stay above the -32 dB / 0.20 s silence gate
# after the master loudnorm, while the planned ambience target remains -28 LUFS.
_LOCATION_NOISE = {
    "interior_warm": ("brown", 0.072, 180),
    "outdoor_wind": ("pink", 0.088, 240),
    "urban_night": ("pink", 0.064, 320),
    "studio_clean": ("pink", 0.048, 140),
}


def contains_forbidden_sfx(text: str) -> bool:
    blob = str(text or "").lower()
    return any(tok in blob for tok in FORBIDDEN_SFX)


def infer_location_bed(scene: Optional[Dict[str, Any]] = None, location_hint: str = "") -> str:
    blob = f"{location_hint} {scene or {}}".lower()
    if any(tok in blob for tok in ("outdoor", "taman", "hutan", "pantai", "angin", "wind")):
        return "outdoor_wind"
    if any(tok in blob for tok in ("kota", "urban", "malam", "night", "jalan")):
        return "urban_night"
    if any(tok in blob for tok in ("studio", "clean", "produk")):
        return "studio_clean"
    return "interior_warm"


def _foley_for_scene(scene: Dict[str, Any], phase: str) -> str:
    cam = scene.get("camera") if isinstance(scene.get("camera"), dict) else {}
    text = " ".join(str(scene.get(k) or "") for k in ("narration", "visual_prompt", "card_headline")).lower()
    process = str(cam.get("process_phase") or phase or "").lower()
    if "halaman" in text or "page" in text or "buku" in text:
        return "page_turn"
    if "logam" in text or "metal" in text or "koin" in text:
        return "metal_clink"
    if process == "travel_or_process" or any(tok in text for tok in ("jalan", "langkah", "walk", "step")):
        return "footstep"
    if any(tok in text for tok in ("baju", "cloth", "jaket", "kain")):
        return "cloth_rustle"
    if phase in ("setup", "reaction", "outro"):
        return "cloth_rustle"
    return "footstep"


def plan_sfx(
    scenes: Sequence[Dict[str, Any]],
    *,
    improve_mode: str = "auto",
    intensity: str = "brutal",
    location_hint: str = "",
    duration_sec: float = 0.0,
) -> Dict[str, Any]:
    """Build a deterministic 3-layer SFX plan with zero forbidden stingers."""
    items = [sc for sc in scenes if isinstance(sc, dict)]
    loc = infer_location_bed(items[0] if items else None, location_hint)
    cues: List[Dict[str, Any]] = []
    t = 0.0
    total = float(duration_sec) if duration_sec > 0 else 0.0
    for idx, scene in enumerate(items):
        dur = float(scene.get("duration_sec") or 3.0)
        cam = scene.get("camera") if isinstance(scene.get("camera"), dict) else {}
        beat = str(cam.get("beat_intensity") or "")
        phase = str(cam.get("process_phase") or "")
        if idx == 0:
            phase_name = "setup"
        elif idx == len(items) - 1:
            phase_name = "outro"
        elif beat in ("impact", "climax") or idx == len(items) - 2:
            phase_name = beat or "climax"
        else:
            phase_name = phase or "beat"
        foley = _foley_for_scene(scene, phase_name)
        stinger = ""
        if phase_name in ("impact", "climax") or beat in ("impact", "climax"):
            stinger = "low_impact" if intensity != "subtle" else "sub_thump"
        elif idx == 0:
            stinger = "bell_chime"
        elif phase_name == "climax" or "reveal" in str(scene.get("narration") or "").lower():
            stinger = "crystalline_chime"
        cue = {
            "scene_id": str(scene.get("scene_id") or f"S{idx + 1:02d}"),
            "start_sec": round(t, 3),
            "end_sec": round(t + dur, 3),
            "foley": foley,
            "stinger": stinger,
            "tension_dip_ms": 145 if stinger in ("low_impact", "sub_thump") else 0,
            "tension_dip_db": -27.0 if stinger in ("low_impact", "sub_thump") else 0.0,
            "energy_swell": phase_name in ("climax", "impact") or idx == len(items) - 2,
        }
        blob = " ".join(str(v) for k, v in cue.items() if k != "forbidden_sfx")
        if contains_forbidden_sfx(blob):
            raise ValueError("forbidden_sfx leaked into SFX plan")
        cues.append(cue)
        t += dur
        if str(improve_mode or "auto").strip().lower() == "auto" and idx < len(items) - 1:
            t += TTS_BREATHING_PAUSE_SEC
        total = max(total, t)
    plan = {
        "improve_mode": str(improve_mode or "auto"),
        "intensity": str(intensity or "brutal"),
        "location_bed": loc,
        "ambience_lufs": -28.0,
        "layers": ("ambience", "foley_stinger", "tension_duck"),
        "cues": cues,
        "duration_sec": round(total, 3),
        "master": MASTER_CHAIN,
        "tts_breathing_pause_sec": (
            TTS_BREATHING_PAUSE_SEC if str(improve_mode or "auto").strip().lower() == "auto" else 0.0
        ),
    }
    cue_blob = " ".join(
        str(v) for cue in cues for k, v in cue.items()
    )
    if contains_forbidden_sfx(cue_blob) or contains_forbidden_sfx(loc):
        raise ValueError("forbidden_sfx leaked into SFX plan")
    return plan


def bare_tts_filter(duration_sec: float) -> str:
    return BARE_TTS_CHAIN.format(dur=float(duration_sec))


def build_audio_mix_filter(
    duration_sec: float,
    plan: Dict[str, Any],
    *,
    tts_input: str = "1:a",
    intensity: str = "brutal",
) -> Tuple[str, str]:
    """Return (filter_complex, audio_label) mixing TTS with ambience, Foley, dip, and ducking."""
    dur = max(0.4, float(duration_sec))
    loc = str(plan.get("location_bed") or "studio_clean")
    color, amp, hp = _LOCATION_NOISE.get(loc, _LOCATION_NOISE["studio_clean"])
    if intensity == "subtle":
        amp *= 0.7
    elif intensity == "cinematic":
        amp *= 0.85
    cues = list(plan.get("cues") or [])
    dip_filters: List[str] = []
    sting_parts: List[str] = []
    sting_labels: List[str] = []
    for idx, cue in enumerate(cues):
        start = float(cue.get("start_sec") or 0.0)
        dip_ms = int(cue.get("tension_dip_ms") or 0)
        if dip_ms > 0:
            dip_start = max(0.0, start - (dip_ms / 1000.0))
            dip_end = start
            dip_filters.append(
                f"volume=enable='between(t,{dip_start:.3f},{dip_end:.3f})':volume=0.045"
            )
        stinger = str(cue.get("stinger") or "")
        foley = str(cue.get("foley") or "")
        delay_ms = int(round(start * 1000.0))
        if stinger in ("low_impact", "sub_thump"):
            freq = 72 if stinger == "low_impact" else 64
            sting_parts.append(
                f"sine=f={freq}:d=0.14:r=48000,afade=t=out:st=0.04:d=0.10,volume=0.22,"
                f"adelay={delay_ms}|{delay_ms}[st{idx}]"
            )
            sting_labels.append(f"[st{idx}]")
        elif stinger in ("bell_chime", "crystalline_chime"):
            freq = 1318 if stinger == "crystalline_chime" else 987
            sting_parts.append(
                f"sine=f={freq}:d=0.28:r=48000,afade=t=out:st=0.08:d=0.20,volume=0.10,"
                f"adelay={delay_ms}|{delay_ms}[st{idx}]"
            )
            sting_labels.append(f"[st{idx}]")
        if foley:
            foley_delay = delay_ms + 80
            noise_amp = 0.04 if foley == "footstep" else 0.025
            sting_parts.append(
                f"anoisesrc=color=white:amplitude={noise_amp:.3f}:sample_rate=48000:duration=0.09,"
                f"highpass=f=400,lowpass=f=2400,afade=t=out:st=0.03:d=0.06,"
                f"adelay={foley_delay}|{foley_delay}[fy{idx}]"
            )
            sting_labels.append(f"[fy{idx}]")
        if cue.get("energy_swell"):
            swell_start = max(0.0, start - 0.45)
            swell_delay = int(round(swell_start * 1000.0))
            sting_parts.append(
                f"sine=f=220:d=0.45:r=48000,afade=t=in:st=0:d=0.35,volume=0.06,"
                f"adelay={swell_delay}|{swell_delay}[sw{idx}]"
            )
            sting_labels.append(f"[sw{idx}]")

    dip_chain = ",".join(dip_filters) if dip_filters else "anull"
    parts = [
        f"[{tts_input}]highpass=f=80,aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,apad=whole_dur={dur:.4f},atrim=0:{dur:.4f}[tts]",
        f"anoisesrc=color={color}:amplitude={amp:.4f}:sample_rate=48000:duration={dur:.4f},highpass=f={hp},lowpass=f=2800,aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,{dip_chain}[bed]",
        "[tts]asplit=2[tts_sc][tts_mix]",
        "[bed][tts_sc]sidechaincompress=threshold=0.04:ratio=7:attack=18:release=220:makeup=1[ducked]",
    ]
    parts.extend(sting_parts)
    mix_inputs = "[tts_mix][ducked]" + "".join(sting_labels)
    n_mix = 2 + len(sting_labels)
    parts.append(
        f"{mix_inputs}amix=inputs={n_mix}:duration=first:dropout_transition=0:normalize=0,{MASTER_CHAIN}[aout]"
    )
    graph = ";".join(parts)
    if contains_forbidden_sfx(graph):
        raise ValueError("forbidden_sfx leaked into audio graph")
    return graph, "aout"


def build_sfx_remux_command(
    src_mp4: Path,
    dst_mp4: Path,
    duration_sec: float,
    plan: Dict[str, Any],
    *,
    intensity: str = "brutal",
    ffmpeg_bin: str = "ffmpeg",
) -> List[str]:
    """1-thread remux that lays the 3-layer SFX mix under an existing soundtrack."""
    graph, label = build_audio_mix_filter(
        duration_sec,
        plan,
        tts_input="0:a",
        intensity=intensity,
    )
    return [
        str(ffmpeg_bin),
        "-nostdin",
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
        str(src_mp4),
        "-filter_complex",
        graph,
        "-map",
        "0:v:0",
        "-map",
        f"[{label}]",
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-ar",
        "48000",
        "-ac",
        "2",
        "-b:a",
        "128k",
        "-t",
        f"{max(0.4, float(duration_sec)):.4f}",
        "-movflags",
        "+faststart",
        str(dst_mp4),
    ]


def resolve_audio_filter(
    duration_sec: float,
    *,
    improve_mode: str = "auto",
    scenes: Optional[Sequence[Dict[str, Any]]] = None,
    intensity: str = "brutal",
    location_hint: str = "",
    sfx_plan: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Choose bare TTS (manual) or 3-layer mix (auto)."""
    mode = str(improve_mode or "auto").strip().lower()
    if mode != "auto":
        return {
            "mode": "manual",
            "af": bare_tts_filter(duration_sec),
            "filter_complex": "",
            "audio_label": "",
            "plan": None,
        }
    plan = sfx_plan or plan_sfx(
        list(scenes or []),
        improve_mode=mode,
        intensity=intensity,
        location_hint=location_hint,
        duration_sec=duration_sec,
    )
    graph, label = build_audio_mix_filter(duration_sec, plan, intensity=intensity)
    return {
        "mode": "auto",
        "af": "",
        "filter_complex": graph,
        "audio_label": label,
        "plan": plan,
    }
