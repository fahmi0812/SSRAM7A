#!/usr/bin/env python3
"""Local E2E proof: fail-closed lazy pilot + 8-shot brutal cel render."""
import json
import math
import os
import shutil
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from studio.directing import prepare_directed_episode
from studio.frame_sequence import render_frame_sequence
from studio.video_qa import detect_loudness_jumps, detect_silence_intervals
from tools.media_qa import verify_rendered_video

ARTIFACTS = Path("/opt/cursor/artifacts")
DATA_DIR = Path(os.environ.get("MUSE7_DATA_DIR") or (Path.home() / ".muse7"))
TMP_DIR = Path(os.environ.get("TMPDIR") or (DATA_DIR / "tmp"))


def _ffmpeg() -> str:
    path = shutil.which("ffmpeg")
    if not path:
        raise RuntimeError("ffmpeg missing")
    return path


def _draw_shot(path: Path, shot_idx: int, frame_idx: int, spec: dict) -> None:
    from PIL import Image, ImageDraw, ImageFont

    w, h = 720, 1280
    size = spec["shot_size"]
    angle = spec["camera_angle"]
    pose = frame_idx
    bg = tuple(min(255, c + pose * 18) for c in spec["bg"])
    img = Image.new("RGB", (w, h), bg)
    draw = ImageDraw.Draw(img)
    # Framing scale: wide keeps small figures, macro fills the frame.
    scale = {
        "ews": 0.28,
        "ws": 0.38,
        "mws": 0.48,
        "ms": 0.62,
        "mcu": 0.78,
        "cu": 0.92,
        "ecu": 1.05,
        "macro": 1.20,
    }.get(size, 0.55)
    cx = w // 2
    cy = int(h * 0.52)
    if angle == "ots":
        cx = int(w * 0.62)
        draw.ellipse((40, 280, 280, 980), fill=(28, 24, 32))
    elif angle == "low_angle":
        cy = int(h * 0.62)
    elif angle == "high_angle":
        cy = int(h * 0.40)
    elif angle == "pov":
        cy = int(h * 0.58)
    body_h = int(420 * scale)
    body_w = int(160 * scale)
    head_r = int(70 * scale)
    # Pose progression: lean / arm raise / crystal lift / recoil.
    lean = (pose - 1.5) * 28
    arm = 30 + pose * 55
    draw.rectangle((20 + pose * 40, 1140, 180 + pose * 40, 1220), fill=(255, 255 - pose * 40, 40 + pose * 30))
    x0 = int(cx - body_w / 2 + lean)
    y0 = int(cy - body_h / 2)
    draw.rectangle((x0, y0 + head_r, x0 + body_w, y0 + body_h), fill=spec["body"])
    draw.ellipse((cx - head_r + int(lean), y0, cx + head_r + int(lean), y0 + head_r * 2), fill=spec["skin"])
    draw.rectangle((x0 + body_w - 8, y0 + head_r + 20, x0 + body_w + arm, y0 + head_r + 48), fill=spec["accent"])
    if spec.get("prop") == "badge":
        draw.rounded_rectangle((cx - 90, cy - 40, cx + 90, cy + 70), radius=12, fill=(212, 168, 64), outline=(40, 30, 10), width=6)
        draw.text((cx - 48, cy - 8), "RANK F", fill=(30, 20, 8))
    elif spec.get("prop") == "board":
        draw.rectangle((80, 180, 640, 520), fill=(36, 28, 22), outline=(220, 190, 90), width=8)
        draw.text((220, 320), "RANK S", fill=(255, 220, 90))
    elif spec.get("prop") == "crystal":
        glow = 80 + pose * 18
        draw.polygon(
            [(cx, cy - glow), (cx + glow, cy), (cx, cy + glow), (cx - glow, cy)],
            fill=(232, 146, 42),
            outline=(255, 220, 140),
        )
    elif spec.get("prop") == "blast":
        r = 80 + pose * 50
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(255, 180, 60), width=10)
    label = f"{spec['shot_size']} {spec['camera_angle']} {spec['lens_mm']}mm f{frame_idx + 1}"
    draw.rectangle((24, 36, 696, 110), fill=(0, 0, 0))
    draw.text((40, 58), label, fill=(255, 255, 255))
    img.save(path, format="PNG")


