"""Regression tests for camera/VFX/SFX wiring and fail-closed cinematic gates."""
import os
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from studio.camera_director import plan_shot_sequence
from studio.directing import (
    direct_episode,
    enforce_directing_gates,
    evaluate_directing_gates,
    prepare_directed_episode,
)
from studio.frame_sequence import build_cel_shot_waves, render_frame_sequence
from studio.linter import lint_episode
from studio.prompt_compiler import compile_host_syscall_waves


def _tmp_root() -> Path:
    data_dir = Path(os.environ.get("MUSE7_DATA_DIR") or (Path.home() / ".muse7")).expanduser()
    tmp_dir = Path(os.environ.get("TMPDIR") or (data_dir / "tmp")).expanduser()
    tmp_dir.mkdir(parents=True, exist_ok=True)
    return tmp_dir


def _frontal_comic_episode(n: int = 4) -> dict:
    scenes = []
    beats = [
        "Nara masuk guild rank F.",
        "Bram panik melihat papan rank.",
        "Nara incar misi rank S lalu mantra.",
        "Ledakan kristal amber cliffhanger.",
    ]
    for i in range(n):
        scenes.append(
            {
                "scene_id": f"S{i + 1:02d}",
                "duration_sec": 2.0,
                "narration": beats[i % len(beats)],
                "visual_prompt": "full body frontal dead center",
                "camera": {
                    "motion": "push_in_subtle",
                    "shot_size": "ws",
                    "camera_angle": "frontal",
                    "camera_height": "eye_level",
                    "lens_mm": 35,
                    "axis_side": "left_to_right",
                },
            }
        )
    return {
        "episode_id": "lazy-pilot",
        "title": "Pilot guild",
        "topic": "Nara Bram guild rank F to rank S",
        "language": "id",
        "aspect_ratio": "9:16",
        "style_preset": "paper-comic",
        "improve_mode": "auto",
        "cinematic_intensity": "brutal",
        "production_track": "komik_bersuara",
        "animation_mode": "cel_frames",
        "story_beats": beats,
        "scenes": scenes,
        "brief_6slot": {
            "hook_tension": "Nara masuk guild.",
            "audience_stakes": "Rank F diremehkan.",
            "core_twist": "Rank S muncul.",
            "proof_evidence": "Papan guild.",
            "payoff_loop": "Kristal amber.",
            "style_preset": "paper-comic",
            "ai_disclosure": "illustrated",
            "pacing_wpm": 120,
        },
    }


def _eight_shot_episode() -> dict:
    beats = [
        ("Wide guild entry", "ws"),
        ("Macro rank F badge", "macro"),
        ("OTS Bram panic", "ms"),
        ("Rank S board", "mcu"),
        ("Low angle scroll grab", "ms"),
        ("Amber crystal charge", "cu"),
        ("Wide explosion", "ws"),
        ("Macro cliffhanger crystal", "macro"),
    ]
    scenes = []
    for i, (text, _size) in enumerate(beats):
        scenes.append(
            {
                "scene_id": f"S{i + 1:02d}",
                "duration_sec": 2.0,
                "narration": text,
                "visual_prompt": text,
                "camera": {},
            }
        )
    return {
        "episode_id": "nara-ep01",
        "title": "Pilot Ep01",
        "topic": "Nara Bram guild",
        "language": "id",
        "aspect_ratio": "9:16",
        "style_preset": "paper-comic",
        "improve_mode": "auto",
        "cinematic_intensity": "brutal",
        "production_track": "komik_bersuara",
        "animation_mode": "cel_frames",
        "story_beats": [b[0] for b in beats],
        "scenes": scenes,
    }


