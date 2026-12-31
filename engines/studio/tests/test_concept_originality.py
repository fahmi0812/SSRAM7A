"""concept_1to1 originality gate: 0, 1, and 2 recorded changes."""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core.config import Muse7Config  # noqa: E402
from studio.remake import evaluate_originality, plan_remake, record_originality  # noqa: E402
from studio.trend import parse_formulas_bytes, sync_formulas  # noqa: E402

FIXTURE = REPO_ROOT / "tests" / "fixtures" / "formulas.json"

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

    def test_missing_records_are_not_a_silent_skip(self) -> None:
        report = evaluate_originality({"remake_fidelity": "concept_1to1"})
        self.assertEqual(report["status"], "not_recorded")
        self.assertTrue(report["ok"])
        self.assertTrue(report["warning"])

    def test_planner_concept_plan_records_originality(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            data_dir = Path(td) / "muse7_data"
            studio_dir = data_dir / "studio"
            with mock.patch.dict(
                os.environ,
                {
                    "MUSE7_HOME": str(REPO_ROOT),
                    "MUSE7_DATA_DIR": str(data_dir),
                    "MUSE7_STUDIO_DIR": str(studio_dir),
                },
                clear=False,
            ):
                cfg = Muse7Config()
            payload = parse_formulas_bytes(FIXTURE.read_bytes())
            sync_formulas(payload, data_dir=cfg.data_dir, source_url="fixture")
            plan = plan_remake(
                {
                    "title": "night market accusation hook",
                    "query": "night market accusation hook",
                    "kind": "query",
                },
                formula_id="F01",
                remake_fidelity="concept_1to1",
                character_preset="locked-host",
                allow_unverified_source=True,
                data_dir=cfg.data_dir,
                persist=False,
            )
        self.assertEqual(plan["remake_fidelity"], "concept_1to1")
        self.assertIsInstance(plan.get("source_originality"), dict)
        self.assertIsInstance(plan.get("remake_originality"), dict)
        report = evaluate_originality(plan)
        self.assertNotEqual(report["status"], "skipped")
        self.assertIn(report["status"], {"PASS", "WARN", "FAIL", "not_recorded"})

    def test_record_originality_keeps_explicit_fields(self) -> None:
        plan = {
            "remake_fidelity": "concept_1to1",
            "source_originality": dict(SOURCE),
            "remake_originality": dict(SOURCE),
        }
        record_originality(plan)
        self.assertEqual(plan["source_originality"]["setting"], SOURCE["setting"])


if __name__ == "__main__":
    unittest.main()
