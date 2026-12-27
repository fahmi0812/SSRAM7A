import copy
import json
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from hand_drawn import polyline_length, reveal_polyline, stroke_progress  # noqa: E402
from harness import run_harness  # noqa: E402
from lint import lint_timeline  # noqa: E402
from modes import build_timeline  # noqa: E402
from onetake import default_waypoints, is_monotonic  # noqa: E402
from rig import EXPRESSIONS, expression, expression_names  # noqa: E402
from viseme_sync import visemes_from_words  # noqa: E402


def _data_dir() -> Path:
    raw = os.environ.get("SSRAM_DATA_DIR")
    root = Path(raw) if raw else Path.home() / ".ssram" / "motion-onetake-test"
    root.mkdir(parents=True, exist_ok=True)
    tmp = root / "tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    os.environ["SSRAM_DATA_DIR"] = str(root)
    os.environ["TMPDIR"] = str(tmp)
    return root


class OneTakeHandDrawnTests(unittest.TestCase):
    def test_onetake_monotonic_passes_motion_gates(self):
        tl = build_timeline("3A", improve={"camera_style": "OneTake Continuous"})
        self.assertTrue(tl.get("onetake"))
        waypoints = tl["onetake"]["waypoints"]
        self.assertTrue(is_monotonic(waypoints), waypoints)
        for wp in waypoints:
            self.assertGreaterEqual(float(wp["hold_sec"]), 0.55)
        result = lint_timeline(tl)
        self.assertTrue(result["ok"], result)

    def test_pingpong_camera_rejected(self):
        tl = build_timeline("3A", improve={"camera_style": "OneTake Continuous"})
        bad = copy.deepcopy(tl)
        bad["onetake"] = {
            "waypoints": [
                {"t": 0.0, "x": 10, "y": 0, "zoom": 1.0, "hold_sec": 0.60},
                {"t": 2.0, "x": 80, "y": 0, "zoom": 1.1, "hold_sec": 0.60},
                {"t": 4.0, "x": 10, "y": 0, "zoom": 1.0, "hold_sec": 0.60},
            ]
        }
        bad["camera"]["waypoints"] = bad["onetake"]["waypoints"]
        result = lint_timeline(bad)
        self.assertFalse(result["ok"], result)
        codes = {i["code"] for i in result["issues"]}
        self.assertIn("MOTION-01", codes)

    def test_short_hold_rejected(self):
        tl = build_timeline("3A", improve={"camera_style": "OneTake Continuous"})
        bad = copy.deepcopy(tl)
        bad["onetake"]["waypoints"][0]["hold_sec"] = 0.22
        result = lint_timeline(bad)
        self.assertFalse(result["ok"], result)
        codes = {i["code"] for i in result["issues"]}
        self.assertIn("MOTION-02", codes)

    def test_hand_drawn_progressive_stroke(self):
        pts = [(0.0, 0.0), (10.0, 0.0), (10.0, 10.0)]
        self.assertAlmostEqual(polyline_length(pts), 20.0)
        half = reveal_polyline(pts, 0.5)
        self.assertGreaterEqual(len(half), 2)
        self.assertLess(polyline_length(half), polyline_length(pts) - 1e-6)
        full = reveal_polyline(pts, 1.0)
        self.assertAlmostEqual(polyline_length(full), 20.0)
        self.assertEqual(stroke_progress(0.0, 0.0, 1.0), 0.0)
        self.assertEqual(stroke_progress(1.0, 0.0, 1.0), 1.0)
        tl = build_timeline("3B", improve={"visual_style": "Hand-Drawn Whiteboard"})
        self.assertTrue(tl.get("hand_drawn"))

    def test_thirty_one_expressions(self):
        names = expression_names()
        self.assertEqual(len(names), 31, names)
        expected = {
            "neutral", "happy", "excited", "shocked", "smug", "skeptical", "angry", "furious",
            "sad", "crying", "confused", "thinking", "determined", "nervous", "relieved", "proud",
            "tired", "bored", "shy", "laughing", "wink", "deadpan", "awed", "suspicious",
            "panicked", "focused", "playful", "annoyed", "hopeful", "scheming", "zen",
        }
        self.assertEqual(set(names), expected)
        seen = set()
        for name in names:
            expr = expression(name)
            key = (expr["brow"], expr["eye"], expr["smile"], expr.get("mouth"))
            seen.add(key)
            self.assertIn("brow", expr)
            self.assertIn("eye", expr)
            self.assertIn("mouth", expr)
        self.assertGreaterEqual(len(seen), 24)
        self.assertEqual(expression("calm")["smile"], EXPRESSIONS["neutral"]["smile"])

    def test_word_visemes_lock(self):
        cues = visemes_from_words(
            [
                {"word": "Mama", "start_ms": 0, "end_ms": 400},
                {"word": "fokus", "start_ms": 400, "end_ms": 900},
            ]
        )
        self.assertTrue(cues)
        self.assertEqual(cues[0]["viseme"], "M")
        self.assertTrue(all(c["viseme"] in {"A", "E", "I", "O", "U", "M", "rest"} for c in cues))

    def test_five_gate_onetake_handdrawn_rss(self):
        data = _data_dir()
        out = data / "tmp" / "onetake-handdrawn-out"
        tl = build_timeline(
            "3A",
            width=480,
            height=270,
            fps=8,
            improve={
                "camera_style": "OneTake Continuous",
                "visual_style": "Hand-Drawn Whiteboard",
            },
        )
        report = run_harness(tl, out)
        self.assertTrue(report["ok"], json.dumps(report, indent=2)[:2500])
        g5 = report["gates"][4]
        self.assertLess(g5["peak_rss_mib"], 235)
        self.assertFalse(g5["zoompan"])
        self.assertEqual(g5["ffmpeg"]["threads"], 1)
        self.assertTrue((out / "explainer.mp4").exists())
        self.assertTrue(is_monotonic(default_waypoints(tl)))


if __name__ == "__main__":
    unittest.main()
