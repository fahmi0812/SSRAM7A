"""Shot-by-shot decompiler smoke tests: VIDEO.md + storyboard + 0 B /tmp."""

import json
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from studio.decompile import decompile_video  # noqa: E402


def _data_dir() -> Path:
    raw = os.environ.get("SSRAM_DATA_DIR")
    if raw:
        root = Path(raw)
    else:
        root = Path.home() / ".ssram" / "decompile-test"
    root.mkdir(parents=True, exist_ok=True)
    tmp = root / "tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    os.environ["SSRAM_DATA_DIR"] = str(root)
    os.environ["TMPDIR"] = str(tmp)
    os.environ["TMP"] = str(tmp)
    os.environ["TEMP"] = str(tmp)
    return root


def _tmp_snapshot() -> dict[str, int]:
    snap: dict[str, int] = {}
    root = Path("/tmp")
    if not root.is_dir():
        return snap
    for dirpath, dirnames, filenames in os.walk(root):
        for name in filenames:
            p = Path(dirpath) / name
            try:
                if p.is_file() and not p.is_symlink():
                    snap[str(p)] = p.stat().st_size
            except OSError:
                continue
    return snap


def _make_reference_mp4(dest: Path) -> Path:
    ffmpeg = shutil.which("ffmpeg")
    assert ffmpeg, "ffmpeg required"
    dest.parent.mkdir(parents=True, exist_ok=True)
    # Three hard-cut color shots + pulsed audio so scdet and RMS peaks fire.
    cmd = [
        ffmpeg, "-nostdin", "-y", "-hide_banner", "-loglevel", "error", "-threads", "1",
        "-f", "lavfi", "-i", "color=c=red:s=360x640:d=1.2:r=24",
        "-f", "lavfi", "-i", "color=c=green:s=360x640:d=1.2:r=24",
        "-f", "lavfi", "-i", "color=c=blue:s=360x640:d=1.2:r=24",
        "-f", "lavfi", "-i", "sine=frequency=220:sample_rate=44100:duration=3.6",
        "-filter_complex",
        "[0:v][1:v][2:v]concat=n=3:v=1:a=0,format=yuv420p[v];"
        "[3:a]volume='if(lt(mod(t,0.5),0.08),1.0,0.25)':eval=frame,aformat=channel_layouts=stereo[a]",
        "-map", "[v]", "-map", "[a]",
        "-c:v", "libx264", "-c:a", "aac", "-shortest", "-movflags", "+faststart",
        str(dest),
    ]
    env = os.environ.copy()
    res = subprocess.run(cmd, capture_output=True, text=True, env=env)
    if res.returncode != 0 or not dest.is_file():
        raise RuntimeError(res.stderr or res.stdout)
    return dest


