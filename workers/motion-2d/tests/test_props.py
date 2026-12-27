import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from props import health, load_props, svg_for  # noqa: E402


REQUIRED = [
    "laptop", "phone", "whiteboard", "chart", "lightbulb", "coffee", "megaphone",
    "rocket", "coin", "trophy", "clock", "calendar", "speech_bubble", "thought_bubble",
    "arrow", "checkmark", "warning", "camera", "mic", "book", "desk", "chair", "car",
    "house", "cloud", "sun", "moon", "fire", "heart", "star",
]


class PropTests(unittest.TestCase):
    def test_at_least_30_props(self):
        lib = load_props()
        self.assertGreaterEqual(lib["count"], 30)
        for pid in REQUIRED:
            self.assertIn(pid, lib["props"])
            self.assertTrue(lib["props"][pid]["svg"])

    def test_svg_wrapper(self):
        svg = svg_for("laptop", 10, 20, 1.5)
        self.assertIn("prop-laptop", svg)
        self.assertIn("translate(10,20)", svg)

    def test_health(self):
        rep = health()
        self.assertTrue(rep["ok"], rep)
        self.assertGreaterEqual(rep["count"], 30)


if __name__ == "__main__":
    unittest.main()
