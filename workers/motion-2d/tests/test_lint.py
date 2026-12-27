import copy
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from lint import lint_timeline  # noqa: E402
from modes import build_timeline  # noqa: E402


class LintTests(unittest.TestCase):
    def setUp(self):
        self.ok = build_timeline("3A")

    def test_valid_timeline_passes(self):
        result = lint_timeline(self.ok)
        self.assertTrue(result["ok"], result)

    def test_overlap_dialogue_fails(self):
        bad = copy.deepcopy(self.ok)
        beats = bad["scenes"][0]["beats"]
        beats[1]["start"] = beats[0]["start"] + 0.2
        result = lint_timeline(bad)
        self.assertFalse(result["ok"])
        self.assertTrue(any(i["code"] == "overlap_dialogue" for i in result["issues"]))

    def test_oob_actor_fails(self):
        bad = copy.deepcopy(self.ok)
        bad["scenes"][0]["beats"][0]["actors"][0]["x"] = 9999
        result = lint_timeline(bad)
        self.assertFalse(result["ok"])
        self.assertTrue(any(i["code"] == "oob_actor" for i in result["issues"]))

    def test_detached_joints_fail(self):
        bad = copy.deepcopy(self.ok)
        actor = bad["scenes"][0]["beats"][0]["actors"][0]
        actor["joints"] = {
            "pelvis": [180, 230],
            "spine": [180, 100],
            "neck": [180, 90],
            "head": [180, 80],
            "shoulder_l": [10, 10],
            "elbow_l": [400, 10],
            "hand_l": [500, 10],
            "shoulder_r": [200, 180],
            "elbow_r": [220, 200],
            "hand_r": [240, 220],
            "hip_l": [170, 240],
            "knee_l": [170, 280],
            "foot_l": [170, 310],
            "hip_r": [190, 240],
            "knee_r": [190, 280],
            "foot_r": [190, 310],
        }
        result = lint_timeline(bad)
        self.assertFalse(result["ok"])
        self.assertTrue(any(i["code"] == "detached_joints" for i in result["issues"]))

    def test_short_dialogue_fails(self):
        bad = copy.deepcopy(self.ok)
        bad["scenes"][0]["beats"][0]["end"] = bad["scenes"][0]["beats"][0]["start"] + 1.0
        result = lint_timeline(bad)
        self.assertFalse(result["ok"])
        self.assertTrue(any(i["code"] == "short_dialogue" for i in result["issues"]))

    def test_zero_duration_fails(self):
        bad = copy.deepcopy(self.ok)
        bad["scenes"][0]["beats"][0]["end"] = bad["scenes"][0]["beats"][0]["start"]
        result = lint_timeline(bad)
        self.assertFalse(result["ok"])
        self.assertTrue(any(i["code"] == "short_dialogue" for i in result["issues"]))

    def test_calm_shake_fails(self):
        bad = copy.deepcopy(self.ok)
        bad["scenes"][0]["beats"][0]["calm"] = True
        bad["scenes"][0]["beats"][0]["shake"] = 2.5
        result = lint_timeline(bad)
        self.assertFalse(result["ok"])
        self.assertTrue(any(i["code"] == "calm_shake" for i in result["issues"]))

    def test_missing_visemes_fail(self):
        bad = copy.deepcopy(self.ok)
        bad["scenes"][0]["beats"][0]["visemes"] = []
        result = lint_timeline(bad)
        self.assertFalse(result["ok"])
        self.assertTrue(any(i["code"] == "missing_visemes" for i in result["issues"]))

    def test_invalid_prop_fails(self):
        bad = copy.deepcopy(self.ok)
        bad["scenes"][0]["beats"][0]["props"] = [{"id": "not_a_real_prop", "x": 10, "y": 10}]
        result = lint_timeline(bad)
        self.assertFalse(result["ok"])
        self.assertTrue(any(i["code"] == "invalid_prop" for i in result["issues"]))

    def test_motion01_02_rejects_abab_022(self):
        bad = copy.deepcopy(self.ok)
        beat = bad["scenes"][0]["beats"][0]
        beat["end"] = beat["start"] + 0.88
        beat["dialogue"] = ""
        beat["visemes"] = []
        beat["pose_sequence"] = [
            {"id": "A", "hold_sec": 0.22},
            {"id": "B", "hold_sec": 0.22},
            {"id": "A", "hold_sec": 0.22},
            {"id": "B", "hold_sec": 0.22},
        ]
        result = lint_timeline(bad)
        self.assertFalse(result["ok"], result)
        codes = {i["code"] for i in result["issues"]}
        self.assertTrue("MOTION-01" in codes or "MOTION-02" in codes, result)

    def test_monotonic_forward_holds_pass(self):
        good = copy.deepcopy(self.ok)
        beat = good["scenes"][0]["beats"][0]
        beat["pose_sequence"] = [
            {"id": "prep", "role": "prep", "hold_sec": 0.60},
            {"id": "action", "role": "action", "hold_sec": 0.60},
            {"id": "peak", "role": "peak", "hold_sec": 0.60},
            {"id": "settle", "role": "settle", "hold_sec": 0.60},
        ]
        result = lint_timeline(good)
        self.assertTrue(result["ok"], result)


if __name__ == "__main__":
    unittest.main()