class TestDirectingGates(unittest.TestCase):
    def test_lazy_four_shot_frontal_comic_fails_closed(self):
        ep = _frontal_comic_episode(4)
        findings = evaluate_directing_gates(ep, fail_closed=True)
        codes = {f["rule_id"] for f in findings if f["severity"] == "ERROR"}
        self.assertIn("CAM-01", codes)
        self.assertIn("CAM-06", codes)
        with self.assertRaises(ValueError) as ctx:
            enforce_directing_gates(ep)
        self.assertIn("CAM-01", str(ctx.exception))
        lint = lint_episode(ep)
        self.assertFalse(lint["passed"])
        lint_codes = {f["rule_id"] for f in lint["findings"] if f["severity"] == "ERROR"}
        self.assertTrue({"CAM-01", "CAM-06"} & lint_codes)

    def test_missing_improve_mode_lint_fails_closed_on_lazy_frontal(self):
        ep = _frontal_comic_episode(4)
        ep.pop("improve_mode", None)
        lint = lint_episode(ep)
        self.assertFalse(lint["passed"])
        codes = {f["rule_id"] for f in lint["findings"] if f["severity"] == "ERROR"}
        self.assertTrue({"CAM-01", "CAM-06"} & codes)

    def test_manual_opt_out_does_not_fail_closed(self):
        ep = _frontal_comic_episode(4)
        ep["improve_mode"] = "manual"
        findings = enforce_directing_gates(ep, improve_mode="manual")
        self.assertFalse(any(f["severity"] == "ERROR" and f["rule_id"].startswith("CAM-") for f in findings))

    def test_missing_grammar_is_injected_then_eight_shot_passes(self):
        ep = prepare_directed_episode(_eight_shot_episode())
        self.assertTrue(all(sc["camera"].get("shot_size") for sc in ep["scenes"]))
        self.assertTrue(all(sc["camera"].get("adjustview_card_id") for sc in ep["scenes"]))
        sizes = {sc["camera"]["shot_size"] for sc in ep["scenes"]}
        angles = {sc["camera"]["camera_angle"] for sc in ep["scenes"]}
        self.assertTrue(sizes & {"macro", "ecu"})
        self.assertTrue(angles & {"ots", "reverse_shot"})
        self.assertTrue(isinstance(ep.get("sfx_plan"), dict))
        self.assertTrue(ep.get("vfx_plan"))
        motions = [sc["camera"].get("motion") for sc in ep["scenes"]]
        self.assertTrue(all(motions[i] != motions[i - 1] for i in range(1, len(motions))))
        for sc in ep["scenes"]:
            cam = sc["camera"]
            zoom_delta = abs(float(cam.get("zoom_end") or 0.0) - float(cam.get("zoom_start") or 0.0))
            pan_delta = max(
                abs(float(cam.get("pan_x_end") or 0.0) - float(cam.get("pan_x_start") or 0.0)),
                abs(float(cam.get("pan_y_end") or 0.0) - float(cam.get("pan_y_start") or 0.0)),
            )
            self.assertTrue(zoom_delta >= 0.03 or pan_delta >= 0.02)
        enforce_directing_gates(ep)

    def test_auto_plan_covers_insert_and_reaction(self):
        scenes = [{"scene_id": f"S{i:02d}", "narration": f"Beat {i}", "camera": {}} for i in range(1, 9)]
        plan = plan_shot_sequence(scenes, improve_mode="auto", intensity="brutal")
        sizes = {p["shot_size"] for p in plan}
        angles = {p["camera_angle"] for p in plan}
        self.assertTrue(sizes & {"macro", "ecu"})
        self.assertTrue(angles & {"ots", "reverse_shot"})

    def test_cel_waves_inject_camera_on_every_shot_including_first(self):
        ep = prepare_directed_episode(_eight_shot_episode(), enforce=False)
        waves = compile_host_syscall_waves(ep, cel_preset="limited_anime")
        prompts = [
            item.prompt
            for batch in waves
            for item in batch.items
            if str(item.role).startswith("cel_frame:")
        ]
        self.assertTrue(prompts)
        self.assertTrue(all("Camera blocking:" in p or "shot camera:" in p for p in prompts))
        first = next(p for p in prompts if "S01_F00" in p or "wide" in p.lower() or "Camera blocking:" in p)
        self.assertIn("lens", first.lower())
        plan = build_cel_shot_waves(ep["scenes"], improve_mode="auto")
        frame_prompts = [it["prompt"] for wave in plan["waves"] for it in wave if it["shot_id"] != "S00"]
        self.assertTrue(all("Camera blocking:" in p for p in frame_prompts))

    def test_direct_episode_does_not_silently_rewrite_declared_frontal_plan(self):
        ep = _frontal_comic_episode(4)
        directed = direct_episode(ep)
        self.assertTrue(all(sc["camera"]["camera_angle"] == "frontal" for sc in directed["scenes"]))

    def test_skills_forbid_user_facing_jargon(self):
        comic = (REPO_ROOT / "custom-skills" / "muse7-manhwa-comic" / "SKILL.md").read_text(encoding="utf-8")
        video = (REPO_ROOT / "custom-skills" / "muse7-video-agency" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("jangan tulis token internal", comic.lower())
        self.assertIn("no internal tokens", video.lower())
        self.assertLess(len(comic.encode("utf-8")), 6144)
        self.assertLess(len(video.encode("utf-8")), 6144)

    def test_four_shot_cel_render_without_episode_fails_closed(self):
        work = _tmp_root() / f"lazy_cel_{os.getpid()}"
        work.mkdir(parents=True, exist_ok=True)
        from PIL import Image

        poses = []
        for i in range(16):
            path = work / f"kf_{i}.png"
            Image.new("RGB", (180, 320), (40 + i, 50, 60)).save(path)
            poses.append(path)
        audio = work / "tone.wav"
        import shutil
        import subprocess

        ffmpeg = shutil.which("ffmpeg")
        self.assertTrue(ffmpeg)
        subprocess.run(
            [
                ffmpeg, "-nostdin", "-y", "-hide_banner", "-loglevel", "error",
                "-f", "lavfi", "-i", "sine=frequency=440:duration=2.0",
                "-af", "volume=0.4", str(audio),
            ],
            check=True,
            capture_output=True,
        )
        res = render_frame_sequence(
            keyframes=poses,
            audio_path=audio,
            out_path=work / "lazy.mp4",
            duration_sec=2.0,
            fps=24,
            width=180,
            height=320,
            animation_mode="cel_frames",
            shot_counts=[4, 4, 4, 4],
            cel_preset="limited_anime",
            data_dir=Path(os.environ.get("MUSE7_DATA_DIR") or (Path.home() / ".muse7")),
            improve_mode="auto",
        )
        self.assertFalse(res["ok"])
        blob = " ".join(res.get("errors") or [])
        self.assertTrue("CAM-03" in blob or "CAM-01" in blob or "CAM-06" in blob, blob)

    def test_frontal_episode_blocks_cel_render(self):
        work = _tmp_root() / f"frontal_cel_{os.getpid()}"
        work.mkdir(parents=True, exist_ok=True)
        from PIL import Image
        import shutil
        import subprocess

        poses = []
        for i in range(16):
            path = work / f"kf_{i}.png"
            Image.new("RGB", (180, 320), (30, 40 + i, 70)).save(path)
            poses.append(path)
        audio = work / "tone.wav"
        ffmpeg = shutil.which("ffmpeg")
        subprocess.run(
            [
                ffmpeg, "-nostdin", "-y", "-hide_banner", "-loglevel", "error",
                "-f", "lavfi", "-i", "sine=frequency=440:duration=2.0",
                "-af", "volume=0.4", str(audio),
            ],
            check=True,
            capture_output=True,
        )
        res = render_frame_sequence(
            keyframes=poses,
            audio_path=audio,
            out_path=work / "frontal.mp4",
            duration_sec=2.0,
            fps=24,
            width=180,
            height=320,
            animation_mode="cel_frames",
            shot_counts=[4, 4, 4, 4],
            data_dir=Path(os.environ.get("MUSE7_DATA_DIR") or (Path.home() / ".muse7")),
            improve_mode="auto",
            episode=_frontal_comic_episode(4),
        )
        self.assertFalse(res["ok"])
        blob = " ".join(res.get("errors") or [])
        self.assertIn("CAM-01", blob)
        self.assertIn("CAM-06", blob)


if __name__ == "__main__":
    unittest.main()
