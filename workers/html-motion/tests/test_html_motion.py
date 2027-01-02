#!/usr/bin/env python3
"""html-motion worker tests: preflight, templates, easing, 0 B in /tmp."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from reanimate_curve import analyze_progress_series, analyze_video  # noqa: E402
from render_html_motion import (  # noqa: E402
    STYLES,
    capture_playwright_frames,
    html_for_style,
    preflight,
    render,
    write_templates,
)


def _tmp_snapshot() -> set:
    root = Path("/tmp")
    if not root.is_dir():
        return set()
    hits = set()
    for p in root.iterdir():
        name = p.name.lower()
        if name in {"html-motion", "html_motion", "reanimate"} or name.startswith("html-motion-forbidden"):
            hits.add(str(p))
    return hits


class HtmlMotionTests(unittest.TestCase):
    def setUp(self):
        self.data = tempfile.mkdtemp(prefix="ssram-html-motion-")
        os.environ["SSRAM_DATA_DIR"] = self.data
        os.environ["TMPDIR"] = str(Path(self.data) / "tmp")
        Path(os.environ["TMPDIR"]).mkdir(parents=True, exist_ok=True)
        self.before_tmp = _tmp_snapshot()

    def tearDown(self):
        after = _tmp_snapshot()
        leaked = after - self.before_tmp
        self.assertEqual(leaked, set(), f"html-motion wrote to /tmp: {leaked}")

    def test_preflight_honest_json(self):
        payload = preflight()
        self.assertIn("ok", payload)
        self.assertTrue(payload["honest"])
        self.assertIn(payload["capture_backend"], ("playwright", "pillow_svg_fallback", "unavailable"))
        self.assertEqual(payload["ffmpeg_threads"], 1)
        self.assertFalse(payload["tmp_writes_to_slash_tmp"])
        self.assertTrue(str(payload["tmp"]).endswith("tmp"))
        self.assertFalse(str(payload["tmp"]).startswith("/tmp/") and "ssram-html-motion-" not in str(payload["tmp"]))
        proc = subprocess.run(
            [sys.executable, str(ROOT / "render_html_motion.py"), "--preflight"],
            capture_output=True,
            text=True,
            env=os.environ.copy(),
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        cli = json.loads(proc.stdout)
        self.assertTrue(cli["ok"])
        self.assertTrue(cli["ffmpeg"]["available"])

    def test_html_templates_all_styles(self):
        out = Path(self.data) / "templates"
        written = write_templates(out, "uji explainer")
        self.assertEqual(set(written), set(STYLES))
        src = (ROOT / "render_html_motion.py").read_text(encoding="utf-8")
        self.assertNotIn("document.timeline.currentTime", src)
        self.assertIn("getAnimations()", src)
        for style in STYLES:
            html = html_for_style(style, "uji explainer")
            self.assertIn("<html", html)
            self.assertIn("html-motion " + style, html)
            self.assertIn("<html", html)
            self.assertIn("@keyframes grow", html)
            self.assertIn('class="thermo"', html)
            self.assertIn('class="sweep"', html)
            path = Path(written[style])
            self.assertTrue(path.is_file())
            self.assertGreater(path.stat().st_size, 200)
            self.assertTrue(str(path.resolve()).startswith(str(Path(self.data).resolve())))

    def test_render_pillow_fallback_and_mp4(self):
        out = Path(self.data) / "render-launch"
        payload = render(style="launch", out_dir=out, prompt="produk baru", allow_placeholder_audio=True)
        self.assertTrue(payload["ok"], payload)
        self.assertEqual(payload["engine"], "html-motion")
        self.assertGreaterEqual(payload["frames"], 8)
        self.assertTrue(Path(payload["output_path"]).is_file())
        self.assertIn(payload["capture_backend"], ("playwright", "pillow_svg_fallback"))
        frames = sorted((out / "frames").glob("frame_*.png"))
        if frames:
            self.assertGreaterEqual(len(frames), 8)
            hashes = {p.read_bytes() for p in frames}
        else:
            raw = subprocess.run(
                [
                    "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-threads", "1",
                    "-i", str(payload["visual_mp4"]), "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
                ],
                capture_output=True,
                check=True,
            ).stdout
            frame_size = 1080 * 1920 * 3
            n = len(raw) // frame_size
            self.assertGreaterEqual(n, 8)
            hashes = {raw[i * frame_size:(i + 1) * frame_size] for i in range(n)}
            self.assertEqual(len(hashes), n, "captured frames must advance; identical frames freeze video_qa")
            frames = list(hashes)
        if frames and hashes:
            self.assertEqual(len(hashes), len(frames), "captured frames must advance; identical frames freeze video_qa")
        if payload["capture_backend"] != "playwright":
            self.assertTrue(payload["honest_fallback"])

    def test_playwright_capture_seeks_unique_frames(self):
        pf = preflight()
        if not pf["playwright"]["available"]:
            self.skipTest("playwright chromium not available")
        out = Path(self.data) / "pw-frames"
        html_dir = Path(self.data) / "pw-html"
        written = write_templates(html_dir, "seek clock")
        n = capture_playwright_frames(Path(written["vox"]), out)
        frames = sorted(out.glob("frame_*.png"))
        self.assertEqual(len(frames), n)
        self.assertGreaterEqual(n, 8)
        hashes = {p.read_bytes() for p in frames}
        self.assertEqual(len(hashes), n, "playwright must seek CSS animations per frame")

    def test_reanimate_easing_extraction(self):
        linear = [i / 10.0 for i in range(11)]
        ease = [1.0 - (1.0 - i / 10.0) ** 2 for i in range(11)]
        snap = [0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 1.0, 1.0]
        spring = [0.0, 0.4, 0.8, 1.12, 1.05, 0.98, 1.0]
        self.assertEqual(analyze_progress_series(linear), "linear")
        self.assertEqual(analyze_progress_series(ease), "ease-out")
        self.assertEqual(analyze_progress_series(snap), "snap")
        self.assertEqual(analyze_progress_series(spring), "spring")

        out = Path(self.data) / "curve-src"
        rendered = render(style="vox", out_dir=out, prompt="kurva", allow_placeholder_audio=True)
        self.assertTrue(rendered["ok"], rendered)
        curves_dir = Path(self.data) / "curves"
        payload = analyze_video(Path(rendered["visual_mp4"]), curves_dir)
        self.assertTrue(payload["ok"])
        self.assertIn(payload["easing"], ("ease-out", "spring", "linear", "snap"))
        dest = Path(payload["motion_curves"])
        self.assertTrue(dest.is_file())
        self.assertTrue(str(dest.resolve()).startswith(str(Path(self.data).resolve())))

    def test_default_tmp_is_not_slash_tmp(self):
        from render_html_motion import tmp_dir

        p = tmp_dir()
        self.assertTrue(str(p).startswith(self.data))
        self.assertEqual(p.name, "tmp")
        self.assertNotEqual(str(p.resolve()), "/tmp")


if __name__ == "__main__":
    unittest.main()