SHOTS = [
    {"shot_size": "ws", "camera_angle": "three_quarter_left", "camera_height": "eye_level", "lens_mm": 35, "bg": (46, 62, 88), "body": (52, 92, 140), "skin": (232, 196, 164), "accent": (220, 180, 70), "line": "Nara masuk aula guild."},
    {"shot_size": "macro", "camera_angle": "pov", "camera_height": "ground_level", "lens_mm": 100, "bg": (28, 24, 20), "body": (80, 60, 40), "skin": (232, 196, 164), "accent": (212, 168, 64), "prop": "badge", "line": "Lencana rank F berkilat."},
    {"shot_size": "ms", "camera_angle": "ots", "camera_height": "eye_level", "lens_mm": 50, "bg": (58, 42, 48), "body": (120, 64, 72), "skin": (220, 184, 156), "accent": (200, 80, 70), "line": "Bram panik di balik bahu Nara."},
    {"shot_size": "mcu", "camera_angle": "three_quarter_right", "camera_height": "eye_level", "lens_mm": 50, "bg": (40, 36, 30), "body": (70, 70, 78), "skin": (232, 196, 164), "accent": (240, 200, 80), "prop": "board", "line": "Papan misi rank S menyala."},
    {"shot_size": "ms", "camera_angle": "low_angle", "camera_height": "low", "lens_mm": 24, "bg": (34, 48, 42), "body": (48, 110, 96), "skin": (232, 196, 164), "accent": (180, 210, 120), "line": "Nara meraih gulungan dari bawah."},
    {"shot_size": "cu", "camera_angle": "dutch", "camera_height": "eye_level", "lens_mm": 85, "bg": (32, 22, 18), "body": (90, 50, 30), "skin": (232, 196, 164), "accent": (232, 146, 42), "prop": "crystal", "line": "Kristal amber mulai mengisi daya."},
    {"shot_size": "ws", "camera_angle": "high_angle", "camera_height": "high", "lens_mm": 24, "bg": (70, 36, 24), "body": (140, 70, 40), "skin": (232, 196, 164), "accent": (255, 160, 50), "prop": "blast", "line": "Ledakan menghantam aula guild."},
    {"shot_size": "macro", "camera_angle": "pov", "camera_height": "ground_level", "lens_mm": 100, "bg": (18, 12, 10), "body": (60, 36, 20), "skin": (232, 196, 164), "accent": (255, 190, 70), "prop": "crystal", "line": "Kristal amber jadi cliffhanger."},
]


def _episode() -> dict:
    scenes = []
    for idx, spec in enumerate(SHOTS):
        scenes.append(
            {
                "scene_id": f"S{idx + 1:02d}",
                "duration_sec": 2.0,
                "narration": spec["line"],
                "visual_prompt": spec["line"],
                "camera": {
                    "shot_size": spec["shot_size"],
                    "camera_angle": spec["camera_angle"],
                    "camera_height": spec["camera_height"],
                    "lens_mm": spec["lens_mm"],
                    "axis_side": "left_to_right",
                    "adjustview_card_id": "AV002",
                    "beat_intensity": "impact" if idx in (5, 6) else ("climax" if idx == 7 else "build"),
                    "motion": "crash_zoom_in" if idx in (5, 6) else "slow_push_in",
                },
            }
        )
    return {
        "episode_id": "nara-ep01",
        "title": "Pilot guild Nara",
        "topic": "Nara Bram guild",
        "language": "id",
        "aspect_ratio": "9:16",
        "style_preset": "paper-comic",
        "improve_mode": "auto",
        "cinematic_intensity": "brutal",
        "production_track": "komik_bersuara",
        "animation_mode": "cel_frames",
        "audio_mode": "tts",
        "story_beats": [s["line"] for s in SHOTS],
        "brief_6slot": {
            "hook_tension": "Nara masuk aula guild rank F.",
            "audience_stakes": "Rank F diremehkan di depan papan misi.",
            "core_twist": "Papan misi rank S menyala setelah lencana F.",
            "proof_evidence": "Lencana rank F dan papan rank S terlihat jelas.",
            "payoff_loop": "Kristal amber meledak jadi cliffhanger.",
            "style_preset": "paper-comic",
            "ai_disclosure": "stylized_exempt",
            "pacing_wpm": 120,
        },
        "scenes": scenes,
    }


