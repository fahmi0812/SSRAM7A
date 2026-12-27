import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from harness import gate1, gate2, gate4, health, preview, run_harness  # noqa: E402
from modes import build_timeline  # noqa: E402


class HarnessTests(unittest.TestCase):
    def test_health(self):
        rep = health()
        self.assertTrue(rep["ok"], rep)
        self.assertGreaterEqual(rep["props"], 30)
        self.assertTrue(rep["linter"])
        self.assertTrue(rep["fk_self_test"]["ok"])

    def test_preview_modes(self):
        for mode in ("3A", "3B", "3C", "3D"):
            payload = preview(mode, "", {"improve": "Auto"})
            self.assertTrue(payload["ok"], payload)
            self.assertEqual(len(payload["script"]), 3)
            self.assertEqual(len(payload["shotlist"]), 3)

    def test_gates_1_2_4_on_demo(self):
        tl = build_timeline("3A")
        self.assertTrue(gate1(tl)["ok"])
        self.assertTrue(gate2(tl)["ok"])
        self.assertTrue(gate4(tl)["ok"])

    def test_five_gate_render(self):
        old_data = os.environ.get("SSRAM_DATA_DIR")
        old_tmp = os.environ.get("TMPDIR")
        data = tempfile.mkdtemp(prefix="ssram-motion-test-")
        os.environ["TMPDIR"] = str(Path(data) / "tmp")
        os.environ["SSRAM_DATA_DIR"] = data
        self.addCleanup(lambda: os.environ.__setitem__("SSRAM_DATA_DIR", old_data) if old_data is not None else os.environ.pop("SSRAM_DATA_DIR", None))
        self.addCleanup(lambda: os.environ.__setitem__("TMPDIR", old_tmp) if old_tmp is not None else os.environ.pop("TMPDIR", None))
        out = Path(data) / "out"
        tl = build_timeline("3A", width=480, height=270, fps=8)
        report = run_harness(tl, out)
        self.assertTrue(report["ok"], json.dumps(report, indent=2)[:2000])
        self.assertEqual(len(report["gates"]), 5)
        self.assertTrue(all(g["ok"] for g in report["gates"]))
        self.assertTrue((out / "explainer.mp4").exists())
        self.assertTrue((out / "contact_sheet.png").exists())
        g5 = report["gates"][4]
        self.assertLess(g5["peak_rss_mib"], 235)
        self.assertFalse(g5["zoompan"])
        self.assertTrue(g5["ffprobe"]["ok"])


if __name__ == "__main__":
    unittest.main()
