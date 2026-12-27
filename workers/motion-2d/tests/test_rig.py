import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from rig import (  # noqa: E402
    CONTINUITY_EPS,
    VISEMES,
    continuity_errors,
    ease_in_out_cubic,
    hold,
    letter_viseme,
    pose_angles,
    sample_motion,
    self_test,
    solve,
    spring,
    viseme_at,
    visemes_for_text,
    walk_cycle,
)


class RigTests(unittest.TestCase):
    def test_self_test_continuity(self):
        result = self_test()
        self.assertTrue(result["ok"], result)
        self.assertLess(result["max_delta"], CONTINUITY_EPS)
        self.assertGreaterEqual(result["samples"], 100)

    def test_poses_never_detach(self):
        for name in ("idle", "walk_a", "walk_b", "point", "gesture", "sit", "wave"):
            joints = solve(pose_angles(name), root=(200, 240), scale=1.0)
            self.assertEqual(continuity_errors(joints), [], name)

    def test_walk_point_sit_gesture(self):
        for i in range(16):
            joints = solve(walk_cycle(i / 16), root=(180, 230))
            self.assertLess(max((e["delta"] for e in continuity_errors(joints)), default=0), CONTINUITY_EPS)
        for kind in ("point", "sit", "gesture", "wave", "talk"):
            joints = solve(sample_motion(kind, 0.7, 1.0), root=(180, 230))
            self.assertEqual(continuity_errors(joints), [])

    def test_visemes(self):
        self.assertEqual(set(VISEMES), {"A", "E", "I", "O", "U", "M", "rest"})
        self.assertEqual(letter_viseme("a"), "A")
        self.assertEqual(letter_viseme("m"), "M")
        self.assertEqual(letter_viseme(" "), "rest")
        cues = visemes_for_text("Mama", 0.0, 2.0)
        self.assertTrue(cues)
        self.assertEqual(viseme_at(cues, 0.0), "M")
        self.assertIn(viseme_at(cues, 0.6), VISEMES)

    def test_easing(self):
        self.assertAlmostEqual(ease_in_out_cubic(0.0), 0.0)
        self.assertAlmostEqual(ease_in_out_cubic(1.0), 1.0)
        self.assertGreater(ease_in_out_cubic(0.5), 0.4)
        self.assertEqual(hold(0.9), 0.0)
        self.assertEqual(hold(1.0), 1.0)
        self.assertTrue(math.isfinite(spring(0.4)))


if __name__ == "__main__":
    unittest.main()