def _lazy_episode() -> dict:
    scenes = []
    for idx in range(4):
        scenes.append(
            {
                "scene_id": f"S{idx + 1:02d}",
                "duration_sec": 2.0,
                "narration": SHOTS[idx]["line"],
                "visual_prompt": "full body frontal",
                "camera": {
                    "shot_size": "ws",
                    "camera_angle": "frontal",
                    "camera_height": "eye_level",
                    "lens_mm": 35,
                    "axis_side": "left_to_right",
                    "motion": "push_in_subtle",
                },
            }
        )
    return {
        "episode_id": "lazy-ep01",
        "title": "Pilot malas",
        "improve_mode": "auto",
        "cinematic_intensity": "brutal",
        "production_track": "komik_bersuara",
        "animation_mode": "cel_frames",
        "story_beats": [s["line"] for s in SHOTS],
        "scenes": scenes,
    }


def _make_dialogue(path: Path, lines: list) -> Path:
    espeak = shutil.which("espeak-ng") or shutil.which("espeak")
    ffmpeg = _ffmpeg()
    wavs = []
    for idx, line in enumerate(lines):
        raw = path.parent / f"line_{idx:02d}.wav"
        if espeak:
            subprocess.run(
                [espeak, "-v", "id", "-s", "140", "-w", str(raw), line],
                check=True,
                capture_output=True,
            )
        else:
            subprocess.run(
                [
                    ffmpeg, "-nostdin", "-y", "-hide_banner", "-loglevel", "error",
                    "-f", "lavfi", "-i", f"sine=frequency={420 + idx * 18}:duration=1.8",
                    "-af", "volume=0.35", str(raw),
                ],
                check=True,
                capture_output=True,
            )
        padded = path.parent / f"line_{idx:02d}_pad.wav"
        subprocess.run(
            [
                ffmpeg, "-nostdin", "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(raw),
                "-af", "apad=whole_dur=2.0,atrim=0:2.0",
                "-ar", "48000", "-ac", "1", str(padded),
            ],
            check=True,
            capture_output=True,
        )
        wavs.append(padded)
    concat = path.parent / "dialogue.txt"
    concat.write_text("".join(f"file {p}\n" for p in wavs), encoding="utf-8")
    subprocess.run(
        [
            ffmpeg, "-nostdin", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "concat", "-safe", "0", "-i", str(concat),
            "-ar", "48000", "-ac", "1", str(path),
        ],
        check=True,
        capture_output=True,
    )
    return path


