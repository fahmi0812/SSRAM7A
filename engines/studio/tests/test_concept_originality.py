"""concept_1to1 originality gate: 0, 1, and 2 recorded changes."""

import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from studio.remake import evaluate_originality  # noqa: E402

SOURCE = {
    "character": "source host in a red coat",
    "script": "open on the original accusation",
    "setting": "night market stall",
    "audio": "source viral bed",
}


def _plan(remake: dict, *, strict: bool = False) -> dict:
    return {
        "remake_fidelity": "concept_1to1",
        "source_originality": dict(SOURCE),
        "remake_originality": remake,
        "originality_strict": strict,
    }


class ConceptOriginalityTests(unittest.TestCase):
    def test_zero_changes_warns_and_fails_strict(self) -> None:
        plan = _plan(dict(SOURCE))
        report = evaluate_originality(plan)
        self.assertEqual(report["changed_count"], 0)
        self.assertEqual(report["status"], "WARN")
        self.assertTrue(report["ok"])
        self.assertEqual(report["changed"], [])
        strict = evaluate_originality(plan, strict=True)
        self.assertEqual(strict["status"], "FAIL")
        self.assertFalse(strict["ok"])

    def test_one_change_warns_and_fails_strict(self) -> None:
        remake = dict(SOURCE)
        remake["character"] = "our locked host in a blue coat"
        report = evaluate_originality(_plan(remake))
        self.assertEqual(report["changed"], ["character"])
        self.assertEqual(report["status"], "WARN")
        self.assertTrue(report["dimensions"]["character"]["changed"])
        self.assertFalse(report["dimensions"]["script"]["changed"])
        strict = evaluate_originality(_plan(remake), strict=True)
        self.assertFalse(strict["ok"])

    def test_two_changes_pass(self) -> None:
        remake = dict(SOURCE)
        remake["character"] = "our locked host in a blue coat"
        remake["setting"] = "daytime rooftop garden"
        report = evaluate_originality(_plan(remake, strict=True), strict=True)
        self.assertEqual(report["changed"], ["character", "setting"])
        self.assertEqual(report["changed_count"], 2)
        self.assertEqual(report["status"], "PASS")
        self.assertTrue(report["ok"])
        self.assertIsNone(report["warning"])


if __name__ == "__main__":
    unittest.main()
