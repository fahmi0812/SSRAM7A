"""Regression tests for motion comfort, pacing floors, TTS breathing, and comic xfade."""
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core.resource_governor import ResourceGovernor
from core.resource_reaper import ResourceReaper
from core.taint_guard import TaintGuard
from core.wave_coordinator import WaveCoordinator
from studio.camera_director import plan_shot_sequence
from studio.directing import evaluate_directing_gates, prepare_directed_episode
from studio.ffmpeg_renderer import concat_tts_lines_with_pauses
from studio.sfx_director import build_audio_mix_filter, plan_sfx
from studio.video_qa import detect_silence_intervals
from studio.vfx_director import (
    SHAKE_MOVES,
    TTS_BREATHING_PAUSE_SEC,
    apply_comfort_pacing,
    build_beat_camera_filter,
    is_impact_beat,
    plan_beat_vfx,
    shot_duration_floor_sec,
    smooth_opposing_zoom,
    zoom_direction,
)


def _tmp_root() -> Path:
    data_dir = Path(os.environ.get("MUSE7_DATA_DIR") or (Path.home() / ".muse7")).expanduser()
    tmp_dir = Path(os.environ.get("TMPDIR") or (data_dir / "tmp")).expanduser()
    tmp_dir.mkdir(parents=True, exist_ok=True)
    return tmp_dir


def _dialogue_schedule():
    return [
        {
            "role": "intro",
            "narration": "Profesor menjelaskan eksperimen dengan tenang.",
            "beat_intensity": "calm",
            "duration_sec": 1.1,
        },
        {
            "role": "beat",
            "narration": "Ia menuang cairan ke tabung kaca.",
            "beat_intensity": "build",
            "duration_sec": 1.0,
        },
        {
            "role": "beat",
            "narration": "Cairan mulai berkilau di dasar tabung.",
            "beat_intensity": "build",
            "duration_sec": 1.0,
        },
        {
            "role": "impact",
            "narration": "Ledakan kristal amber meledak.",
            "beat_intensity": "impact",
            "visual_prompt": "ledakan kristal",
            "duration_sec": 0.9,
        },
        {
            "role": "outro",
            "narration": "Asap menipis, profesor terdiam.",
            "beat_intensity": "release",
            "duration_sec": 1.2,
        },
    ]


