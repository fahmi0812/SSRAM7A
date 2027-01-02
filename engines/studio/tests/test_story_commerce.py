"""Tests for the audio-first story-commerce storyboard planner."""

import json
import os
import shutil
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from studio.story_commerce import (
    MIN_HOLD_SEC,
    allocate_audio_first_shots,
    build_story_commerce_plan,
    compute_twist_checkpoints,
)


def _sample_words(duration_s: float = 120.0) -> list[dict]:
    words = []
    t_ms = 120
    idx = 0
    while t_ms < int(duration_s * 1000):
        idx += 1
        token = f"kata{idx}." if idx % 8 == 0 else f"kata{idx}"
        words.append({"word": token, "start_ms": t_ms, "end_ms": t_ms + 320})
        t_ms += 480 if idx % 8 == 0 else 360
    return words


class TestStoryCommercePlanner(unittest.TestCase):
    def setUp(self) -> None:
        self.base = Path.home() / ".ssram" / "tmp" / f"test_sc_{os.getpid()}"
        self.base.mkdir(parents=True, exist_ok=True)
        self.addCleanup(lambda: shutil.rmtree(self.base, ignore_errors=True))

    def test_allocate_shots_enforces_min_hold_and_monotonic_timestamps(self) -> None:
        words = _sample_words(32.0)
        shots = allocate_audio_first_shots(words, target_beat_sec=3.0)
        self.assertGreaterEqual(len(shots), 6)
        prev_end = 0.0
        for s in shots:
            self.assertGreaterEqual(s["duration"], MIN_HOLD_SEC)
            self.assertGreaterEqual(s["start"], prev_end - 1e-3)
            prev_end = s["end"]

    def test_twist_checkpoints_for_long_retention_story(self) -> None:
        self.assertEqual(compute_twist_checkpoints(45.0), [])
        twists = compute_twist_checkpoints(120.0)
        self.assertEqual([tw["target_sec"] for tw in twists], [30.0, 60.0, 90.0])

    def test_build_story_commerce_plan_from_json_and_srt(self) -> None:
        words_file = self.base / "vo.json"
        words_file.write_text(json.dumps({"words": _sample_words(125.0)}), encoding="utf-8")
        out_dir = self.base / "plan_ok"
        res = build_story_commerce_plan(
            words_file,
            out_dir,
            product="Ketel Stainless 2L",
            subtheme="drama-keluarga",
        )
        self.assertTrue(res["ok"])
        self.assertTrue(res["hook_0_3s_ok"])
        self.assertTrue(res["single_product_ok"])
        self.assertEqual(len(res["twist_checkpoints"]), 3)
        self.assertTrue(res["disclosure"]["ai_disclosure_required"])
        self.assertIn("story_logic_ok", res["human_qa_checklist"])
        self.assertTrue((out_dir / "storyboard.json").is_file())
        self.assertTrue((out_dir / "STORY_PLAN.md").is_file())

        # Multi-SKU input should flag single_product_ok=False cleanly.
        srt = self.base / "vo.srt"
        srt.write_text(
            "1\n00:00:00,150 --> 00:00:03,800\nMalam itu pintunya diketuk tiga kali.\n\n"
            "2\n00:00:04,000 --> 00:00:08,200\nNenek langsung mengeluarkan panci hangat dari dapur.\n",
            encoding="utf-8",
        )
        multi = build_story_commerce_plan(
            srt,
            self.base / "plan_multi",
            product="Ketel, Panci",
            subtheme="cerita-rakyat",
        )
        self.assertTrue(multi["ok"])
        self.assertFalse(multi["single_product_ok"])
        self.assertIn("multiple products", multi["product_warning"])


if __name__ == "__main__":
    unittest.main()
