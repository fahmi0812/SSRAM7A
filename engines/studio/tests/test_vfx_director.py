"""Tests for CPU-safe VFX director filters, pacing, and story-beat smoke render."""
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from typing import List

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from studio.frame_sequence import render_frame_sequence
from studio.video_qa import detect_loudness_jumps, detect_silence_intervals
from studio.vfx_director import (
    build_beat_camera_filter,
    build_color_grade_filter,
    build_hit_stop_filter,
    crop_dynamic_filter,
    plan_beat_vfx,
)


def _tmp_root() -> Path:
    data_dir = Path(os.environ.get("MUSE7_DATA_DIR") or (Path.home() / ".muse7")).expanduser()
    tmp_dir = Path(os.environ.get("TMPDIR") or (data_dir / "tmp")).expanduser()
    tmp_dir.mkdir(parents=True, exist_ok=True)
    return tmp_dir


def _make_pngs(out_dir: Path, count: int = 4) -> List[Path]:
    from PIL import Image, ImageDraw

    paths: List[Path] = []
    tones = [(40, 52, 78), (78, 42, 48), (36, 70, 58), (70, 62, 36)]
    for idx in range(count):
        img = Image.new("RGB", (360, 640), tones[idx % len(tones)])
        draw = ImageDraw.Draw(img)
        draw.rectangle((40, 80 + idx * 12, 300, 420), outline=(230, 230, 230), width=4)
        path = out_dir / f"kf_{idx}.png"
        img.save(path)
        paths.append(path)
    return paths


def _make_wav(path: Path, duration_sec: float = 3.0) -> Path:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg missing")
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
        f"sine=frequency=420:duration={duration_sec:.3f}",
        "-af",
        "volume=0.35",
        "-ar",
        "48000",
        "-ac",
        "1",
        str(path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr)
    return path


class TestVfxDirector(unittest.TestCase):
    def test_plan_beat_vfx_rotates_moves_and_grades(self):
        schedule = [{"role": "intro"}, {"role": "beat"}, {"role": "impact"}, {"role": "outro"}]
        planned = plan_beat_vfx(schedule, improve_mode="auto", intensity="brutal", style_preset="cyber-forensics")
        moves = [b["camera_move"] for b in planned]
        for idx in range(2, len(moves)):
            self.assertFalse(moves[idx] == moves[idx - 1] == moves[idx - 2])
        self.assertTrue(all(b.get("color_grade_id") for b in planned))
        self.assertTrue(any(b.get("impact_flash") for b in planned))
        self.assertTrue(any(int(b.get("hit_stop_frames") or 0) >= 2 for b in planned))
        manual = plan_beat_vfx(schedule, improve_mode="manual")
        self.assertNotIn("camera_move", manual[0])

    def test_filters_are_cpu_safe_and_intensity_scaled(self):
        brutal = build_beat_camera_filter("trauma_shake", 360, 640, 24, 24, intensity="brutal")
        subtle = build_beat_camera_filter("trauma_shake", 360, 640, 24, 24, intensity="subtle")
        self.assertIn("perspective=", brutal)
        self.assertNotIn("zoompan", brutal)
        self.assertNotEqual(brutal, subtle)
        grade = build_color_grade_filter(
            "drama_chiaroscuro",
            mood="dramatic",
            beat_intensity="climax",
            film_grain=True,
            vignette=True,
            impact_flash=True,
        )
        self.assertIn("eq=", grade)
        self.assertIn("noise=alls=3", grade)
        self.assertIn("vignette=PI/5", grade)
        self.assertIn("between(n,0,1)", grade)
        self.assertIn("tpad=stop_mode=clone", build_hit_stop_filter(3, 24))
        crop = crop_dynamic_filter(720, 1280, intensity="brutal")
        self.assertIn("1.070", crop)
        self.assertNotIn("zoompan", crop)

    def test_story_beats_auto_render_passes_video_qa(self):
        work = _tmp_root() / f"vfx_smoke_{os.getpid()}"
        work.mkdir(parents=True, exist_ok=True)
        poses = _make_pngs(work, 4)
        audio = _make_wav(work / "tts.wav", 3.0)
        out_mp4 = work / "story_auto.mp4"
        res = render_frame_sequence(
            keyframes=poses,
            audio_path=audio,
            out_path=out_mp4,
            duration_sec=3.0,
            fps=24,
            width=360,
            height=640,
            animation_mode="story_beats",
            data_dir=Path(os.environ.get("MUSE7_DATA_DIR") or (Path.home() / ".muse7")),
            improve_mode="auto",
            cinematic_intensity="brutal",
        )
        self.assertTrue(res.get("ok"), res)
        self.assertTrue(out_mp4.is_file())
        self.assertNotIn("zoompan", str(res))
        intervals, duration = detect_silence_intervals(out_mp4)
        long_sil = [iv for iv in intervals if (iv[1] - iv[0]) >= 0.20]
        self.assertEqual(long_sil, [], f"silence intervals {intervals} duration={duration}")
        jumps = detect_loudness_jumps(
            out_mp4,
            [{"start_sec": 0.0, "end_sec": 1.0}, {"start_sec": 1.0, "end_sec": 2.0}, {"start_sec": 2.0, "end_sec": 3.0}],
        )
        self.assertFalse(any(j.get("fail") for j in jumps), jumps)
        peak = float((res.get("qa_report") or {}).get("peak_rss_mib") or 0.0)
        if peak:
            self.assertLess(peak, 235.0)


if __name__ == "__main__":
    unittest.main()