class DecompileTests(unittest.TestCase):
    def setUp(self) -> None:
        self.data = _data_dir()
        self.work = self.data / "tmp" / "decompile-suite"
        if self.work.exists():
            shutil.rmtree(self.work)
        self.work.mkdir(parents=True)

    def test_decompile_writes_video_md_and_storyboard(self) -> None:
        before = _tmp_snapshot()
        video = _make_reference_mp4(self.work / "ref.mp4")
        out = self.work / "out"
        brain = {
            "default_avoided": "copy the reference shot-for-shot",
            "fresh_angle": "open on the consequence, not the setup",
        }
        # Run as a subprocess so RSS is measured on the decompiler, not the test runner.
        brain_path = self.work / "brain.json"
        brain_path.write_text(json.dumps(brain), encoding="utf-8")
        proc = subprocess.run(
            [
                sys.executable,
                str(REPO_ROOT / "studio" / "decompile.py"),
                str(video),
                "--out",
                str(out),
                "--mode",
                "remake",
                "--brain-json",
                str(brain_path),
                "--json",
            ],
            capture_output=True,
            text=True,
            env=os.environ.copy(),
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        payload = json.loads(proc.stdout)
        # Keep the in-process helper honest too.
        self.assertTrue((out / "VIDEO.md").is_file())
        _ = decompile_video
        after = _tmp_snapshot()
        self.assertTrue(payload["ok"], payload)
        self.assertTrue((out / "VIDEO.md").is_file())
        self.assertTrue((out / "storyboard.json").is_file())
        md = (out / "VIDEO.md").read_text(encoding="utf-8")
        self.assertIn("Duration:", md)
        self.assertIn("Shot table", md)
        self.assertIn("Audio beat grid", md)
        self.assertIn("Default avoided", md)
        board = json.loads((out / "storyboard.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(board.get("shots") or []), 2)
        self.assertEqual(board.get("fresh_angle"), brain["fresh_angle"])
        for shot in board["shots"]:
            poses = shot.get("poses") or []
            self.assertGreaterEqual(len(poses), 2)
            for pose in poses:
                self.assertGreaterEqual(float(pose["hold_sec"]), 0.55)
            roles = [p.get("role") for p in poses]
            self.assertEqual(roles[0], "prep")
        self.assertLess(float(payload.get("peak_rss_mib") or 0), 120.0)
        new_files = {k: v for k, v in after.items() if k not in before}
        grown = 0
        for k, v in after.items():
            if k in before and v > before[k]:
                grown += v - before[k]
        new_bytes = sum(new_files.values()) + grown
        self.assertEqual(new_bytes, 0, f"/tmp wrote {new_bytes} B: {new_files}")
        self.assertFalse(str(payload.get("tmpdir") or "").startswith("/tmp"))

    def test_decompile_evidence_sheet_and_first_frame_flags(self) -> None:
        video = _make_reference_mp4(self.work / "evidence.mp4")
        out = self.work / "evidence-out"
        proc = subprocess.run(
            [
                sys.executable,
                str(REPO_ROOT / "studio" / "decompile.py"),
                str(video),
                "--out",
                str(out),
                "--mode",
                "remake",
                "--json",
            ],
            capture_output=True,
            text=True,
            env=os.environ.copy(),
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        payload = json.loads(proc.stdout)
        self.assertTrue(payload["ok"], payload)
        self.assertLess(float(payload.get("peak_rss_mib") or 0), 120.0)
        self.assertAlmostEqual(float(payload["duration"]), 3.6, places=2)
        self.assertEqual(payload.get("aspect"), "9:16")
        self.assertTrue((out / "contact_sheet.jpg").is_file())
        index = json.loads((out / "contact_sheet.json").read_text(encoding="utf-8"))
        self.assertEqual(index.get("fps"), 2)
        self.assertGreaterEqual(len(index.get("timestamps_sec") or []), 6)
        self.assertEqual(index["timestamps_sec"][1], 0.5)
        first = payload.get("first_frame") or {}
        self.assertIn("black", first)
        self.assertIn("blurred", first)
        self.assertFalse(first.get("black"))
        md = (out / "VIDEO.md").read_text(encoding="utf-8")
        self.assertIn("Aspect: 9:16", md)
        self.assertIn("First frame black:", md)
        self.assertIn("Contact sheet:", md)

        black = self.work / "black.mp4"
        ffmpeg = shutil.which("ffmpeg")
        subprocess.run(
            [
                ffmpeg, "-nostdin", "-y", "-hide_banner", "-loglevel", "error",
                "-f", "lavfi", "-i", "color=c=black:s=360x640:d=1:r=24",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", str(black),
            ],
            check=True,
            capture_output=True,
        )
        black_proc = subprocess.run(
            [
                sys.executable,
                str(REPO_ROOT / "studio" / "decompile.py"),
                str(black),
                "--out",
                str(self.work / "black-out"),
                "--json",
            ],
            capture_output=True,
            text=True,
            env=os.environ.copy(),
        )
        self.assertEqual(black_proc.returncode, 0, black_proc.stdout + black_proc.stderr)
        black_payload = json.loads(black_proc.stdout)
        self.assertTrue((black_payload.get("first_frame") or {}).get("black"), black_payload)


if __name__ == "__main__":
    unittest.main()
