"""Tests for 3D camera director, CameraSpec grammar, and improve_mode resolution."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core.config import resolve_cinematic_intensity, resolve_improve_mode
from studio.brief_compiler import compile_from_prompt
from studio.camera_director import (
    apply_shot_plan_to_scenes,
    format_camera_prompt_directive,
    plan_shot_sequence,
)
from studio.contracts import CameraSpec
from studio.episodes import get_episode_dir
from studio.linter import lint_episode
from studio.prompt_compiler import compile_host_syscall_batch


def _scenes(n: int = 4):
    return [
        {
            "scene_id": f"S{i:02d}",
            "duration_sec": 3.0,
            "narration": f"Beat {i} bergerak maju.",
            "visual_prompt": f"Subject walks through workshop beat {i}",
            "camera": {},
        }
        for i in range(1, n + 1)
    ]


class TestCameraDirector(unittest.TestCase):
    def test_cameraspec_optional_fields_roundtrip(self):
        bare = CameraSpec.from_dict({"motion": "push_in_subtle"})
        self.assertNotIn("shot_size", bare.to_dict())
        rich = CameraSpec.from_dict(
            {
                "motion": "slow_push_in",
                "zoom_start": 1.0,
                "zoom_end": 1.08,
                "pan_x_start": 0.0,
                "pan_x_end": 0.0,
                "pan_y_start": 0.0,
                "pan_y_end": 0.0,
                "roll_deg": 0.0,
                "shot_size": "cu",
                "camera_angle": "low_angle",
                "camera_height": "low",
                "lens_mm": 50,
                "axis_side": "left_to_right",
                "adjustview_card_id": "AV008",
                "beat_intensity": "impact",
            }
        )
        payload = rich.to_dict()
        self.assertEqual(payload["shot_size"], "cu")
        self.assertEqual(payload["lens_mm"], 50)
        self.assertEqual(CameraSpec.from_dict(payload).camera_angle, "low_angle")

    def test_auto_plan_varies_grammar_and_respects_axis(self):
        plan = plan_shot_sequence(_scenes(5), mode="ugc", improve_mode="auto", intensity="brutal")
        self.assertEqual(len(plan), 5)
        pairs = [(p["camera_angle"], p["shot_size"]) for p in plan]
        for idx in range(1, len(pairs)):
            self.assertNotEqual(pairs[idx], pairs[idx - 1])
        frontal = sum(
            1
            for p in plan
            if p.get("camera_angle") == "frontal" and p.get("camera_height") in ("", "eye_level")
        )
        self.assertLessEqual(frontal / float(len(plan)), 0.35)
        axes = [p.get("axis_side") for p in plan]
        for idx in range(1, len(axes)):
            if axes[idx] in ("left_to_right", "right_to_left") and axes[idx - 1] in (
                "left_to_right",
                "right_to_left",
            ):
                self.assertEqual(axes[idx], axes[idx - 1])
        self.assertTrue(all(p.get("adjustview_card_id") for p in plan))
        self.assertTrue(all(int(p.get("lens_mm") or 0) > 0 for p in plan))

    def test_faceless_topdown_setup(self):
        plan = plan_shot_sequence(_scenes(3), framing="faceless_topdown")
        self.assertEqual(plan[0]["camera_angle"], "top_down")
        self.assertEqual(plan[0]["camera_height"], "overhead")

    def test_manual_preserves_user_camera(self):
        scenes = _scenes(3)
        scenes[1]["camera"] = {
            "motion": "pan_left_editorial",
            "shot_size": "ms",
            "camera_angle": "profile",
            "camera_height": "eye_level",
            "lens_mm": 35,
            "axis_side": "right_to_left",
        }
        plan = plan_shot_sequence(scenes, improve_mode="manual")
        self.assertEqual(plan[1]["camera_angle"], "profile")
        self.assertEqual(plan[1]["shot_size"], "ms")
        self.assertEqual(plan[1]["motion"], "pan_left_editorial")
        self.assertTrue(plan[0].get("motion"))

    def test_prompt_directive_is_concrete(self):
        plan = plan_shot_sequence(_scenes(3))
        text = format_camera_prompt_directive(plan[0])
        self.assertIn("lens", text)
        self.assertIn("bokeh", text)
        self.assertIn("rim light", text)
        self.assertNotIn("cinematic camera", text.lower())

    def test_improve_mode_precedence(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp)
            (data_dir / "onboarding.json").write_text(
                '{"improve_mode":"manual","cinematic_intensity":"subtle"}',
                encoding="utf-8",
            )
            old_mode = os.environ.get("MUSE7_IMPROVE_MODE")
            old_int = os.environ.get("MUSE7_CINEMATIC_INTENSITY")
            try:
                os.environ.pop("MUSE7_IMPROVE_MODE", None)
                os.environ.pop("MUSE7_CINEMATIC_INTENSITY", None)
                self.assertEqual(resolve_improve_mode(data_dir=data_dir), "manual")
                self.assertEqual(resolve_cinematic_intensity(data_dir=data_dir), "subtle")
                os.environ["MUSE7_IMPROVE_MODE"] = "auto"
                os.environ["MUSE7_CINEMATIC_INTENSITY"] = "cinematic"
                self.assertEqual(resolve_improve_mode(data_dir=data_dir), "auto")
                self.assertEqual(
                    resolve_improve_mode(cli_value="manual", episode_value="auto", data_dir=data_dir),
                    "manual",
                )
                self.assertEqual(
                    resolve_cinematic_intensity(cli_value="brutal", episode_value="subtle", data_dir=data_dir),
                    "brutal",
                )
            finally:
                if old_mode is None:
                    os.environ.pop("MUSE7_IMPROVE_MODE", None)
                else:
                    os.environ["MUSE7_IMPROVE_MODE"] = old_mode
                if old_int is None:
                    os.environ.pop("MUSE7_CINEMATIC_INTENSITY", None)
                else:
                    os.environ["MUSE7_CINEMATIC_INTENSITY"] = old_int

    def test_compiled_ugc_unlocks_camera_and_passes_gates(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            studio_dir = tmp_path / "studio"
            data_dir = tmp_path / "data"
            studio_dir.mkdir()
            data_dir.mkdir()
            episode = compile_from_prompt(
                "Workshop host shows a compact lamp assembly in four beats.",
                episode_id="cam-ugc-ep",
                studio_dir=studio_dir,
                data_dir=data_dir,
                improve_mode="auto",
                cinematic_intensity="brutal",
            )
            self.assertEqual(episode.get("improve_mode"), "auto")
            self.assertEqual(episode.get("cinematic_intensity"), "brutal")
            self.assertTrue(episode["scenes"][0]["camera"].get("shot_size"))
            batch = compile_host_syscall_batch(
                episode, episode_dir=get_episode_dir(episode["episode_id"], studio_dir=studio_dir)
            )
            prompts = " ".join(str(it.get("prompt") or "") for it in batch.to_dict().get("items") or [])
            self.assertNotIn("background, camera, lighting", prompts)
            lint = lint_episode(episode, host_batch=batch.to_dict(), data_dir=data_dir)
            cam_errors = [
                f
                for f in lint.get("findings") or []
                if str(f.get("code") or "").startswith(("CAM-", "VFX-", "SFX-")) and f.get("severity") == "ERROR"
            ]
            self.assertEqual(cam_errors, [])

    def test_apply_shot_plan_keeps_continuity_keys(self):
        scenes = _scenes(2)
        scenes[0]["camera"] = {"transition_from_prev": "travel_bridge"}
        plan = plan_shot_sequence(scenes)
        merged = apply_shot_plan_to_scenes(scenes, plan)
        self.assertEqual(merged[0]["camera"]["transition_from_prev"], "travel_bridge")
        self.assertTrue(merged[0]["camera"].get("camera_angle"))


if __name__ == "__main__":
    unittest.main()