class TestMotionComfort(unittest.TestCase):
    def test_zero_shake_on_dialogue_and_calm_beats(self):
        planned = plan_beat_vfx(_dialogue_schedule(), improve_mode="auto", intensity="brutal")
        for beat in planned:
            if is_impact_beat(beat):
                continue
            self.assertNotIn(beat.get("camera_move"), SHAKE_MOVES, beat)
            self.assertEqual(float(beat.get("shake_burst_sec") or 0.0), 0.0)
        dialogue_plan = plan_shot_sequence(
            [
                {
                    "scene_id": f"S{i:02d}",
                    "duration_sec": 2.4,
                    "narration": "Profesor berbicara pelan di laboratorium.",
                    "visual_prompt": "professor dialogue calm",
                    "camera": {},
                }
                for i in range(1, 7)
            ],
            improve_mode="auto",
        )
        for item in dialogue_plan:
            self.assertNotIn(item.get("motion"), SHAKE_MOVES)

    def test_impact_shake_is_short_decaying_burst(self):
        planned = plan_beat_vfx(_dialogue_schedule(), improve_mode="auto", intensity="brutal")
        impact = next(b for b in planned if is_impact_beat(b))
        self.assertEqual(impact.get("camera_move"), "trauma_shake")
        burst = float(impact.get("shake_burst_sec") or 0.0)
        self.assertGreaterEqual(burst, 0.25)
        self.assertLessEqual(burst, 0.45)
        filt = build_beat_camera_filter("trauma_shake", 360, 640, 96, 24, intensity="brutal")
        self.assertIn("exp(-in/", filt)
        self.assertIn("lt(in\\,", filt)
        self.assertNotIn("zoompan", filt)
        calm = build_beat_camera_filter("slow_push_in", 360, 640, 48, 24, intensity="brutal")
        self.assertNotIn("sin(2*PI*in*7/", calm)

    def test_pacing_floor_and_tts_breathing_pause(self):
        paced = apply_comfort_pacing(_dialogue_schedule(), improve_mode="auto")
        for beat in paced:
            floor = shot_duration_floor_sec(beat)
            self.assertGreaterEqual(float(beat["duration_sec"]), floor)
            self.assertGreaterEqual(float(beat["tts_breathing_pause_sec"]), 0.35)
            self.assertLessEqual(float(beat["tts_breathing_pause_sec"]), 0.50)
        self.assertGreaterEqual(TTS_BREATHING_PAUSE_SEC, 0.35)
        self.assertLessEqual(TTS_BREATHING_PAUSE_SEC, 0.50)
        manual = apply_comfort_pacing(_dialogue_schedule(), improve_mode="manual")
        self.assertEqual(float(manual[0]["duration_sec"]), 1.1)

        work = _tmp_root() / f"tts_breath_{os.getpid()}"
        work.mkdir(parents=True, exist_ok=True)
        ffmpeg = shutil.which("ffmpeg")
        self.assertTrue(ffmpeg)
        lines = []
        for idx, freq in enumerate((420, 510)):
            wav = work / f"line_{idx}.wav"
            proc = subprocess.run(
                [
                    ffmpeg, "-nostdin", "-y", "-hide_banner", "-loglevel", "error",
                    "-f", "lavfi", "-i", f"sine=frequency={freq}:duration=1.2",
                    "-af", "volume=0.35", "-ar", "48000", "-ac", "1", str(wav),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            lines.append(wav)
        joined = work / "joined.wav"
        data_dir = Path(os.environ.get("MUSE7_DATA_DIR") or (Path.home() / ".muse7"))
        coord = WaveCoordinator(data_dir, ResourceGovernor(), ResourceReaper(data_dir), TaintGuard())
        ok = concat_tts_lines_with_pauses(
            lines,
            joined,
            pause_sec=TTS_BREATHING_PAUSE_SEC,
            coordinator=coord,
            timeout_sec=30.0,
        )
        self.assertTrue(ok)
        scenes = [
            {"scene_id": "S01", "duration_sec": 1.2, "narration": "Baris satu.", "camera": {"beat_intensity": "calm"}},
            {"scene_id": "S02", "duration_sec": 1.2, "narration": "Baris dua.", "camera": {"beat_intensity": "calm"}},
        ]
        plan = plan_sfx(scenes, improve_mode="auto", duration_sec=2.82)
        self.assertGreaterEqual(float(plan.get("tts_breathing_pause_sec") or 0.0), 0.35)
        graph, label = build_audio_mix_filter(2.82, plan, intensity="brutal")
        out_mp4 = work / "breath_mix.mp4"
        cmd = [
            ffmpeg, "-nostdin", "-y", "-hide_banner", "-loglevel", "error",
            "-threads", "1", "-filter_threads", "1", "-filter_complex_threads", "1",
            "-f", "lavfi", "-i", "color=c=black:s=360x640:r=24:d=2.82",
            "-i", str(joined),
            "-filter_complex", graph,
            "-map", "0:v:0", "-map", f"[{label}]",
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-ar", "48000", "-ac", "2", "-t", "2.82", str(out_mp4),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, check=False)
        self.assertEqual(res.returncode, 0, res.stderr)
        intervals, _dur = detect_silence_intervals(out_mp4)
        long_sil = [iv for iv in intervals if (iv[1] - iv[0]) >= 0.20]
        self.assertEqual(long_sil, [], intervals)

    def test_hybrid_comic_xfade_and_opposing_zoom_smoothing(self):
        planned = plan_beat_vfx(_dialogue_schedule(), improve_mode="auto", intensity="brutal")
        self.assertEqual(planned[0]["transition_in"], "none")
        panel = planned[1]["transition_in"]
        self.assertIn(panel, ("smoothleft", "slideup", "smoothright"))
        self.assertGreaterEqual(float(planned[1]["transition_dur_sec"]), 0.22)
        self.assertLessEqual(float(planned[1]["transition_dur_sec"]), 0.30)
        impact = next(b for b in planned if is_impact_beat(b))
        impact_trans = impact["transition_in"]
        self.assertIn(impact_trans, ("none", "fadewhite"))
        if impact_trans == "fadewhite":
            self.assertAlmostEqual(float(impact["transition_dur_sec"]), 0.12, places=2)
        self.assertEqual(planned[-1]["transition_in"], "fade")
        self.assertGreaterEqual(float(planned[-1]["transition_dur_sec"]), 0.25)
        self.assertLessEqual(float(planned[-1]["transition_dur_sec"]), 0.35)
        self.assertEqual(smooth_opposing_zoom("crash_zoom_in", "reveal_pull_out"), "static_hold")
        self.assertEqual(zoom_direction("slow_push_in"), "in")
        self.assertEqual(zoom_direction("reveal_pull_out"), "out")
        for prev, curr in zip(planned, planned[1:]):
            prev_dir = zoom_direction(str(prev.get("camera_move") or ""))
            curr_dir = zoom_direction(str(curr.get("camera_move") or ""))
            if prev_dir in ("in", "out") and curr_dir in ("in", "out"):
                self.assertEqual(prev_dir, curr_dir)

        episode = {
            "episode_id": "comfort-ep",
            "title": "Lab pilot",
            "improve_mode": "auto",
            "cinematic_intensity": "brutal",
            "production_track": "komik_bersuara",
            "animation_mode": "cel_frames",
            "style_preset": "paper-comic",
            "scenes": [
                {
                    "scene_id": f"S{i:02d}",
                    "duration_sec": 1.0,
                    "narration": text,
                    "visual_prompt": text,
                    "camera": {},
                }
                for i, text in enumerate(
                    [
                        "Wide lab establishing",
                        "Macro glass insert",
                        "OTS professor dialogue",
                        "Pouring liquid calm",
                        "Crystal charge build",
                        "Ledakan kristal amber",
                        "Reaction smoke",
                        "Epilogue quiet lab",
                    ],
                    start=1,
                )
            ],
        }
        directed = prepare_directed_episode(episode)
        findings = evaluate_directing_gates(directed, fail_closed=True)
        comfort_errors = [
            f for f in findings
            if str(f.get("rule_id") or "") in ("VFX-03", "VFX-04", "VFX-05", "VFX-06")
            and f.get("severity") == "ERROR"
        ]
        self.assertEqual(comfort_errors, [])
        for sc in directed["scenes"]:
            self.assertGreaterEqual(float(sc.get("duration_sec") or 0.0), 1.4)
        manual = plan_beat_vfx(_dialogue_schedule(), improve_mode="manual")
        self.assertNotIn("transition_in", manual[1])


if __name__ == "__main__":
    unittest.main()
