"""Readable-comic engine tests."""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from layout import all_page_templates, layout_page, layout_webtoon, order_is_valid, rects_overlap
from letter import MIN_FONT, letter_page, wrap_text, load_font, DIALOGUE_FONT
from placeholder import write_character_refs, write_project_art
from prompt_pack import build_prompt_pack
from script import ScriptError, load_library, load_project, validate_project
from spec import SPECS, check_export_tree, check_images, check_target
from tone import apply_style, black_ratio, flat_gray, unique_values

SAMPLE = ROOT / "samples" / "hujan-surat"


def _copy_sample(tmp: Path) -> Path:
    dest = tmp / "hujan-surat"
    shutil.copytree(SAMPLE, dest)
    return dest


class ScriptTests(unittest.TestCase):
    def test_library_reuse_and_validation(self):
        lib = load_library(SAMPLE / "library" / "characters.json")
        self.assertIn("mira", lib)
        self.assertIn("ren", lib)
        project = load_project(SAMPLE, require_art=False)
        self.assertEqual(project["title"], "Hujan Surat")
        pack = build_prompt_pack(project, "color")
        self.assertEqual(len(pack["panels"]), 7)
        self.assertIn("Mira", pack["panels"][0]["prompt"])
        self.assertIn("no speech balloons", pack["panels"][0]["prompt"])

    def test_rejects_unknown_character_long_balloon_and_no_text_space(self):
        raw = json.loads((SAMPLE / "comic.json").read_text(encoding="utf-8"))
        lib = load_library(SAMPLE / "library" / "characters.json")
        bad = json.loads(json.dumps(raw))
        bad["panels"]["a"]["characters"] = ["ghost"]
        with self.assertRaises(ScriptError):
            validate_project(bad, lib, SAMPLE, require_art=False)
        bad = json.loads(json.dumps(raw))
        bad["panels"]["b"]["dialogue"] = [
            {"kind": "speech", "speaker": "mira", "text": " ".join(["kata"] * 26)}
        ]
        with self.assertRaises(ScriptError):
            validate_project(bad, lib, SAMPLE, require_art=False)
        bad = json.loads(json.dumps(raw))
        bad["panels"]["b"]["lettering_space"] = False
        with self.assertRaises(ScriptError):
            validate_project(bad, lib, SAMPLE, require_art=False)

    def test_same_library_two_episodes(self):
        lib_path = SAMPLE / "library" / "characters.json"
        a = load_library(lib_path)
        b = load_library(lib_path)
        self.assertEqual(a["mira"]["look"], b["mira"]["look"])


class LayoutTests(unittest.TestCase):
    def test_six_templates_no_overlap_both_orders(self):
        templates = all_page_templates()
        self.assertGreaterEqual(len(templates), 6)
        panels = {}
        for tmpl in templates:
            n = {"full": 1, "stack2": 2, "side2": 2, "row3": 3, "grid2x2": 4, "hero_plus2": 3}[tmpl]
            ids = [f"p{i}" for i in range(n)]
            for pid in ids:
                panels[pid] = {"id": pid, "bleed": False}
            page = {"id": tmpl, "template": tmpl, "panels": ids}
            for order in ("ltr", "rtl"):
                placed = layout_page(page, 1200, 1800, order, 16, 36, panels)
                rects = [p["rect"] for p in placed]
                for i, a in enumerate(rects):
                    for b in rects[i + 1 :]:
                        self.assertFalse(rects_overlap(a, b), tmpl)
                self.assertTrue(order_is_valid(rects, order), f"{tmpl} {order}")

    def test_webtoon_gaps(self):
        panels = {
            "a": {"scene": "one"},
            "b": {"scene": "one"},
            "c": {"scene": "two"},
        }
        geo = layout_webtoon(["a", "b", "c"], panels, width=800, gap=250, scene_gap=1000)
        gaps = [g[1] for g in geo["gutters"]]
        self.assertEqual(gaps[0], 250)
        self.assertEqual(gaps[1], 1000)
        with self.assertRaises(ValueError):
            layout_webtoon(["a"], panels, gap=100)


