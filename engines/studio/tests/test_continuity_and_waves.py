"""Unit tests for process continuity, CONT-01 advisories, comic_plan rules, and cel-waves CLI."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any, Dict

from studio import comic_plan
from studio.brief_compiler import compile_from_prompt, compile_from_spec
from studio.contracts import ExitCode
from studio.episodes import validate_episode_schema
from studio.linter import lint_episode
from studio.presets import DEFAULT_STYLE_PRESET


def _make_base_episode(scenes: list) -> Dict[str, Any]:
    return {
        "schema_version": "3.1",
        "episode_id": "ep-cont-test",
        "title": "Uji Kontinuitas Proses Cerita",
        "topic": "alur cerita dan transisi lokasi",
        "language": "id",
        "aspect_ratio": "9:16",
        "style_preset": DEFAULT_STYLE_PRESET,
        "character_preset": None,
        "asset_mode": "frame_sequence_tts",
        "agency_state": "INIT",
        "hook_id": "H01",
        "formula_id": "",
        "target_duration_sec": sum(float(s["duration_sec"]) for s in scenes),
        "locked_width": None,
        "locked_height": None,
        "audio_mode": "tts",
        "audio_duration_sec": None,
        "brief_6slot": {
            "hook_tension": "Cek celah transisi lokasi.",
            "audience_stakes": "Penonton bingung saat tokoh melompat.",
            "core_twist": "Transisi singkat menjaga alur cerita.",
            "proof_evidence": "Perbandingan dua adegan berurutan.",
            "payoff_loop": "Tambahkan beat perjalanan sebelum tiba.",
            "style_preset": DEFAULT_STYLE_PRESET,
            "character_preset": None,
            "ai_disclosure": "stylized_exempt",
            "pacing_wpm": 90,
        },
        "scenes": scenes,
        "host_batch": None,
        "qa_summary": {},
        "deliverables": {},
        "updated_at": "2026-12-27T00:00:00+00:00",
    }


def _cam(motion: str, process_phase: str = "") -> Dict[str, Any]:
    data: Dict[str, Any] = {
        "motion": motion,
        "zoom_start": 1.0,
        "zoom_end": 1.08,
        "pan_x_start": 0.0,
        "pan_x_end": 0.0,
        "pan_y_start": 0.0,
        "pan_y_end": 0.0,
        "roll_deg": 0.0,
    }
    if process_phase:
        data["process_phase"] = process_phase
    return data


class TestContinuityAndWaves(unittest.TestCase):
    def test_compile_from_prompt_emits_process_phase_and_passes_schema(self) -> None:
        ep = compile_from_prompt(
            "cara mengurai antrean sistem server cepat",
            episode_id="ep-prompt-6",
            target_duration_sec=24,
            save=False,
        )
        validate_episode_schema(ep)
        scenes = ep["scenes"]
        self.assertGreaterEqual(len(scenes), 5)
        phases = [sc["camera"].get("process_phase") for sc in scenes]
        transitions = [sc["camera"].get("transition_from_prev") for sc in scenes]
        self.assertIn("travel_or_process", phases)
        self.assertEqual(transitions[0], "establishing_open")
        self.assertIn("travel_bridge", transitions)
        for sc in scenes[1:]:
            self.assertNotIn("visual for ", sc["visual_prompt"].lower())

    def test_compile_from_spec_preserves_and_fills_process_phase(self) -> None:
        spec = {
            "title": "Uji Spesifikasi Kontinuitas",
            "topic": "alur transisi ruang",
            "language": "id",
            "aspect_ratio": "9:16",
            "style_preset": DEFAULT_STYLE_PRESET,
            "scenes": [
                {
                    "scene_id": "S01",
                    "duration_sec": 3.0,
                    "narration": "Di awal tokoh berdiri di ruang guild.",
                    "visual_prompt": "standing in guild hall, 9:16 framing",
                    "camera": {"motion": "push_in_subtle", "process_phase": "setup"},
                },
                {
                    "scene_id": "S02",
                    "duration_sec": 4.0,
                    "narration": "Tokoh berjalan menuju gerbang dungeon.",
                    "visual_prompt": "walking along stone corridor toward dungeon gate, 9:16 framing",
                    "camera": {"motion": "pan_right_editorial"},
                },
                {
                    "scene_id": "S03",
                    "duration_sec": 4.0,
                    "narration": "Serangan cepat muncul di depan.",
                    "visual_prompt": "leaning into sudden dash, 9:16 framing",
                    "camera": {"motion": "pull_out_reveal", "process_phase": "action"},
                },
                {
                    "scene_id": "S04",
                    "duration_sec": 4.0,
                    "narration": "Tokoh menarik napas lega setelahnya.",
                    "visual_prompt": "calm expression after stop, 9:16 framing",
                    "camera": {"motion": "drift_up_hero"},
                },
            ],
        }
        ep = compile_from_spec(spec, episode_id="ep-spec-cont", save=False, process_mode="off")
        validate_episode_schema(ep)
        cams = [sc["camera"] for sc in ep["scenes"]]
        self.assertEqual(cams[0]["process_phase"], "setup")
        self.assertEqual(cams[1]["process_phase"], "travel_or_process")
        self.assertEqual(cams[1]["transition_from_prev"], "travel_bridge")
        self.assertEqual(cams[2]["process_phase"], "action")
        self.assertEqual(cams[3]["process_phase"], "reaction")

    def test_comic_plan_continuity_rules_and_storyboard_step(self) -> None:
        self.assertTrue(comic_plan.CONTINUITY_RULES["no_teleportation"])
        self.assertEqual(
            comic_plan.CONTINUITY_RULES["action_process_chain"],
            ("anticipation", "process", "peak_action", "reaction_follow_through"),
        )
        self.assertEqual(comic_plan.CONTINUITY_RULES["default_cel_preset"], "limited_anime")
        self.assertEqual(comic_plan.CONTINUITY_RULES["max_calls_per_wave"], 4)
        self.assertIn("storyboard_12_halaman", comic_plan.FLOW_STEPS)
        source = Path(comic_plan.__file__).read_text(encoding="utf-8")
        self.assertIn("dilarang teleportasi langsung tiba", source)
        self.assertIn("anticipation->proses->aksi->reaksi", source)

    def test_linter_cont01_flags_abrupt_jump_warn_only(self) -> None:
        scenes = [
            {
                "scene_id": "S01",
                "duration_sec": 3.0,
                "narration": "Tokoh berdiskusi di guild.",
                "visual_prompt": "two characters inside guild hall, 9:16 framing",
                "visual_source": "host_image",
                "card_headline": "Guild",
                "card_subtext": "Diskusi",
                "camera": _cam("push_in_subtle", "setup"),
                "captions": [],
                "target_frames": 0,
            },
            {
                "scene_id": "S02",
                "duration_sec": 4.0,
                "narration": "Mereka bertarung di dungeon.",
                "visual_prompt": "battle stance inside dark dungeon, 9:16 framing",
                "visual_source": "host_image",
                "card_headline": "Dungeon",
                "card_subtext": "Pertarungan",
                "camera": _cam("pan_right_editorial", "action"),
                "captions": [],
                "target_frames": 0,
            },
        ]
        report = lint_episode(_make_base_episode(scenes))
        cont_hits = [f for f in report["findings"] if f["rule_id"] == "CONT-01"]
        self.assertEqual(len(cont_hits), 1)
        self.assertEqual(cont_hits[0]["severity"], "WARN")
        self.assertEqual(cont_hits[0]["scene_id"], "S01->S02")

    def test_linter_cont01_clean_when_travel_verb_present(self) -> None:
        scenes = [
            {
                "scene_id": "S01",
                "duration_sec": 3.0,
                "narration": "Tokoh berdiskusi di guild.",
                "visual_prompt": "two characters inside guild hall, 9:16 framing",
                "visual_source": "host_image",
                "card_headline": "Guild",
                "card_subtext": "Diskusi",
                "camera": _cam("push_in_subtle", "setup"),
                "captions": [],
                "target_frames": 0,
            },
            {
                "scene_id": "S02",
                "duration_sec": 4.0,
                "narration": "Mereka berjalan menuju gerbang dungeon.",
                "visual_prompt": "walking through stone path toward dungeon gate, 9:16 framing",
                "visual_source": "host_image",
                "card_headline": "Menuju",
                "card_subtext": "Perjalanan",
                "camera": _cam("pan_right_editorial", "travel_or_process"),
                "captions": [],
                "target_frames": 0,
            },
        ]
        report = lint_episode(_make_base_episode(scenes))
        cont_hits = [f for f in report["findings"] if f["rule_id"] == "CONT-01"]
        self.assertEqual(cont_hits, [])

    def test_linter_cont01_flags_three_consecutive_action_beats(self) -> None:
        scenes = [
            {
                "scene_id": "S01",
                "duration_sec": 3.0,
                "narration": "Tokoh mulai di arena.",
                "visual_prompt": "wide arena framing, 9:16 framing",
                "visual_source": "host_image",
                "card_headline": "Awal",
                "card_subtext": "Arena",
                "camera": _cam("push_in_subtle", "action"),
                "captions": [],
                "target_frames": 0,
            },
            {
                "scene_id": "S02",
                "duration_sec": 4.0,
                "narration": "Serangan pertama di arena.",
                "visual_prompt": "fast strike in arena, 9:16 framing",
                "visual_source": "host_image",
                "card_headline": "Aksi",
                "card_subtext": "Serangan",
                "camera": _cam("pan_right_editorial", "action"),
                "captions": [],
                "target_frames": 0,
            },
            {
                "scene_id": "S03",
                "duration_sec": 4.0,
                "narration": "Serangan kedua di arena.",
                "visual_prompt": "counter dash in arena, 9:16 framing",
                "visual_source": "host_image",
                "card_headline": "Aksi",
                "card_subtext": "Balasan",
                "camera": _cam("pull_out_reveal", "action"),
                "captions": [],
                "target_frames": 0,
            },
            {
                "scene_id": "S04",
                "duration_sec": 4.0,
                "narration": "Penutup tenang di arena.",
                "visual_prompt": "settle stance in arena, 9:16 framing",
                "visual_source": "host_image",
                "card_headline": "Akhir",
                "card_subtext": "Tenang",
                "camera": _cam("drift_up_hero", "reaction"),
                "captions": [],
                "target_frames": 0,
            },
        ]
        report = lint_episode(_make_base_episode(scenes))
        cont_hits = [f for f in report["findings"] if f["rule_id"] == "CONT-06"]
        self.assertGreaterEqual(len(cont_hits), 1)
        self.assertEqual(cont_hits[0]["severity"], "WARN")
        self.assertTrue(any(hit["scene_id"] == "S01->S03" for hit in cont_hits))

    def test_cli_frame_seq_help_and_cel_waves_smoke(self) -> None:
        env = dict(os.environ)
        env["MUSE7_DATA_DIR"] = str(Path.home() / ".muse7")
        env["TMPDIR"] = str(Path(env["MUSE7_DATA_DIR"]) / "tmp")
        Path(env["TMPDIR"]).mkdir(parents=True, exist_ok=True)

        help_proc = subprocess.run(
            [sys.executable, "-m", "cli.muse7_ctl", "studio", "frame-seq", "--help"],
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )
        self.assertEqual(help_proc.returncode, 0, help_proc.stderr)
        for token in ("--cel-preset", "--shot-counts", "--strict-frame-target", "cel_frames"):
            self.assertIn(token, help_proc.stdout)

        ep = compile_from_prompt(
            "cara mengurai antrean sistem server cepat",
            episode_id="ep-cel-cli",
            target_duration_sec=24,
            save=False,
        )
        with tempfile.TemporaryDirectory(dir=env["TMPDIR"]) as td:
            ep_file = Path(td) / "ep.json"
            ep_file.write_text(json.dumps(ep), encoding="utf-8")
            wave_proc = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "cli.muse7_ctl",
                    "studio",
                    "cel-waves",
                    "--episode",
                    str(ep_file),
                    "--cel-preset",
                    "limited_anime",
                    "--json",
                ],
                capture_output=True,
                text=True,
                env=env,
                check=False,
            )
            bad_wave_proc = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "cli.muse7_ctl",
                    "studio",
                    "cel-waves",
                    "--episode",
                    str(ep_file),
                    "--max-calls-per-wave",
                    "5",
                    "--json",
                ],
                capture_output=True,
                text=True,
                env=env,
                check=False,
            )
        self.assertEqual(wave_proc.returncode, 0, wave_proc.stderr)
        payload = json.loads(wave_proc.stdout)
        self.assertTrue(payload["ok"])
        details = payload["details"]
        self.assertEqual(details["total_shots"], len(ep["scenes"]))
        self.assertGreater(details["total_waves"], 0)
        for batch in details["waves"]:
            items = batch["items"]
            self.assertLessEqual(len(items), 4)
            for item in items:
                dep = item.get("depends_on")
                self.assertTrue(dep is None or str(dep).startswith("S"))
        self.assertEqual(bad_wave_proc.returncode, int(ExitCode.CLI_OR_THROTTLE))
        bad_payload = json.loads(bad_wave_proc.stdout)
        self.assertFalse(bad_payload["ok"])
        self.assertEqual(bad_payload["error_code"], "INVALID_INPUT")


if __name__ == "__main__":
    unittest.main()
