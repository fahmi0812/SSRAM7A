"""Tests for silent motion-ref extraction and test-clip-first decompile."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from studio.decompile import RIGHTS_GUARD, select_test_clip
from studio.fetch_ref import fetch_reference, probe_media


def _make_sample_mp4(dest: Path, *, with_audio: bool = True, duration: float = 4.0) -> None:
    cmd = [
        "ffmpeg",
        "-nostdin",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-threads",
        "1",
        "-f",
        "lavfi",
        "-i",
        f"testsrc2=size=180x320:rate=15:duration={duration}",
    ]
    if with_audio:
        cmd.extend(["-f", "lavfi", "-i", f"sine=frequency=440:duration={duration}"])
    cmd.extend(["-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p"])
    if with_audio:
        cmd.extend(["-c:a", "aac", "-shortest"])
    else:
        cmd.append("-an")
    cmd.append(str(dest))
    subprocess.run(cmd, check=True, capture_output=True)


class TestDecompileAndMotionRef(unittest.TestCase):
    def setUp(self) -> None:
        self.base = Path.home() / ".ssram" / "tmp" / f"test_dmr_{os.getpid()}"
        self.base.mkdir(parents=True, exist_ok=True)
        self.addCleanup(lambda: shutil.rmtree(self.base, ignore_errors=True))

    def test_select_test_clip_prefers_high_motion_and_clean_opening(self) -> None:
        shots = [
            {"index": 1, "start": 0.0, "end": 2.0, "duration": 2.0, "motion_energy": 0.20},
            {"index": 2, "start": 2.0, "end": 5.0, "duration": 3.0, "motion_energy": 0.45},
            {"index": 3, "start": 5.0, "end": 5.4, "duration": 0.4, "motion_energy": 0.60},
        ]
        pick = select_test_clip(shots, {"black": True, "blurred": False})
        self.assertIsNotNone(pick)
        assert pick is not None
        self.assertEqual(pick["shot_index"], 2)
        self.assertAlmostEqual(pick["duration"], 3.0, places=2)

    def test_fetch_ref_silent_motion_ref_strips_audio(self) -> None:
        if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
            self.skipTest("ffmpeg/ffprobe missing")
        src = self.base / "dance_with_audio.mp4"
        _make_sample_mp4(src, with_audio=True, duration=2.0)
        out_dir = self.base / "out_audio"
        res = fetch_reference(str(src), out_dir, silent_motion_ref=True)
        self.assertTrue(res["ok"], res)
        self.assertTrue(res["has_audio"])
        self.assertTrue(Path(res["audio_path"]).is_file())
        silent_path = Path(res["silent_motion_ref_path"])
        self.assertTrue(silent_path.is_file())
        probed = probe_media(silent_path)
        self.assertFalse(probed["has_audio"])

    def test_fetch_ref_silent_motion_ref_allows_silent_mannequin_clip(self) -> None:
        if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
            self.skipTest("ffmpeg/ffprobe missing")
        src = self.base / "mannequin_silent.mp4"
        _make_sample_mp4(src, with_audio=False, duration=2.0)
        out_dir = self.base / "out_silent"
        res = fetch_reference(str(src), out_dir, silent_motion_ref=True)
        self.assertTrue(res["ok"], res)
        self.assertFalse(res["has_audio"])
        self.assertTrue(Path(res["silent_motion_ref_path"]).is_file())

    def test_decompile_emits_recommended_test_clip_and_rights_guard(self) -> None:
        if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
            self.skipTest("ffmpeg/ffprobe missing")
        src = self.base / "sample_ref.mp4"
        _make_sample_mp4(src, with_audio=True, duration=3.0)
        out_dir = self.base / "out_decompile"
        # Run as a subprocess so RSS is measured on the decompiler, not the test runner.
        studio_root = Path(__file__).resolve().parent.parent
        proc = subprocess.run(
            [
                sys.executable,
                str(studio_root / "studio" / "decompile.py"),
                str(src),
                "--out",
                str(out_dir),
                "--mode",
                "remake",
                "--json",
            ],
            capture_output=True,
            text=True,
            env=os.environ.copy(),
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        res = json.loads(proc.stdout)
        self.assertTrue(res["ok"], res)
        self.assertLess(float(res.get("peak_rss_mib") or 0), 120.0)
        self.assertIsInstance(res.get("recommended_test_clip"), dict)
        self.assertEqual(res.get("rights_guard"), RIGHTS_GUARD)
        board = json.loads((out_dir / "storyboard.json").read_text(encoding="utf-8"))
        self.assertEqual(board["rights_guard"], RIGHTS_GUARD)
        self.assertIn("shot_index", board["recommended_test_clip"])
        md = (out_dir / "VIDEO.md").read_text(encoding="utf-8")
        self.assertIn("## Recommended test clip", md)


if __name__ == "__main__":
    unittest.main()