def _contact_sheet(frames: list, dest: Path) -> None:
    from PIL import Image

    tiles = [Image.open(p).convert("RGB").resize((180, 320)) for p in frames]
    cols = 8
    rows = math.ceil(len(tiles) / cols)
    sheet = Image.new("RGB", (cols * 180, rows * 320), (12, 12, 12))
    for idx, tile in enumerate(tiles):
        sheet.paste(tile, ((idx % cols) * 180, (idx // cols) * 320))
    sheet.save(dest, format="PNG")


def main() -> int:
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    TMP_DIR.mkdir(parents=True, exist_ok=True)
    work = TMP_DIR / f"e2e_pilot_{os.getpid()}"
    work.mkdir(parents=True, exist_ok=True)

    lazy_frames = []
    from PIL import Image
    for i in range(16):
        p = work / f"lazy_{i}.png"
        Image.new("RGB", (720, 1280), (50 + i, 48, 52)).save(p)
        lazy_frames.append(p)
    lazy_audio = work / "lazy.wav"
    subprocess.run(
        [
            _ffmpeg(), "-nostdin", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=8.0",
            "-af", "volume=0.35", str(lazy_audio),
        ],
        check=True,
        capture_output=True,
    )
    lazy_res = render_frame_sequence(
        keyframes=lazy_frames,
        audio_path=lazy_audio,
        out_path=work / "lazy.mp4",
        duration_sec=8.0,
        fps=24,
        width=720,
        height=1280,
        animation_mode="cel_frames",
        shot_counts=[4, 4, 4, 4],
        cel_preset="limited_anime",
        data_dir=DATA_DIR,
        improve_mode="auto",
        cinematic_intensity="brutal",
        episode=_lazy_episode(),
    )
    print("NEGATIVE_OK", lazy_res.get("ok"))
    print("NEGATIVE_ERRORS", json.dumps(lazy_res.get("errors") or [], ensure_ascii=False))
    if lazy_res.get("ok"):
        raise SystemExit("lazy frontal pilot rendered; expected fail-closed")
    blob = " ".join(lazy_res.get("errors") or [])
    if "CAM-01" not in blob or "CAM-06" not in blob:
        raise SystemExit(f"lazy pilot missing CAM diagnostics: {blob}")

    episode = prepare_directed_episode(_episode())
    frames = []
    for shot_idx, spec in enumerate(SHOTS):
        for frame_idx in range(4):
            path = work / f"s{shot_idx + 1:02d}_f{frame_idx:02d}.png"
            _draw_shot(path, shot_idx, frame_idx, spec)
            frames.append(path)
    audio = work / "dialogue.wav"
    _make_dialogue(audio, [s["line"] for s in SHOTS])
    sheet = ARTIFACTS / "e2e_pilot_contact_sheet.png"
    _contact_sheet(frames, sheet)
    out_mp4 = ARTIFACTS / "e2e_pilot_brutal_8shot.mp4"
    res = render_frame_sequence(
        keyframes=frames,
        audio_path=audio,
        out_path=out_mp4,
        duration_sec=16.0,
        fps=24,
        width=720,
        height=1280,
        animation_mode="cel_frames",
        shot_counts=[4, 4, 4, 4, 4, 4, 4, 4],
        cel_preset="limited_anime",
        contact_sheet_path=work / "engine_sheet.jpg",
        data_dir=DATA_DIR,
        improve_mode="auto",
        cinematic_intensity="brutal",
        episode=episode,
        crossfade_frames=4,
    )
    print("POSITIVE_RENDER", json.dumps({k: res.get(k) for k in ("ok", "errors", "duration_sec", "shot_count", "animation_mode")}, ensure_ascii=False))
    if not res.get("ok"):
        raise SystemExit(f"positive render failed: {res}")
    qa = verify_rendered_video(
        out_mp4,
        expected_width=720,
        expected_height=1280,
        expected_fps=24,
        audio_mode="tts",
        require_audio=True,
    )
    qa_dict = qa.to_dict() if hasattr(qa, "to_dict") else dict(qa)
    print("VIDEO_QA", json.dumps(qa_dict, ensure_ascii=False)[:2000])
    intervals, duration = detect_silence_intervals(out_mp4)
    long_sil = [iv for iv in intervals if (iv[1] - iv[0]) >= 0.20]
    windows = [{"start_sec": i * 2.0, "end_sec": (i + 1) * 2.0} for i in range(8)]
    jumps = detect_loudness_jumps(out_mp4, windows)
    print("SILENCE", long_sil, "DUR", duration)
    print("JUMPS", json.dumps(jumps, ensure_ascii=False)[:1500])
    if long_sil:
        raise SystemExit(f"silence gate failed: {long_sil}")
    if any(j.get("fail") for j in jumps):
        raise SystemExit(f"loudness jump failed: {jumps}")
    if not qa_dict.get("ok"):
        raise SystemExit(f"video_qa failed: {qa_dict}")
    peak = float((res.get("qa_report") or {}).get("peak_rss_mib") or 0.0)
    print("PEAK_RSS", peak)
    if peak and peak >= 235.0:
        raise SystemExit(f"RSS budget exceeded: {peak}")
    print("ARTIFACTS", str(out_mp4), str(sheet))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
