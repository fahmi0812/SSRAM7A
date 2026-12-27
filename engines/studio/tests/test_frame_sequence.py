"""Tests for frame_sequence_tts renderer, pose motion QA, remake routing, and onboarding defaults."""
import json
import os
import shutil
import subprocess
import sys
import unittest
import uuid
from pathlib import Path
from typing import List

from studio import comic_plan, onboarding, remake
from studio.frame_sequence import (
    ANIMATION_MODES,
    CADENCE_PRESETS,
    CEL_FRAME_PRESETS,
    DEFAULT_CEL_PRESET,
    DEFAULT_FPS,
    FPS_PRESETS,
    MAX_RECOMMENDED_FPS,
    MAX_STORY_CUT_RATE_PER_SEC,
    build_cel_frame_schedule,
    build_cel_shot_waves,
    build_pose_schedule,
    build_story_beat_schedule,
    classify_keyframe_motion,
    fps_warning_for,
    measure_distinct_keyframes,
    render_frame_sequence,
    resolve_cadence_swap_interval,
    verify_pose_motion,
    write_simple_ass,
)
from tools.media_qa import verify_rendered_video


def _resolve_tmp_root() -> Path:
    data_dir = Path(os.environ.get("MUSE7_DATA_DIR") or (Path.home() / ".muse7")).expanduser()
    tmp_dir = Path(os.environ.get("TMPDIR") or (data_dir / "tmp")).expanduser()
    tmp_dir.mkdir(parents=True, exist_ok=True)
    return tmp_dir


def _make_pose_images(out_dir: Path, count: int = 4, size: tuple = (720, 1280)) -> List[Path]:
    from PIL import Image, ImageDraw

    w, h = size
    paths: List[Path] = []
    bg_tones = [
        (36, 48, 72),
        (56, 72, 98),
        (74, 96, 124),
        (28, 38, 56),
    ]
    accent_tones = [
        (255, 196, 61),
        (92, 225, 230),
        (255, 110, 110),
        (140, 235, 120),
    ]
    for i in range(count):
        img = Image.new("RGB", (w, h), bg_tones[i % len(bg_tones)])
        draw = ImageDraw.Draw(img)
        # Head & body silhouette shifting luminance strongly across poses.
        cx, cy = w // 2, int(h * 0.42)
        draw.ellipse((cx - 170, cy - 170, cx + 170, cy + 170), fill=(240, 220, 200), outline=(20, 20, 24), width=8)
        draw.rectangle((cx - 190, cy + 165, cx + 190, cy + 560), fill=accent_tones[i % len(accent_tones)], outline=(20, 20, 24), width=8)
        # Mouth shape progression per pose.
        if i % 4 == 0:
            draw.line((cx - 60, cy + 65, cx + 60, cy + 65), fill=(30, 20, 20), width=12)
        elif i % 4 == 1:
            draw.ellipse((cx - 45, cy + 40, cx + 45, cy + 95), fill=(180, 50, 50), outline=(30, 20, 20), width=8)
        elif i % 4 == 2:
            draw.ellipse((cx - 75, cy + 25, cx + 75, cy + 125), fill=(220, 40, 60), outline=(30, 20, 20), width=8)
        else:
            draw.chord((cx - 80, cy + 25, cx + 80, cy + 120), start=0, end=180, fill=(245, 245, 245), outline=(30, 20, 20), width=8)
        # Raised/lowered arm block for clear macro pose delta.
        arm_y = cy + 220 - (i % 3) * 110
        draw.rectangle((cx + 190, arm_y, cx + 310, arm_y + 180), fill=(255, 255, 255), outline=(20, 20, 24), width=8)
        out = out_dir / f"pose_{i}.png"
        img.save(out, format="PNG")
        paths.append(out)
    return paths