class ToneTests(unittest.TestCase):
    def test_color_passthrough_and_bw_binary(self):
        from PIL import Image

        src = Image.new("RGB", (32, 32), (12, 80, 200))
        color = apply_style(src, "color")
        self.assertEqual(color.getpixel((0, 0)), (12, 80, 200))
        line = apply_style(src, "bw_line")
        tone = apply_style(src, "manga_tone")
        self.assertEqual(set(unique_values(line)), {0, 255})
        self.assertEqual(set(unique_values(tone)), {0, 255})

    def test_twenty_percent_gray_density(self):
        # 20% black coverage means gray value 204.
        gray = flat_gray(204, size=160)
        toned = apply_style(gray, "manga_tone")
        ratio = black_ratio(toned)
        self.assertAlmostEqual(ratio, 0.20, delta=0.03)


class LetterTests(unittest.TestCase):
    def test_wrap_and_min_font(self):
        font = load_font(DIALOGUE_FONT, MIN_FONT["webtoon"])
        lines = wrap_text("Ini tulisan dia yang panjang sekali untuk satu baris", font, 120)
        self.assertGreaterEqual(len(lines), 2)
        placements = [
            {
                "id": "a",
                "rect": (20, 20, 400, 500),
                "panel": {
                    "face_box": [0.35, 0.35, 0.3, 0.25],
                    "dialogue": [
                        {"kind": "speech", "speaker": "mira", "text": "Halo."},
                        {"kind": "thought", "speaker": "mira", "text": "Diam."},
                        {"kind": "caption", "text": "Sore."},
                        {"kind": "sfx", "text": "TAP"},
                    ],
                },
            }
        ]
        layer, meta = letter_page((440, 540), placements, "webtoon", "ltr")
        self.assertEqual(layer.mode, "RGBA")
        self.assertTrue(meta["ok"], meta["issues"])
        for item in meta["items"]:
            self.assertGreaterEqual(item["font_size"], MIN_FONT["webtoon"])
            self.assertFalse(item["overflow"])

    def test_thirty_panels_lettering(self):
        placements = []
        for i in range(30):
            placements.append(
                {
                    "id": f"p{i}",
                    "rect": (10, 10 + i * 0, 300, 360),
                    "panel": {
                        "face_box": [0.35, 0.4, 0.3, 0.25],
                        "dialogue": [{"kind": "speech", "speaker": "mira", "text": f"Baris {i}."}],
                    },
                }
            )
        # Letter each panel on its own canvas so boxes stay inside.
        for placed in placements:
            _, meta = letter_page((320, 380), [placed], "page", "rtl")
            self.assertTrue(meta["ok"], meta["issues"])
            self.assertFalse(meta["items"][0]["covers_face"])


class SpecTests(unittest.TestCase):
    def test_out_of_spec_fails(self):
        from PIL import Image

        with tempfile.TemporaryDirectory() as td:
            folder = Path(td)
            Image.new("RGB", (100, 100), (0, 0, 0)).save(folder / "001.jpg", "JPEG")
            report = check_images(folder, SPECS["webtoon"], exact_size=False)
            self.assertFalse(report["ok"])
            Image.new("RGB", (800, 1400), (255, 255, 255)).save(folder / "002.jpg", "JPEG")
            report = check_target(folder, "webtoon")
            self.assertFalse(report["ok"])


class SampleBuildTests(unittest.TestCase):
    def test_sample_builds_all_styles_and_exports(self):
        from export import build_exports

        with tempfile.TemporaryDirectory() as td:
            project_dir = _copy_sample(Path(td))
            project = load_project(project_dir, require_art=False)
            write_character_refs(project)
            write_project_art(project, overwrite=True)
            project = load_project(project_dir, require_art=True)
            for style in ("color", "bw_line", "manga_tone"):
                out = Path(td) / f"export_{style}"
                report = build_exports(project, style, out)
                self.assertTrue(report["ok"], f"{style}: {report.get('issues')}")
                tree = check_export_tree(out)
                self.assertTrue(tree["ok"], f"{style} recheck: {tree.get('issues')}")
                self.assertTrue((out / "comic.pdf").is_file())
                self.assertTrue((out / "comic.cbz").is_file())
                # Lettering stayed a separate layer.
                self.assertTrue((out / "lettering" / "page001_lettering.json").is_file())
                meta = json.loads((out / "lettering" / "page001_lettering.json").read_text())
                self.assertTrue(meta["items"])


if __name__ == "__main__":
    unittest.main()