def _make_audio_wav(out_path: Path, duration_sec: float = 2.5, amplitude: float = 0.35) -> Path:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg binary not found")
    cmd = [
        ffmpeg,
        "-nostdin",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-f",
        "lavfi",
        "-i",
        f"sine=frequency=440:duration={duration_sec:.3f}",
        "-af",
        f"volume={amplitude:.4f}",
        "-ar",
        "48000",
        "-ac",
        "1",
        str(out_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"Failed to synthesize audio WAV: {proc.stderr}")
    return out_path


class TestFrameSequence(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp_root = _resolve_tmp_root()
        self.work_dir = self._tmp_root / f"test_frame_seq_{uuid.uuid4().hex}"
        self.work_dir.mkdir(parents=True, exist_ok=True)
        self.data_dir = self.work_dir / "data"
        self.data_dir.mkdir(parents=True, exist_ok=True)

    def tearDown(self) -> None:
        if self.work_dir.exists():
            shutil.rmtree(self.work_dir, ignore_errors=True)

    def test_build_pose_schedule_intro_swap_hold_outro(self) -> None:
        paths = [self.work_dir / f"p{i}.png" for i in range(4)]
        fps = 24
        duration_sec = 5.0
        total_frames = int(round(duration_sec * fps))
        # Speech window [0.5, 2.0], then silence hold [2.0, 4.7] (> 1.8s so anti-freeze must trigger).
        schedule = build_pose_schedule(
            paths,
            duration_sec,
            fps=fps,
            speech_intervals=[(0.5, 2.0)],
            swap_interval_sec=0.22,
        )
        self.assertGreaterEqual(len(schedule), 5)
        frame_sum = sum(int(s["end_frame"]) - int(s["start_frame"]) for s in schedule)
        self.assertEqual(frame_sum, total_frames)
        self.assertEqual(schedule[0]["start_frame"], 0)
        self.assertEqual(schedule[-1]["end_frame"], total_frames)
        # Contiguous non-overlapping frame ranges.
        for prev, curr in zip(schedule, schedule[1:]):
            self.assertEqual(prev["end_frame"], curr["start_frame"])

        self.assertEqual(schedule[0]["role"], "intro")
        self.assertEqual(Path(schedule[0]["path"]).name, "p0.png")
        self.assertEqual(schedule[-1]["role"], "outro")
        self.assertEqual(Path(schedule[-1]["path"]).name, "p3.png")

        # Speech swaps happen around ~0.22s (approx 5 frames @ 24fps).
        speak_entries = [s for s in schedule if s["role"] == "speak"]
        self.assertGreaterEqual(len(speak_entries), 3)
        for seg in speak_entries:
            self.assertLessEqual(float(seg["duration_sec"]), 0.45)

        # Anti-freeze: no single silence hold segment stays frozen >= 1.8s.
        hold_entries = [s for s in schedule if s["role"] == "hold"]
        self.assertTrue(hold_entries)
        for seg in hold_entries:
            self.assertLess(float(seg["duration_sec"]), 1.8)

    def test_measure_distinct_keyframes_rejects_duplicates_and_accepts_local_edit(self) -> None:
        from PIL import Image, ImageDraw

        base_path = self.work_dir / "base.png"
        dup_path = self.work_dir / "dup.png"
        local_edit_path = self.work_dir / "local_edit.png"

        img = Image.new("RGB", (512, 512), (40, 50, 70))
        draw = ImageDraw.Draw(img)
        draw.rectangle((64, 64, 448, 448), fill=(110, 120, 140))
        img.save(base_path, format="PNG")
        shutil.copy2(base_path, dup_path)

        # Small local mouth/patch edit on otherwise identical locked background.
        edited = img.copy()
        edraw = ImageDraw.Draw(edited)
        edraw.rectangle((230, 300, 280, 330), fill=(250, 250, 250))
        edited.save(local_edit_path, format="PNG")

        distinct_dup = measure_distinct_keyframes([base_path, dup_path])
        self.assertEqual(len(distinct_dup), 1)

        distinct_local = measure_distinct_keyframes([base_path, dup_path, local_edit_path])
        self.assertEqual(len(distinct_local), 2)
        self.assertEqual(Path(distinct_local[0]).name, "base.png")
        self.assertEqual(Path(distinct_local[1]).name, "local_edit.png")

    def test_render_rejects_single_keyframe_and_silent_audio(self) -> None:
        poses = _make_pose_images(self.work_dir, count=2, size=(360, 640))
        audible = _make_audio_wav(self.work_dir / "audible.wav", duration_sec=1.5, amplitude=0.35)
        empty_audio = self.work_dir / "empty.wav"
        empty_audio.write_bytes(b"")
        near_silent = _make_audio_wav(self.work_dir / "near_silent.wav", duration_sec=1.5, amplitude=0.01)

        # Single keyframe fails closed.
        res_one = render_frame_sequence(
            keyframes=[poses[0]],
            audio_path=audible,
            out_path=self.work_dir / "out_one.mp4",
            duration_sec=1.5,
            fps=24,
            width=360,
            height=640,
            data_dir=self.data_dir,
        )
        self.assertFalse(res_one["ok"])
        self.assertEqual(res_one["distinct_keyframes"], 1)

        # Empty audio fails closed.
        res_empty = render_frame_sequence(
            keyframes=poses,
            audio_path=empty_audio,
            out_path=self.work_dir / "out_empty.mp4",
            duration_sec=1.5,
            fps=24,
            width=360,
            height=640,
            data_dir=self.data_dir,
        )
        self.assertFalse(res_empty["ok"])

        # Near-silent audio (max_volume <= -30 dB before loudnorm) fails closed.
        res_silent = render_frame_sequence(
            keyframes=poses,
            audio_path=near_silent,
            out_path=self.work_dir / "out_silent.mp4",
            duration_sec=1.5,
            fps=24,
            width=360,
            height=640,
            data_dir=self.data_dir,
        )
        self.assertFalse(res_silent["ok"])
        self.assertIsNotNone(res_silent["input_max_volume_db"])
        self.assertLessEqual(float(res_silent["input_max_volume_db"]), -30.0)

    def test_media_qa_fails_closed_on_silent_audio(self) -> None:
        ffmpeg = shutil.which("ffmpeg")
        self.assertIsNotNone(ffmpeg)
        mp4 = self.work_dir / "silent_anullsrc.mp4"
        cmd = [
            ffmpeg,
            "-nostdin",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "color=c=navy:s=360x640:r=24:d=2.0",
            "-f",
            "lavfi",
            "-i",
            "anullsrc=channel_layout=stereo:sample_rate=48000",
            "-shortest",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            str(mp4),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 0, proc.stderr)

        qa = verify_rendered_video(
            mp4,
            expected_width=360,
            expected_height=640,
            expected_fps=24,
            audio_mode="tts",
            require_audio=True,
        )
        self.assertFalse(qa.ok)
        self.assertIsNotNone(qa.max_volume_db)
        self.assertLessEqual(float(qa.max_volume_db), -30.0)

    def test_verify_pose_motion_fails_static_zoom_passes_swaps(self) -> None:
        ffmpeg = shutil.which("ffmpeg")
        self.assertIsNotNone(ffmpeg)
        poses = _make_pose_images(self.work_dir, count=3, size=(360, 640))
        schedule = build_pose_schedule(poses, duration_sec=2.0, fps=24)

        # Render 1 static image with 5% zoompan.
        zoom_mp4 = self.work_dir / "static_zoom.mp4"
        cmd_zoom = [
            ffmpeg,
            "-nostdin",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-loop",
            "1",
            "-i",
            str(poses[0]),
            "-vf",
            "zoompan=z='min(1+0.05*on/48,1.05)':d=48:s=360x640:fps=24",
            "-frames:v",
            "48",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(zoom_mp4),
        ]
        proc_zoom = subprocess.run(cmd_zoom, capture_output=True, text=True, check=False)
        self.assertEqual(proc_zoom.returncode, 0, proc_zoom.stderr)

        res_zoom = verify_pose_motion(zoom_mp4, schedule, fps=24, tmp_dir=self.work_dir)
        self.assertFalse(res_zoom["ok"])

        # Render real swapped poses using concat demuxer.
        concat_txt = self.work_dir / "swaps.txt"
        lines: List[str] = []
        for entry in schedule:
            lines.append(f"file '{entry['path']}'")
            lines.append(f"duration {float(entry['duration_sec']):.6f}")
        lines.append(f"file '{schedule[-1]['path']}'")
        concat_txt.write_text("\n".join(lines) + "\n", encoding="utf-8")

        swap_mp4 = self.work_dir / "real_swaps.mp4"
        cmd_swap = [
            ffmpeg,
            "-nostdin",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_txt),
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-r",
            "24",
            "-t",
            "2.0",
            str(swap_mp4),
        ]
        proc_swap = subprocess.run(cmd_swap, capture_output=True, text=True, check=False)
        self.assertEqual(proc_swap.returncode, 0, proc_swap.stderr)

        res_swap = verify_pose_motion(swap_mp4, schedule, fps=24, tmp_dir=self.work_dir)
        self.assertTrue(res_swap["ok"], f"Expected swap motion pass, got {res_swap}")

    def test_remake_stylized_routes_to_frame_sequence(self) -> None:
        stylized_spec = {"visual_style": "stylized_meme_composite"}
        rec = remake.recommend_production_route(stylized_spec, remake_fidelity="concept_1to1")
        self.assertEqual(rec["route"], remake.ROUTE_FRAME_SEQUENCE)
        self.assertIsNone(rec["engine"])
        self.assertTrue(rec["block_stock"])

        for alias in ("frame_foto", "cel_animation", "flipbook"):
            resolved = remake.resolve_production_route(
                alias,
                source_visual_spec=stylized_spec,
                remake_fidelity="concept_1to1",
            )
            self.assertEqual(resolved["route"], remake.ROUTE_FRAME_SEQUENCE)
            self.assertIsNone(resolved["engine"])

        produced = remake.produce_remake(
            plan={"source_visual_spec": stylized_spec, "remake_fidelity": "concept_1to1"},
            source_visual_spec=stylized_spec,
            remake_fidelity="concept_1to1",
            allow_unverified_source=True,
            persist=False,
        )
        self.assertEqual(produced["status"], "awaiting_keyframes")
        self.assertIsNone(produced["engine"])

        with self.assertRaises(ValueError):
            remake.resolve_production_route(
                remake.ROUTE_STATIC_SLIDESHOW,
                source_visual_spec=stylized_spec,
                remake_fidelity="concept_1to1",
            )

        opt_in = remake.resolve_production_route(
            "seedance_2_6",
            source_visual_spec=stylized_spec,
            remake_fidelity="concept_1to1",
        )
        self.assertTrue(opt_in.get("user_opt_in"))
        self.assertEqual(opt_in.get("engine"), "seedance_2_6")

    def test_onboarding_and_comic_plan_defaults(self) -> None:
        self.assertEqual(comic_plan.EPISODE_DEFAULTS["asset_mode"], "frame_sequence_tts")
        self.assertEqual(comic_plan.EPISODE_DEFAULTS["audio_mode"], "tts")
        self.assertIn("frame_sequence_tts", onboarding.VALID_REMAKE_FOOTAGE_SOURCES)

        ugc_s2 = onboarding._build_step_card(2, {"creator_track": "ugc"})
        self.assertEqual(ugc_s2["asset_mode"], "frame_sequence_tts")
        self.assertEqual(ugc_s2["audio_mode"], "tts")

        komik_s2 = onboarding._build_step_card(2, {"creator_track": "komik"})
        self.assertEqual(komik_s2["asset_mode"], "frame_sequence_tts")
        self.assertEqual(komik_s2["audio_mode"], "tts")

        remake_s2 = onboarding._build_step_card(2, {"creator_track": "remake_viral"})
        source_ids = [item["id"] for item in remake_s2.get("footage_sources", [])]
        self.assertIn("frame_sequence_tts", source_ids)

    def test_render_frame_sequence_end_to_end(self) -> None:
        poses = _make_pose_images(self.work_dir, count=4, size=(720, 1280))
        audio = _make_audio_wav(self.work_dir / "voice_25.wav", duration_sec=2.5, amplitude=0.35)
        out_mp4 = self.work_dir / "e2e.mp4"
        contact_sheet = self.work_dir / "e2e_sheet.jpg"
        subs = [
            {"start": 0.0, "end": 1.2, "text": "Halo"},
            {"start": 1.2, "end": 2.5, "text": "Dunia"},
        ]

        res = render_frame_sequence(
            keyframes=poses,
            audio_path=audio,
            out_path=out_mp4,
            duration_sec=2.5,
            fps=24,
            width=720,
            height=1280,
            subtitles=subs,
            contact_sheet_path=contact_sheet,
            data_dir=self.data_dir,
        )
        self.assertTrue(res["ok"], f"render_frame_sequence failed: {res}")
        self.assertTrue(out_mp4.is_file())
        self.assertTrue(contact_sheet.is_file())
        self.assertTrue(res["qa_report"]["ok"])
        self.assertTrue(res["pose_motion"]["ok"])
        self.assertGreater(float(res["qa_report"]["max_volume_db"]), -30.0)

        # CLI end-to-end check.
        cli_mp4 = self.work_dir / "cli_e2e.mp4"
        cli_sheet = self.work_dir / "cli_sheet.jpg"
        env = dict(os.environ)
        env["MUSE7_DATA_DIR"] = str(self.data_dir)
        env["TMPDIR"] = str(self._tmp_root)
        proc = subprocess.run(
            [
                sys.executable,
                "-m",
                "cli.muse7_ctl",
                "studio",
                "frame-seq",
                "--keyframes",
                ",".join(str(p) for p in poses),
                "--audio",
                str(audio),
                "--out",
                str(cli_mp4),
                "--duration",
                "2.5",
                "--fps",
                "24",
                "--width",
                "720",
                "--height",
                "1280",
                "--subtitles-json",
                json.dumps(subs),
                "--contact-sheet",
                str(cli_sheet),
                "--json",
            ],
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, f"CLI failed: {proc.stdout}\n{proc.stderr}")
        payload = json.loads(proc.stdout)
        self.assertTrue(payload["ok"], f"CLI envelope not ok: {payload}")
        self.assertTrue(cli_mp4.is_file())
        self.assertTrue(cli_sheet.is_file())

    def test_cinematography_playbook_json_and_camera_4axis_refs(self) -> None:
        repo_root = Path(__file__).resolve().parent.parent
        playbook_path = repo_root / "assets" / "cinematography_playbook.json"
        cam4_path = repo_root / "assets" / "camera_grammars" / "camera_4axis.json"
        self.assertTrue(playbook_path.is_file())
        self.assertTrue(cam4_path.is_file())

        playbook = json.loads(playbook_path.read_text(encoding="utf-8"))
        cam4 = json.loads(cam4_path.read_text(encoding="utf-8"))
        valid_cam_ids = set(cam4.keys())

        self.assertEqual(playbook["schema_version"], "1.0")
        self.assertEqual(playbook["source"]["grid_posts_scanned"], 244)
        self.assertIn("24", playbook["fps_presets"])
        self.assertIn("30", playbook["fps_presets"])
        self.assertIn("60", playbook["fps_presets"])
        self.assertIn("120", playbook["fps_avoid"])
        self.assertEqual(
            set(playbook["cadence_presets"].keys()),
            {"speech_022", "on_3s", "on_2s", "on_1s"},
        )
        self.assertEqual(len(playbook["style_skins"]), 9)
        self.assertEqual(len(playbook["product_ad_formats"]), 12)
        self.assertTrue(playbook["unverified_claims_excluded"])
        excluded_blob = " ".join(playbook["unverified_claims_excluded"])
        self.assertIn("GPT-6 Astra", excluded_blob)
        self.assertIn("Claude Opus 5.5", excluded_blob)

        cam_funcs = playbook["camera_functions"]
        self.assertGreaterEqual(len(cam_funcs), 15)
        for name, spec in cam_funcs.items():
            mapped = spec.get("muse7_camera_4axis_map") or []
            for cam_id in mapped:
                self.assertIn(
                    cam_id,
                    valid_cam_ids,
                    f"camera_functions.{name} references unknown camera_4axis ID {cam_id!r}",
                )

    def test_fps_presets_cadence_resolution_and_warning(self) -> None:
        self.assertEqual(FPS_PRESETS, (24, 30, 60))
        self.assertEqual(DEFAULT_FPS, 24)
        self.assertEqual(MAX_RECOMMENDED_FPS, 60)
        self.assertEqual(resolve_cadence_swap_interval("speech_022"), 0.22)
        self.assertEqual(resolve_cadence_swap_interval("on_3s"), 0.125)
        self.assertEqual(resolve_cadence_swap_interval("on_2s"), 0.083)
        self.assertEqual(resolve_cadence_swap_interval("on_1s"), 0.042)
        self.assertEqual(resolve_cadence_swap_interval("on_6s"), 0.25)
        self.assertEqual(resolve_cadence_swap_interval("on_4s"), 0.167)
        self.assertEqual(resolve_cadence_swap_interval(None, 0.18), 0.18)
        self.assertEqual(
            set(CADENCE_PRESETS.keys()),
            {"speech_022", "on_6s", "on_4s", "on_3s", "on_2s", "on_1s"},
        )

        with self.assertRaises(ValueError):
            resolve_cadence_swap_interval("invalid_cadence")

        self.assertIsNone(fps_warning_for(24))
        self.assertIsNone(fps_warning_for(30))
        self.assertIsNone(fps_warning_for(60))
        warn_120 = fps_warning_for(120)
        self.assertIsNotNone(warn_120)
        self.assertIn("120", str(warn_120))

        # Fast fail-closed check: fps=120 carries fps_warning without rendering a 120fps video.
        empty_audio = self.work_dir / "empty_120.wav"
        empty_audio.write_bytes(b"")
        res = render_frame_sequence(
            keyframes=[],
            audio_path=empty_audio,
            out_path=self.work_dir / "out_120.mp4",
            fps=120,
            cadence="on_2s",
            data_dir=self.data_dir,
        )
        self.assertFalse(res["ok"])
        self.assertIsNotNone(res["fps_warning"])
        self.assertEqual(res["cadence_swap_interval_sec"], 0.083)

    def test_onboarding_cards_expose_fps_and_cadence_options(self) -> None:
        for track, step in (
            ("ugc", 2),
            ("ugc", 3),
            ("komik", 2),
            ("komik", 3),
            ("remake_viral", 2),
            ("remake_viral", 3),
        ):
            card = onboarding._build_step_card(step, {"creator_track": track})
            self.assertIn("fps_options", card, f"Missing fps_options on {track} step {step}")
            self.assertEqual(card["fps_options"]["default"], 24)
            fps_vals = [opt["fps"] for opt in card["fps_options"]["options"]]
            self.assertEqual(fps_vals, [24, 30, 60])
            self.assertIn("120", card["fps_options"]["avoid_note"])
            self.assertIn("cadence_options", card, f"Missing cadence_options on {track} step {step}")
            cad_ids = [opt["id"] for opt in card["cadence_options"]]
            self.assertEqual(cad_ids, ["speech_022", "on_3s", "on_2s"])

    def test_cli_frame_seq_help_includes_cadence_and_swap_interval(self) -> None:
        env = dict(os.environ)
        env["MUSE7_DATA_DIR"] = str(self.data_dir)
        env["TMPDIR"] = str(self._tmp_root)
        proc = subprocess.run(
            [sys.executable, "-m", "cli.muse7_ctl", "studio", "frame-seq", "--help"],
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("--cadence", proc.stdout)
        self.assertIn("--swap-interval", proc.stdout)
        self.assertIn("--animation-mode", proc.stdout)
        self.assertIn("--crossfade-frames", proc.stdout)
        self.assertIn("preset: 24=", proc.stdout)

    def test_classify_keyframe_motion_auto_detects_story_beats_vs_lip_sync(self) -> None:
        from PIL import Image, ImageDraw

        # High global difference across poses -> story_beats.
        full_dir = self.work_dir / "full_poses"
        full_dir.mkdir(parents=True, exist_ok=True)
        full_poses = _make_pose_images(full_dir, count=4, size=(360, 640))
        self.assertEqual(ANIMATION_MODES, ("auto", "story_beats", "lip_sync_cel", "cel_frames"))
        self.assertEqual(classify_keyframe_motion(full_poses), "story_beats")

        # Locked background with only small mouth patch changes -> lip_sync_cel.
        lip_dir = self.work_dir / "lip_poses"
        lip_dir.mkdir(parents=True, exist_ok=True)
        base = Image.new("RGB", (360, 640), (40, 50, 70))
        draw = ImageDraw.Draw(base)
        draw.rectangle((40, 40, 320, 600), fill=(95, 110, 130))
        lip_paths: List[Path] = []
        for i in range(4):
            frame = base.copy()
            fd = ImageDraw.Draw(frame)
            fd.rectangle((160, 290, 200, 305 + i * 4), fill=(250, 250, 250))
            out = lip_dir / f"lip_{i}.png"
            frame.save(out, format="PNG")
            lip_paths.append(out)
        self.assertEqual(classify_keyframe_motion(lip_paths), "lip_sync_cel")

    def test_build_story_beat_schedule_sequential_no_pingpong(self) -> None:
        paths = [self.work_dir / f"p{i}.png" for i in range(4)]
        subs = [
            {"start": 0.0, "end": 2.0, "text": "Beat satu"},
            {"start": 2.0, "end": 4.2, "text": "Beat dua"},
            {"start": 4.2, "end": 6.5, "text": "Beat tiga"},
            {"start": 6.5, "end": 10.0, "text": "Beat empat klimaks"},
        ]
        sched = build_story_beat_schedule(paths, 10.0, fps=24, subtitles=subs, transition_frames=6)
        self.assertEqual(len(sched), 4)
        self.assertEqual([Path(s["path"]).name for s in sched], ["p0.png", "p1.png", "p2.png", "p3.png"])
        self.assertEqual(sched[0]["role"], "intro")
        self.assertEqual(sched[0]["transition_in"], "none")
        self.assertEqual(sched[-1]["role"], "outro")
        self.assertEqual(sched[-1]["transition_in"], "fadewhite")
        # Full climax hold on last pose.
        self.assertGreaterEqual(float(sched[-1]["duration_sec"]), 3.0)
        # Contiguous frame ranges covering full 240 frames.
        self.assertEqual(sched[0]["start_frame"], 0)
        self.assertEqual(sched[-1]["end_frame"], 240)
        for prev, curr in zip(sched, sched[1:]):
            self.assertEqual(prev["end_frame"], curr["start_frame"])
        # Distinct camera moves per beat.
        moves = [s["camera_move"] for s in sched]
        self.assertEqual(len(set(moves)), 4)

    def test_verify_pose_motion_flags_strobe_rate(self) -> None:
        ffmpeg = shutil.which("ffmpeg")
        self.assertIsNotNone(ffmpeg)
        poses = _make_pose_images(self.work_dir, count=3, size=(360, 640))
        # Build a pathological ~4.7 cut/s schedule over 2.0s (10 segments -> 9 swaps -> 4.5 cut/s).
        bad_schedule: List[dict] = []
        for i in range(10):
            s = i * 0.2
            e = (i + 1) * 0.2
            bad_schedule.append(
                {
                    "path": str(poses[i % len(poses)]),
                    "start_frame": int(round(s * 24)),
                    "end_frame": int(round(e * 24)),
                    "start_sec": round(s, 4),
                    "end_sec": round(e, 4),
                    "duration_sec": 0.2,
                    "role": "speak",
                }
            )
        dummy_mp4 = self.work_dir / "strobe.mp4"
        cmd = [
            ffmpeg,
            "-nostdin",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "color=c=blue:s=360x640:r=24:d=2.0",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(dummy_mp4),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 0, proc.stderr)

        res = verify_pose_motion(
            dummy_mp4,
            bad_schedule,
            fps=24,
            animation_mode="story_beats",
            duration_sec=2.0,
            tmp_dir=self.work_dir,
        )
        self.assertFalse(res["ok"])
        self.assertGreater(float(res["cut_rate_per_sec"]), MAX_STORY_CUT_RATE_PER_SEC)
        self.assertIsNotNone(res["strobe_warning"])

    def test_render_story_beats_end_to_end(self) -> None:
        poses = _make_pose_images(self.work_dir, count=4, size=(720, 1280))
        audio = _make_audio_wav(self.work_dir / "story_30.wav", duration_sec=3.0, amplitude=0.35)
        out_mp4 = self.work_dir / "story_beats.mp4"
        ass_file = self.work_dir / "story_beats.ass"
        subs = [
            {"start": 0.0, "end": 0.75, "text": "Satu"},
            {"start": 0.75, "end": 1.5, "text": "Dua"},
            {"start": 1.5, "end": 2.25, "text": "Tiga"},
            {"start": 2.25, "end": 3.0, "text": "Empat"},
        ]

        write_simple_ass(subs, ass_file, width=720, height=1280)
        ass_text = ass_file.read_text(encoding="utf-8")
        # Portrait MarginV = int(0.14 * 1280) = 179 and subtle fad(80,80).
        self.assertIn(f",{int(0.14 * 1280)},1", ass_text)
        self.assertIn(r"{\fad(80,80)}", ass_text)

        res = render_frame_sequence(
            keyframes=poses,
            audio_path=audio,
            out_path=out_mp4,
            duration_sec=3.0,
            fps=24,
            width=720,
            height=1280,
            subtitles=subs,
            crossfade_frames=6,
            animation_mode="story_beats",
            data_dir=self.data_dir,
        )
        self.assertTrue(res["ok"], f"story_beats render failed: {res}")
        self.assertEqual(res["animation_mode"], "story_beats")
        self.assertLessEqual(float(res["cut_rate_per_sec"]), MAX_STORY_CUT_RATE_PER_SEC)
        self.assertIsNone(res["strobe_warning"])
        self.assertTrue(res["qa_report"]["ok"])
        self.assertTrue(res["pose_motion"]["ok"])
        self.assertEqual(len(res["schedule"]), 4)
        self.assertTrue(out_mp4.is_file())

    def test_story_beat_schedule_fallback_and_hard_cut_branch(self) -> None:
        paths = [self.work_dir / f"p{i}.png" for i in range(4)]

        # subtitles=None falls back to even frame partitioning.
        sched_none = build_story_beat_schedule(paths, 4.0, fps=24, subtitles=None, transition_frames=6)
        self.assertEqual(len(sched_none), 4)
        self.assertEqual([s["start_frame"] for s in sched_none], [0, 24, 48, 72])
        self.assertEqual(sched_none[-1]["end_frame"], 96)

        # len(subtitles) < K also falls back to even partitioning.
        short_subs = [
            {"start": 0.0, "end": 2.0, "text": "Satu"},
            {"start": 2.0, "end": 4.0, "text": "Dua"},
        ]
        sched_short = build_story_beat_schedule(paths, 4.0, fps=24, subtitles=short_subs, transition_frames=6)
        self.assertEqual([s["start_frame"] for s in sched_short], [0, 24, 48, 72])
        self.assertEqual(sched_short[-1]["end_frame"], 96)

        # crossfade_frames=0 exercises the hard-cut concat branch in render_frame_sequence.
        poses = _make_pose_images(self.work_dir, count=3, size=(360, 640))
        audio = _make_audio_wav(self.work_dir / "hardcut.wav", duration_sec=2.0, amplitude=0.35)
        out_mp4 = self.work_dir / "hardcut.mp4"
        res = render_frame_sequence(
            keyframes=poses,
            audio_path=audio,
            out_path=out_mp4,
            duration_sec=2.0,
            fps=24,
            width=360,
            height=640,
            crossfade_frames=0,
            animation_mode="story_beats",
            data_dir=self.data_dir,
        )
        self.assertTrue(res["ok"], f"hard-cut story_beats render failed: {res}")
        self.assertTrue(res["qa_report"]["ok"])
        self.assertTrue(res["pose_motion"]["ok"])
        self.assertEqual(len(res["schedule"]), 3)
        self.assertTrue(out_mp4.is_file())

    def test_story_beat_camera_motion_smooth_no_sawtooth(self) -> None:
        from PIL import Image, ImageDraw
        from studio.frame_sequence import _build_beat_camera_filter, _make_coordinator

        ffmpeg = shutil.which("ffmpeg")
        self.assertIsNotNone(ffmpeg)
        assert ffmpeg is not None

        # High-contrast checkerboard + vertical/horizontal stripes expose integer snapping immediately.
        w, h, fps, n_frames = 360, 640, 24, 32
        img = Image.new("RGB", (w, h), (15, 15, 20))
        draw = ImageDraw.Draw(img)
        cell = 16
        for gy in range(0, h, cell):
            for gx in range(0, w, cell):
                if ((gx // cell) + (gy // cell)) % 2 == 0:
                    draw.rectangle((gx, gy, gx + cell - 1, gy + cell - 1), fill=(245, 245, 240))
        hi_contrast = self.work_dir / "hi_contrast.png"
        img.save(hi_contrast, format="PNG")

        out_mp4 = self.work_dir / "smooth_beat.mp4"
        vf = _build_beat_camera_filter("reveal_pull_out", w, h, n_frames, fps)
        coord = _make_coordinator(self.data_dir)
        cmd = [
            ffmpeg,
            "-nostdin",
            "-protocol_whitelist",
            "file,pipe",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-threads",
            "1",
            "-filter_threads",
            "1",
            "-loop",
            "1",
            "-framerate",
            str(fps),
            "-i",
            str(hi_contrast),
            "-vf",
            vf,
            "-frames:v",
            str(n_frames),
            "-c:v",
            "libx264",
            "-preset",
            "superfast",
            "-crf",
            "19",
            "-pix_fmt",
            "yuv420p",
            "-r",
            str(fps),
            "-an",
            str(out_mp4),
        ]
        res = coord.run_worker(cmd, timeout_sec=60.0)
        self.assertEqual(res.exit_code, 0, res.stderr)

        raw_w, raw_h = 180, 320
        proc = subprocess.run(
            [
                ffmpeg,
                "-nostdin",
                "-hide_banner",
                "-loglevel",
                "error",
                "-i",
                str(out_mp4),
                "-frames:v",
                "21",
                "-vf",
                f"scale={raw_w}:{raw_h},format=gray",
                "-f",
                "rawvideo",
                "-",
            ],
            capture_output=True,
            check=True,
        )
        fsz = raw_w * raw_h
        mads: List[float] = []
        for i in range(20):
            a = proc.stdout[i * fsz : (i + 1) * fsz]
            b = proc.stdout[(i + 1) * fsz : (i + 2) * fsz]
            mads.append(sum(abs(x - y) for x, y in zip(a, b)) / float(fsz))
        sorted_mads = sorted(mads)
        median_mad = (sorted_mads[9] + sorted_mads[10]) / 2.0
        self.assertGreater(median_mad, 0.0)
        self.assertLessEqual(
            max(mads),
            median_mad * 3.0,
            f"Intra-beat MAD sawtooth detected: max={max(mads):.2f}, median={median_mad:.2f}, mads={mads}",
        )

    def test_presets_playbook_loader_and_validation(self) -> None:
        from studio.presets import (
            load_cinematography_playbook,
            lookup_camera_function,
            resolve_playbook_fragment,
        )

        pb = load_cinematography_playbook()
        self.assertEqual(pb["schema_version"], "1.0")
        self.assertIn("golden_hour", pb["lighting_roles"]["setups"])

        self.assertEqual(resolve_playbook_fragment(), "")
        self.assertEqual(
            resolve_playbook_fragment(lighting="   ", style_skin="", controlled_axis=None),
            "",
        )

        frag = resolve_playbook_fragment(
            lighting="Golden_Hour",
            style_skin="Gouache_2D",
            controlled_axis="LIGHTING",
        )
        self.assertIn("lighting setup (golden_hour):", frag)
        self.assertIn("style skin: gouache 2d", frag)
        self.assertIn(
            "controlled comparison: lock character/location/prompt/camera, vary only lighting",
            frag,
        )

        with self.assertRaises(ValueError) as ctx_light:
            resolve_playbook_fragment(lighting="unknown_lighting")
        self.assertIn("golden_hour", str(ctx_light.exception))

        with self.assertRaises(ValueError) as ctx_skin:
            resolve_playbook_fragment(style_skin="unknown_skin")
        self.assertIn("gouache_2d", str(ctx_skin.exception))

        with self.assertRaises(ValueError) as ctx_axis:
            resolve_playbook_fragment(controlled_axis="unknown_axis")
        self.assertIn("lighting", str(ctx_axis.exception))

        cam_info = lookup_camera_function("push_in_subtle")
        self.assertIsNotNone(cam_info)
        assert cam_info is not None
        self.assertEqual(cam_info["id"], "push_in")
        self.assertTrue(cam_info["dramatic_function"])
        self.assertTrue(cam_info["frame_seq_tip"])
        self.assertIsNone(lookup_camera_function("nonexistent_camera_move"))
        self.assertIsNone(lookup_camera_function(""))

    def test_brief_compiler_injects_playbook_without_schema_change(self) -> None:
        from studio.brief_compiler import compile_from_prompt, compile_from_spec

        base_ep = compile_from_prompt(
            "Tips kopi seduh manual di pagi hari",
            episode_id="pb-base-ep",
            save=False,
        )
        self.assertEqual(base_ep["schema_version"], "3.1")
        for sc in base_ep["scenes"]:
            self.assertNotIn("lighting setup (", sc["visual_prompt"])
            self.assertNotIn("style skin:", sc["visual_prompt"])
            self.assertNotIn("controlled comparison:", sc["visual_prompt"])

        pb_ep = compile_from_prompt(
            "Tips kopi seduh manual di pagi hari",
            episode_id="pb-opt-ep",
            lighting="golden_hour",
            style_skin="gouache_2d",
            controlled_axis="lighting",
            save=False,
        )
        self.assertEqual(pb_ep["schema_version"], "3.1")
        self.assertEqual(set(pb_ep.keys()), set(base_ep.keys()))
        for sc in pb_ep["scenes"]:
            self.assertIn("lighting setup (golden_hour):", sc["visual_prompt"])
            self.assertIn("style skin: gouache 2d", sc["visual_prompt"])
            self.assertIn(
                "controlled comparison: lock character/location/prompt/camera, vary only lighting",
                sc["visual_prompt"],
            )

        spec_ep = compile_from_spec(
            {
                "title": "Uji Playbook Spec",
                "topic": "Perbandingan pencahayaan kopi seduh manual",
                "lighting": "chiaroscuro",
                "style_skin": "hand_painted_cel",
                "controlled_axis": "camera_angle",
                "scenes": [
                    {
                        "scene_id": "S01",
                        "duration_sec": 3.0,
                        "narration": "Cahaya tegas mengubah suasana adegan kopi.",
                        "visual_prompt": "close-up pour over coffee brewer",
                    },
                    {
                        "scene_id": "S02",
                        "duration_sec": 3.0,
                        "narration": "Kunci subjek lalu bandingkan satu sumbu.",
                        "visual_prompt": "side view pour over coffee brewer",
                    },
                    {
                        "scene_id": "S03",
                        "duration_sec": 3.0,
                        "narration": "Hasil uji terlihat jelas tanpa bias.",
                        "visual_prompt": "final cup of manual brew coffee",
                    },
                ],
            },
            episode_id="pb-spec-ep",
            save=False,
        )
        self.assertEqual(spec_ep["schema_version"], "3.1")
        for sc in spec_ep["scenes"]:
            self.assertIn("lighting setup (chiaroscuro):", sc["visual_prompt"])
            self.assertIn("style skin: hand painted cel", sc["visual_prompt"])
            self.assertIn(
                "controlled comparison: lock character/location/prompt/camera, vary only camera_angle",
                sc["visual_prompt"],
            )

    def test_prompt_compiler_frame_seq_lock_and_resume_cmd(self) -> None:
        from studio.brief_compiler import compile_from_prompt
        from studio.prompt_compiler import compile_host_syscall_batch, export_external_prompts

        ep = compile_from_prompt(
            "Tips kopi seduh manual",
            episode_id="pb-prompt-ep",
            asset_mode="frame_sequence_tts",
            save=False,
        )
        ep["scenes"][0]["camera"]["motion"] = "push_in_subtle"
        ep_dir = self.work_dir / "ep_pb"
        ep_dir.mkdir(parents=True, exist_ok=True)

        batch = compile_host_syscall_batch(ep, ep_dir, data_dir=self.data_dir)
        self.assertEqual(batch.max_calls, 4)
        self.assertEqual(
            batch.resume_command,
            "muse7agency studio step --episode pb-prompt-ep --json",
        )
        self.assertNotIn("--reconcile-fallback", batch.resume_command)
        self.assertGreaterEqual(len(batch.items), 2)
        first_variant = batch.items[1]
        self.assertEqual(first_variant.role, "pose_variant")
        self.assertIn(
            "Lock first-frame identity, outfit, background, lighting",
            first_variant.prompt,
        )
        self.assertIn("re-compose camera per shot", first_variant.prompt)
        self.assertIn("camera dramatic function (push_in):", first_variant.prompt)

        prompts_path = export_external_prompts(ep, ep_dir, data_dir=self.data_dir)
        exported = json.loads(prompts_path.read_text(encoding="utf-8"))
        s01 = exported["scenes"][0]
        self.assertEqual(s01["camera_motion"], "push_in_subtle")
        self.assertIn("dramatic_function", s01)
        self.assertIn("frame_seq_tip", s01)
        self.assertTrue(s01["dramatic_function"])
        self.assertTrue(s01["frame_seq_tip"])

    def test_cli_studio_brief_playbook_flags_help(self) -> None:
        env = dict(os.environ)
        env["MUSE7_DATA_DIR"] = str(self.data_dir)
        env["TMPDIR"] = str(self._tmp_root)
        proc = subprocess.run(
            [sys.executable, "-m", "cli.muse7_ctl", "studio", "brief", "--help"],
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("--lighting", proc.stdout)
        self.assertIn("--style-skin", proc.stdout)
        self.assertIn("--controlled-axis", proc.stdout)
        self.assertIn("golden_hour", proc.stdout)
        self.assertIn("gouache_2d", proc.stdout)
        self.assertIn("camera_move", proc.stdout)

    def test_cel_frame_presets_and_shot_waves(self) -> None:
        self.assertEqual(DEFAULT_CEL_PRESET, "limited_anime")
        self.assertEqual(
            set(CEL_FRAME_PRESETS.keys()),
            {"limited_anime", "cel_classic", "tv_on_2s"},
        )
        self.assertEqual(CEL_FRAME_PRESETS["limited_anime"]["frames_per_shot"], 4)
        self.assertEqual(CEL_FRAME_PRESETS["cel_classic"]["frames_per_shot"], 8)
        self.assertEqual(CEL_FRAME_PRESETS["tv_on_2s"]["frames_per_shot"], 12)

        scenes = [
            {"scene_id": "S01", "visual_prompt": "hero raises sword"},
            {"scene_id": "S02", "visual_prompt": "hero dashes forward"},
            {"scene_id": "S03", "visual_prompt": "hero lands strike"},
        ]
        plan = build_cel_shot_waves(scenes, anchor_prompt="ref sheet", cel_preset="limited_anime")
        self.assertEqual(plan["total_shots"], 3)
        self.assertEqual(plan["total_frames"], 12)
        self.assertEqual(plan["total_image_calls"], 13)
        self.assertEqual(plan["total_waves"], 4)
        self.assertTrue(all(1 <= len(w) <= 4 for w in plan["waves"]))
        self.assertIsNone(plan["waves"][0][0]["depends_on"])
        self.assertEqual(plan["waves"][0][0]["shot_id"], "S00")
        for wave in plan["waves"]:
            for item in wave:
                if item["phase"] != "anchor":
                    self.assertTrue(str(item["depends_on"]).startswith("S"))
                    self.assertIn("advance character/prop motion phase to", item["prompt"])

        plan_locked = build_cel_shot_waves(
            scenes,
            cel_preset="cel_classic",
            max_calls_per_wave=4,
            anchor_locked=True,
        )
        self.assertEqual(plan_locked["total_frames"], 24)
        self.assertEqual(plan_locked["total_image_calls"], 24)
        self.assertEqual(plan_locked["total_waves"], 6)
        locked_items = [item for w in plan_locked["waves"] for item in w]
        self.assertEqual(locked_items[0]["depends_on"], "S00")
        self.assertTrue(all(str(item["depends_on"]).startswith("S") for item in locked_items))
        self.assertEqual(locked_items[1]["depends_on"], locked_items[0]["target_id"])

        with self.assertRaises(ValueError):
            build_cel_shot_waves(scenes, cel_preset="invalid_preset")
        with self.assertRaises(ValueError):
            build_cel_shot_waves(scenes, max_calls_per_wave=5)
        with self.assertRaises(ValueError):
            build_cel_shot_waves(scenes, max_calls_per_wave=0)

    def test_build_cel_frame_schedule_and_orphan_merge(self) -> None:
        # 5 keyframes with limited_anime (4/shot) merges trailing 1-frame orphan into single 5-frame shot.
        paths = [self.work_dir / f"c{i}.png" for i in range(5)]
        sched = build_cel_frame_schedule(
            paths,
            total_frames=48,
            fps=24,
            shot_transition_frames=4,
            cel_preset="limited_anime",
        )
        self.assertEqual(len(sched), 5)
        self.assertEqual(sum(int(e["duration_frames"]) for e in sched), 48)
        self.assertEqual(len({int(e["shot_index"]) for e in sched}), 1)
        self.assertTrue(all(e["transition_in"] == "none" for e in sched))
        self.assertEqual(sched[0]["role"], "shot_start")
        self.assertEqual(sched[-1]["role"], "shot_end")

        # Explicit 2 shots of 4 frames each -> fade transition on shot 1 start.
        paths8 = [self.work_dir / f"d{i}.png" for i in range(8)]
        sched2 = build_cel_frame_schedule(
            paths8,
            total_frames=64,
            fps=24,
            shot_counts=[4, 4],
            shot_transition_frames=4,
            cel_preset="limited_anime",
        )
        self.assertEqual(sum(int(e["duration_frames"]) for e in sched2), 64)
        self.assertEqual(sched2[0]["transition_in"], "none")
        self.assertEqual(sched2[1]["transition_in"], "none")
        self.assertEqual(sched2[4]["transition_in"], "fade")
        self.assertEqual(sched2[5]["transition_in"], "none")

        with self.assertRaises(ValueError):
            build_cel_frame_schedule(paths8, total_frames=64, shot_counts=[3, 3])

    def test_render_cel_frames_end_to_end_and_strict_target(self) -> None:
        from PIL import Image, ImageDraw

        poses: List[Path] = []
        for i in range(8):
            img = Image.new("RGB", (360, 640), ((30 + i * 28) % 255, (50 + i * 19) % 255, (90 + i * 17) % 255))
            draw = ImageDraw.Draw(img)
            bx = 40 + (i % 4) * 55
            by = 140 + (i // 4) * 170
            draw.ellipse((bx, by, bx + 120, by + 120), fill=(240, 220, 180), outline=(15, 15, 20), width=6)
            draw.rectangle((60 + i * 18, 420 - i * 15, 150 + i * 18, 520 - i * 15), fill=(255, 120 + i * 14, 80))
            out = self.work_dir / f"cel_pose_{i}.png"
            img.save(out, format="PNG")
            poses.append(out)
        audio = _make_audio_wav(self.work_dir / "cel_20.wav", duration_sec=2.0, amplitude=0.35)
        out_mp4 = self.work_dir / "cel_frames.mp4"

        res = render_frame_sequence(
            keyframes=poses,
            audio_path=audio,
            out_path=out_mp4,
            duration_sec=2.0,
            fps=24,
            width=360,
            height=640,
            crossfade_frames=4,
            animation_mode="cel_frames",
            shot_counts=[4, 4],
            cel_preset="limited_anime",
            strict_frame_target=True,
            data_dir=self.data_dir,
        )
        self.assertTrue(res["ok"], f"cel_frames render failed: {res}")
        self.assertEqual(res["animation_mode"], "cel_frames")
        self.assertEqual(res["cel_preset"], "limited_anime")
        self.assertEqual(res["shot_count"], 2)
        self.assertTrue(res["qa_report"]["ok"])
        self.assertTrue(res["pose_motion"]["ok"])
        self.assertTrue(out_mp4.is_file())

        # strict_frame_target=True raises ValueError when too few distinct keyframes.
        with self.assertRaises(ValueError):
            render_frame_sequence(
                keyframes=poses[:2],
                audio_path=audio,
                out_path=self.work_dir / "cel_strict_fail.mp4",
                duration_sec=2.0,
                fps=24,
                width=360,
                height=640,
                animation_mode="cel_frames",
                shot_counts=[4, 4],
                cel_preset="limited_anime",
                strict_frame_target=True,
                data_dir=self.data_dir,
            )

    def test_verify_pose_motion_cel_frames_detects_ping_pong(self) -> None:
        ffmpeg = shutil.which("ffmpeg")
        self.assertIsNotNone(ffmpeg)
        poses = _make_pose_images(self.work_dir, count=3, size=(360, 640))
        dummy_mp4 = self.work_dir / "pingpong.mp4"
        proc = subprocess.run(
            [
                ffmpeg,
                "-nostdin",
                "-y",
                "-hide_banner",
                "-loglevel",
                "error",
                "-f",
                "lavfi",
                "-i",
                "color=c=red:s=360x640:r=24:d=2.0",
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                str(dummy_mp4),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        pp_sched = []
        pattern = [0, 1, 0, 1, 0, 1, 2, 1]
        for idx, pi in enumerate(pattern):
            s = idx * 0.25
            pp_sched.append(
                {
                    "path": str(poses[pi]),
                    "start_frame": int(round(s * 24)),
                    "end_frame": int(round((s + 0.25) * 24)),
                    "start_sec": s,
                    "end_sec": s + 0.25,
                    "duration_sec": 0.25,
                    "role": "cel_step",
                }
            )
        res = verify_pose_motion(
            dummy_mp4,
            pp_sched,
            fps=24,
            animation_mode="cel_frames",
            duration_sec=2.0,
            tmp_dir=self.work_dir,
        )
        self.assertFalse(res["ok"])
        self.assertIsNotNone(res["strobe_warning"])
        self.assertIn("ping-pong", str(res["strobe_warning"]).lower())

        # Pure 2-keyframe ping-pong [A, B, A, B, A, B] must also be flagged.
        pp2_sched = [
            {
                "path": str(poses[pi]),
                "start_frame": int(round((idx * 0.25) * 24)),
                "end_frame": int(round(((idx + 1) * 0.25) * 24)),
                "start_sec": idx * 0.25,
                "end_sec": (idx + 1) * 0.25,
                "duration_sec": 0.25,
                "role": "cel_step",
            }
            for idx, pi in enumerate([0, 1, 0, 1, 0, 1])
        ]
        res2 = verify_pose_motion(
            dummy_mp4,
            pp2_sched,
            fps=24,
            animation_mode="cel_frames",
            duration_sec=1.5,
            tmp_dir=self.work_dir,
        )
        self.assertFalse(res2["ok"])
        self.assertIsNotNone(res2["strobe_warning"])
        self.assertIn("ping-pong", str(res2["strobe_warning"]).lower())

    def test_compile_host_syscall_waves_qa07_compliant(self) -> None:
        from studio.brief_compiler import compile_from_prompt
        from studio.prompt_compiler import compile_host_syscall_waves

        ep = compile_from_prompt(
            "Animasi duel pedang singkat",
            episode_id="cel-waves-ep",
            save=False,
        )
        waves = compile_host_syscall_waves(ep, cel_preset="limited_anime", max_calls_per_wave=4)
        self.assertGreaterEqual(len(waves), 2)
        total_items = sum(len(w.items) for w in waves)
        expected_items = 1 + len(ep["scenes"]) * 4
        self.assertEqual(total_items, expected_items)
        for w in waves:
            self.assertLessEqual(len(w.items), 4)
            self.assertEqual(w.max_calls, 4)
            for item in w.items:
                self.assertTrue(item.depends_on is None or str(item.depends_on).startswith("S"))


if __name__ == "__main__":
    unittest.main()
