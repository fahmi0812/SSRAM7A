"""V2 living film continuity contract tests: assets, planner, compiler, waves, linter, CLI."""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any, Dict, List

from studio.brief_compiler import compile_from_prompt, compile_from_spec
from studio.contracts import ExitCode
from studio.episodes import validate_episode_schema
from studio.linter import lint_episode
from studio.presets import DEFAULT_STYLE_PRESET, load_cinematography_playbook, resolve_playbook_fragment
from studio.process_planner import (
    CAMERA_CONTINUITY_KEYS,
    STATE_WEAR_LEVELS,
    expand_process_beats,
    load_process_grammars,
    split_story_clauses,
)
from studio.prompt_compiler import build_targeted_revision_wave, compile_host_syscall_waves

_REPO_ROOT = Path(__file__).resolve().parent.parent
_ASSETS_DIR = _REPO_ROOT / "assets"
_STORY_PROMPT_ID = "Laras keluar guild, menelusuri jalan ke dungeon, masuk gerbang, lalu bertarung melawan slime"
_DIGIT_RE = re.compile(r"\d")


def _muse_env() -> Dict[str, str]:
    env = dict(os.environ)
    data_dir = Path.home() / ".muse7"
    tmp_dir = data_dir / "tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    env["MUSE7_DATA_DIR"] = str(data_dir)
    env["TMPDIR"] = str(tmp_dir)
    return env


def _base_episode(scenes: List[Dict[str, Any]]) -> Dict[str, Any]:
    return {
        "schema_version": "3.1",
        "episode_id": "ep-living-film-v2",
        "title": "Uji Kontinuitas Film Hidup",
        "topic": "alur cerita kontinu tanpa lompatan",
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
            "hook_tension": "Cek kontinuitas adegan cerita.",
            "audience_stakes": "Penonton bingung saat posisi melompat.",
            "core_twist": "Transisi proses menjaga ruang dan waktu.",
            "proof_evidence": "Audit rantai state antar adegan berurutan.",
            "payoff_loop": "Pertahankan arah gerak dan tingkat keausan.",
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


def _cam(motion: str, **extra: Any) -> Dict[str, Any]:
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
    data.update(extra)
    return data


def _scene(
    scene_id: str,
    narration: str,
    visual_prompt: str,
    motion: str,
    duration_sec: float = 3.0,
    **cam_extra: Any,
) -> Dict[str, Any]:
    return {
        "scene_id": scene_id,
        "duration_sec": duration_sec,
        "narration": narration,
        "visual_prompt": visual_prompt,
        "visual_source": "host_image",
        "card_headline": scene_id,
        "card_subtext": narration[:40],
        "camera": _cam(motion, **cam_extra),
        "captions": [],
        "target_frames": 0,
    }


class TestLivingFilmContinuityV2(unittest.TestCase):
    def test_process_grammars_contract(self) -> None:
        data = load_process_grammars(assets_dir=_ASSETS_DIR)
        grammars = data["grammars"]
        sources = data["sources_and_licenses"]
        self.assertEqual(len(grammars), 8)
        self.assertEqual(len(sources), 5)

        cc_by_entries = [s for s in sources if s.get("license") == "CC-BY-4.0"]
        self.assertGreaterEqual(len(cc_by_entries), 1)
        for src in cc_by_entries:
            for field in ("title", "url", "license", "license_url", "modifications"):
                self.assertTrue(str(src.get(field) or "").strip(), f"Missing {field} in CC-BY-4.0 entry")

        for g_id, grammar in grammars.items():
            for beat_key in ("compact_beats", "full_beats"):
                beats = grammar.get(beat_key) or []
                self.assertGreaterEqual(len(beats), 1, f"{g_id}.{beat_key} must be non-empty")
                for beat in beats:
                    for nkey in ("narration_id", "narration_en"):
                        text = str(beat.get(nkey) or "")
                        self.assertEqual(text.strip(), "", f"Canned narration leaked in {g_id}.{beat_key}.{nkey}")
                    visual = str(beat.get("visual_action") or "")
                    loco = str(beat.get("locomotion") or "")
                    self.assertTrue(visual.strip(), f"Empty {g_id}.{beat_key}.visual_action")
                    self.assertTrue(loco.strip(), f"Empty {g_id}.{beat_key}.locomotion")
                    self.assertIsNone(_DIGIT_RE.search(visual + loco), f"Unexpected digit in {g_id}.{beat_key}")
                    joined = f"{visual} {loco}".lower()
                    self.assertNotIn("merapikan barang", joined)
                    self.assertNotIn("gather their gear", joined)

    def test_cinematography_playbook_contract(self) -> None:
        playbook = load_cinematography_playbook(assets_dir=_ASSETS_DIR)
        lighting_roles = playbook["lighting_roles"]
        self.assertEqual(lighting_roles["workflow"], "relight_lock_subject")

        setups = lighting_roles["setups"]
        self.assertEqual(len(setups), 34)
        for key, value in setups.items():
            self.assertIsInstance(value, str, f"lighting_roles.setups[{key!r}] must be plain str")
            self.assertTrue(value.strip())

        self.assertEqual(len(playbook["camera_functions"]), 17)
        self.assertEqual(len(playbook["prompt_motion_vocab"]), 6)
        self.assertEqual(playbook["statue_lock_turnaround"]["background"], "#FFFFFF")

        for setup_key in ("rembrandt", "volumetric"):
            fragment = resolve_playbook_fragment(lighting=setup_key, assets_dir=_ASSETS_DIR)
            self.assertIn(setup_key, fragment)
            self.assertNotIn("'", fragment)

    def test_process_planner_clauses_and_expansion_modes(self) -> None:
        clauses = split_story_clauses(_STORY_PROMPT_ID, "id")
        self.assertEqual(len(clauses), 4)
        joined = " ".join(clauses).lower()
        self.assertIn("dungeon", joined)
        self.assertIn("slime", joined)

        sparse_scenes = [
            _scene("S01", "Laras berdiri di dalam guild.", "standing inside guild hall, 9:16 framing", "push_in_subtle"),
            _scene("S02", "Dia bertarung dan menang melawan slime di dungeon.", "dungeon cavern slime encounter, 9:16 framing", "pan_right_editorial"),
        ]

        off_res = expand_process_beats(sparse_scenes, mode="off", language="id", assets_dir=_ASSETS_DIR)
        self.assertEqual(off_res["inserted_bridges"], 0)
        self.assertEqual(len(off_res["scenes"]), len(sparse_scenes))

        compact_res = expand_process_beats(sparse_scenes, mode="compact_process", language="id", assets_dir=_ASSETS_DIR)
        full_res = expand_process_beats(sparse_scenes, mode="full_process", language="id", assets_dir=_ASSETS_DIR)

        self.assertGreater(compact_res["inserted_bridges"], 0)
        self.assertGreater(full_res["inserted_bridges"], compact_res["inserted_bridges"])
        self.assertGreater(len(full_res["scenes"]), len(compact_res["scenes"]))

        wear_rank = {name: i for i, name in enumerate(STATE_WEAR_LEVELS)}
        for res in (compact_res, full_res):
            quote = res["quote"]
            self.assertEqual(quote["total_shots"], len(res["scenes"]))
            self.assertGreater(quote["total_waves"], 0)
            self.assertIn(quote["line_boil_risk"], ("low", "medium", "high"))
            self.assertEqual(quote["total_image_calls"], len(res["scenes"]) + 1)

            prev_wear_idx = -1
            headings = set()
            for sc in res["scenes"]:
                cam = sc["camera"]
                self.assertIsInstance(cam.get("start_state"), dict)
                self.assertIsInstance(cam.get("end_state"), dict)
                self.assertTrue(str(cam.get("action_delta") or "").strip())
                curr_wear_idx = wear_rank[cam["state_wear"]]
                self.assertGreaterEqual(curr_wear_idx, prev_wear_idx)
                prev_wear_idx = curr_wear_idx
                headings.add(cam["heading_dir"])
            self.assertEqual(headings, {"L->R"})

    def test_brief_compiler_off_full_and_spec_round_trip(self) -> None:
        ep_off = compile_from_prompt(
            _STORY_PROMPT_ID,
            episode_id="ep-story-off",
            target_duration_sec=20,
            process_mode="off",
            save=False,
        )
        ep_full = compile_from_prompt(
            _STORY_PROMPT_ID,
            episode_id="ep-story-full",
            target_duration_sec=20,
            process_mode="full_process",
            save=False,
        )
        validate_episode_schema(ep_off)
        validate_episode_schema(ep_full)
        self.assertEqual(len(ep_off["scenes"]), max(3, round(20 / 4.0)))
        self.assertGreater(len(ep_full["scenes"]), 4)
        full_corpus = " ".join(
            f"{sc['narration']} {sc['visual_prompt']}" for sc in ep_full["scenes"]
        ).lower()
        for keyword in ("guild", "dungeon", "gerbang", "slime"):
            self.assertIn(keyword, full_corpus)

        for sc in ep_full["scenes"]:
            cam = sc["camera"]
            for key in CAMERA_CONTINUITY_KEYS:
                self.assertIn(key, cam, f"Missing {key} in scene {sc['scene_id']} camera")

        lint_report = lint_episode(ep_full, assets_dir=_ASSETS_DIR)
        errors = [f for f in lint_report["findings"] if f["severity"] == "ERROR"]
        self.assertEqual(errors, [], f"Unexpected lint ERRORs: {errors}")

        # Guard against CameraSpec stripping continuity metadata during compile_from_spec
        custom_meta = {
            "process_phase": "travel_or_process",
            "transition_from_prev": "travel_bridge",
            "start_state": {"location": "guild_town", "posture": "standing_ready", "prop": "sword", "facing": "l->r"},
            "action_delta": "location:guild_town->dungeon_cave",
            "end_state": {"location": "dungeon_cave", "posture": "walking", "prop": "sword", "facing": "l->r"},
            "state_wear": "dusty",
            "heading_dir": "L->R",
            "screen_pos": "center",
            "spatial_anchor": {"head_top_pct": 14, "eyes_pct": 24, "subject_width_pct": 48},
            "cut_marker": "establishing_cut",
            "grammar_id": "journey_travel",
            "bridge_for": "S01->S02",
            "origin_scene_id": "S02",
            "location_id": "dungeon_cave",
            "zone": "corridor",
        }
        spec = {
            "title": "Uji Round Trip Kontinuitas",
            "topic": "alur transisi ruang",
            "language": "id",
            "aspect_ratio": "9:16",
            "style_preset": DEFAULT_STYLE_PRESET,
            "scenes": [
                _scene("S01", "Laras bersiap di aula guild.", "standing inside guild hall, 9:16 framing", "push_in_subtle", **custom_meta),
            ],
        }
        compiled_spec = compile_from_spec(spec, episode_id="ep-round-trip", save=False, assets_dir=_ASSETS_DIR)
        validate_episode_schema(compiled_spec)
        out_cam = compiled_spec["scenes"][0]["camera"]
        for key in CAMERA_CONTINUITY_KEYS:
            self.assertEqual(out_cam.get(key), custom_meta[key], f"Round-trip stripped/altered {key}")

    def test_prompt_compiler_waves_and_targeted_revision(self) -> None:
        ep = compile_from_prompt(
            _STORY_PROMPT_ID,
            episode_id="ep-wave-v2",
            target_duration_sec=20,
            process_mode="compact_process",
            save=False,
        )
        # Force one silent scene to verify mouth-closed lock appears only when narration is empty
        ep["scenes"][0]["narration"] = ""
        self.assertTrue(str(ep["scenes"][-1]["narration"] or "").strip())

        batches = compile_host_syscall_waves(
            ep,
            cel_preset="limited_anime",
            max_calls_per_wave=4,
            anchor_locked=False,
            assets_dir=_ASSETS_DIR,
            data_dir=Path.home() / ".muse7",
            include_negative_prompt=True,
        )
        self.assertGreater(len(batches), 0)

        silent_sid = ep["scenes"][0]["scene_id"]
        spoken_sid = ep["scenes"][-1]["scene_id"]
        saw_silent = False
        saw_spoken = False
        for batch in batches:
            self.assertLessEqual(len(batch.items), 4)
            for item in batch.items:
                self.assertTrue(item.depends_on is None or str(item.depends_on).startswith("S"))
                self.assertTrue(item.negative_prompt.strip())
                if item.role.startswith("cel_frame:"):
                    self.assertNotIn("wear=", item.prompt)
                    self.assertNotIn("heading=", item.prompt)
                    self.assertNotIn("state chain", item.prompt)
                    self.assertIn("begins ", item.prompt)
                    if item.target_id.startswith(f"{silent_sid}_F"):
                        self.assertIn("mouth closed, no lip-sync", item.prompt)
                        saw_silent = True
                    if item.target_id.startswith(f"{spoken_sid}_F"):
                        self.assertNotIn("mouth closed, no lip-sync", item.prompt)
                        saw_spoken = True
        self.assertTrue(saw_silent)
        self.assertTrue(saw_spoken)

        five_notes = [
            {"shot_id": "S01", "frame_index": 0, "fix_instruction": "adjust shoulder angle"},
            {"shot_id": "S01", "frame_index": 1, "fix_instruction": "raise staff higher"},
            {"shot_id": "S02", "frame_index": 0, "fix_instruction": "sharpen boot shadow"},
            {"shot_id": "S02", "frame_index": 1, "fix_instruction": "align eye direction"},
            {"shot_id": "S03", "frame_index": 0, "fix_instruction": "darken cloak rim"},
        ]
        rev_locked = build_targeted_revision_wave(ep, five_notes, anchor_locked=True, assets_dir=_ASSETS_DIR)
        self.assertEqual(rev_locked["included_count"], 4)
        self.assertEqual(rev_locked["overflow_count"], 1)
        self.assertLessEqual(len(rev_locked["batch"].items), 4)

        rev_unlocked = build_targeted_revision_wave(ep, five_notes, anchor_locked=False, assets_dir=_ASSETS_DIR)
        self.assertEqual(rev_unlocked["included_count"], 3)
        self.assertEqual(rev_unlocked["overflow_count"], 2)
        self.assertEqual(len(rev_unlocked["batch"].items), 4)
        self.assertEqual(rev_unlocked["batch"].items[0].target_id, "S00")

    def test_linter_cont_01_to_04_and_strict_mode(self) -> None:
        # CONT-01: cut_marker='time_skip' exempts abrupt location jump
        s_jump_no_cut = [
            _scene("S01", "Tokoh berdiskusi di guild.", "guild hall interior, 9:16 framing", "push_in_subtle"),
            _scene("S02", "Tokoh berdiri di dungeon.", "dark dungeon chamber, 9:16 framing", "pan_right_editorial"),
        ]
        r_jump_warn = lint_episode(_base_episode(s_jump_no_cut), assets_dir=_ASSETS_DIR)
        self.assertEqual(len([f for f in r_jump_warn["findings"] if f["rule_id"] == "CONT-01"]), 1)

        s_jump_cut = [
            _scene("S01", "Tokoh berdiskusi di guild.", "guild hall interior, 9:16 framing", "push_in_subtle"),
            _scene("S02", "Tokoh berdiri di dungeon.", "dark dungeon chamber, 9:16 framing", "pan_right_editorial", cut_marker="time_skip"),
        ]
        r_jump_cut = lint_episode(_base_episode(s_jump_cut), assets_dir=_ASSETS_DIR)
        self.assertEqual([f for f in r_jump_cut["findings"] if f["rule_id"] == "CONT-01"], [])

        # CONT-02: end_state vs start_state mismatch (location/posture/prop), ignored with cut_marker
        s_state_mismatch = [
            _scene(
                "S01",
                "Laras bersiap di aula.",
                "ready stance, 9:16 framing",
                "push_in_subtle",
                end_state={"location": "guild_town", "posture": "standing_ready", "prop": "sword"},
            ),
            _scene(
                "S02",
                "Laras bergerak di koridor.",
                "corridor frame, 9:16 framing",
                "pan_right_editorial",
                start_state={"location": "dungeon_cave", "posture": "seated", "prop": "staff"},
            ),
        ]
        r_c2 = lint_episode(_base_episode(s_state_mismatch), assets_dir=_ASSETS_DIR)
        c2_hits = [f for f in r_c2["findings"] if f["rule_id"] == "CONT-02"]
        self.assertEqual(len(c2_hits), 3)

        s_state_cut = [
            s_state_mismatch[0],
            dict(s_state_mismatch[1], camera=dict(s_state_mismatch[1]["camera"], cut_marker="hard_cut_wipe")),
        ]
        r_c2_cut = lint_episode(_base_episode(s_state_cut), assets_dir=_ASSETS_DIR)
        self.assertEqual([f for f in r_c2_cut["findings"] if f["rule_id"] == "CONT-02"], [])

        # CONT-03: heading_dir flip without pivot_turn; CONT-05: instant combat
        s_flip = [
            _scene("S01", "Laras melangkah maju di aula.", "side view, 9:16 framing", "push_in_subtle", heading_dir="L->R"),
            _scene("S02", "Laras berhenti di aula.", "side view, 9:16 framing", "pan_right_editorial", heading_dir="R->L"),
        ]
        r_flip = lint_episode(_base_episode(s_flip), assets_dir=_ASSETS_DIR)
        self.assertEqual(len([f for f in r_flip["findings"] if f["rule_id"] == "CONT-03"]), 1)

        s_flip_ok = [
            s_flip[0],
            dict(s_flip[1], camera=dict(s_flip[1]["camera"], cut_marker="pivot_turn")),
        ]
        r_flip_ok = lint_episode(_base_episode(s_flip_ok), assets_dir=_ASSETS_DIR)
        self.assertEqual([f for f in r_flip_ok["findings"] if f["rule_id"] == "CONT-03"], [])

        s_instant_win = [
            _scene("S01", "Laras melihat slime di aula.", "wide view, 9:16 framing", "push_in_subtle"),
            _scene("S02", "Laras bertarung dan langsung menang.", "quiet frame, 9:16 framing", "pan_right_editorial"),
        ]
        r_win = lint_episode(_base_episode(s_instant_win), assets_dir=_ASSETS_DIR)
        c5_win = [f for f in r_win["findings"] if f["rule_id"] == "CONT-05"]
        self.assertGreaterEqual(len(c5_win), 1)
        self.assertIn("Instant combat", c5_win[0]["message"])

        # Non-combat metaphorical phrases must NOT trigger CONT-05
        s_non_combat = [
            _scene("S01", "Arsitektur lama mulai kewalahan.", "system diagram, 9:16 framing", "push_in_subtle"),
            _scene("S02", "Server roboh namun strategi menang telak.", "clean metrics, 9:16 framing", "pan_right_editorial"),
        ]
        r_non = lint_episode(_base_episode(s_non_combat), assets_dir=_ASSETS_DIR)
        self.assertEqual([f for f in r_non["findings"] if f["rule_id"] == "CONT-05"], [])

        # CONT-04: silent state_wear regression vs flashback / repair cue
        s_wear_bad = [
            _scene("S01", "Laras beristirahat di aula.", "scuffed cloak, 9:16 framing", "push_in_subtle", state_wear="scuffed_damaged"),
            _scene("S02", "Laras melanjutkan langkah di aula.", "clean cloak, 9:16 framing", "pan_right_editorial", state_wear="clean"),
        ]
        r_w_bad = lint_episode(_base_episode(s_wear_bad), assets_dir=_ASSETS_DIR)
        self.assertEqual(len([f for f in r_w_bad["findings"] if f["rule_id"] == "CONT-04"]), 1)

        s_wear_flashback = [
            s_wear_bad[0],
            dict(s_wear_bad[1], camera=dict(s_wear_bad[1]["camera"], cut_marker="flashback")),
        ]
        self.assertEqual(
            [f for f in lint_episode(_base_episode(s_wear_flashback), assets_dir=_ASSETS_DIR)["findings"] if f["rule_id"] == "CONT-04"],
            [],
        )

        s_wear_repair = [
            s_wear_bad[0],
            _scene("S02", "Laras ganti baju lalu melangkah tenang.", "clean cloak, 9:16 framing", "pan_right_editorial", state_wear="clean"),
        ]
        self.assertEqual(
            [f for f in lint_episode(_base_episode(s_wear_repair), assets_dir=_ASSETS_DIR)["findings"] if f["rule_id"] == "CONT-04"],
            [],
        )

        # strict_continuity promotes CONT-01..04 to ERROR and fails lint
        r_strict = lint_episode(_base_episode(s_wear_bad), assets_dir=_ASSETS_DIR, strict_continuity=True)
        self.assertFalse(r_strict["passed"])
        strict_c4 = [f for f in r_strict["findings"] if f["rule_id"] == "CONT-04"]
        self.assertEqual(len(strict_c4), 1)
        self.assertEqual(strict_c4[0]["severity"], "ERROR")

    def test_cli_smoke_full_process_waves_revision_and_strict_lint(self) -> None:
        env = _muse_env()
        with tempfile.TemporaryDirectory(dir=env["TMPDIR"]) as td:
            ep_path = Path(td) / "full_process_ep.json"

            brief_proc = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "cli.muse7_ctl",
                    "studio",
                    "brief",
                    "--prompt",
                    _STORY_PROMPT_ID,
                    "--process-mode",
                    "full_process",
                    "--json",
                ],
                capture_output=True,
                text=True,
                env=env,
                check=False,
            )
            self.assertEqual(brief_proc.returncode, 0, brief_proc.stderr)
            brief_payload = json.loads(brief_proc.stdout)
            self.assertTrue(brief_payload["ok"])
            ep_data = brief_payload["details"]["episode"]
            validate_episode_schema(ep_data)
            for sc in ep_data["scenes"]:
                cam = sc["camera"]
                self.assertIn("process_phase", cam)
                self.assertIn("start_state", cam)
                self.assertIn("end_state", cam)
            ep_path.write_text(json.dumps(ep_data), encoding="utf-8")

            waves_proc = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "cli.muse7_ctl",
                    "studio",
                    "cel-waves",
                    "--episode",
                    str(ep_path),
                    "--cel-preset",
                    "limited_anime",
                    "--json",
                ],
                capture_output=True,
                text=True,
                env=env,
                check=False,
            )
            self.assertEqual(waves_proc.returncode, 0, waves_proc.stderr)
            waves_payload = json.loads(waves_proc.stdout)
            self.assertTrue(waves_payload["ok"])
            waves_details = waves_payload["details"]
            self.assertIn("line_boil_risk", waves_details)
            for batch in waves_details["waves"]:
                self.assertLessEqual(len(batch["items"]), 4)

            rev_proc = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "cli.muse7_ctl",
                    "studio",
                    "cel-waves",
                    "--episode",
                    str(ep_path),
                    "--revise-notes-json",
                    '[{"shot_id":"S02","frame_index":1,"fix_instruction":"raise staff higher"}]',
                    "--json",
                ],
                capture_output=True,
                text=True,
                env=env,
                check=False,
            )
            self.assertEqual(rev_proc.returncode, 0, rev_proc.stderr)
            rev_payload = json.loads(rev_proc.stdout)
            self.assertTrue(rev_payload["ok"])
            rev_details = rev_payload["details"]
            self.assertEqual(rev_details["included_count"], 1)
            for batch in rev_details["waves"]:
                self.assertLessEqual(len(batch["items"]), 4)

            bad_rev_proc = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "cli.muse7_ctl",
                    "studio",
                    "cel-waves",
                    "--episode",
                    str(ep_path),
                    "--revise-notes-json",
                    "bad-json",
                    "--json",
                ],
                capture_output=True,
                text=True,
                env=env,
                check=False,
            )
            self.assertEqual(bad_rev_proc.returncode, int(ExitCode.CLI_OR_THROTTLE))
            bad_rev_payload = json.loads(bad_rev_proc.stdout)
            self.assertFalse(bad_rev_payload["ok"])

            ep_id = str(brief_payload["details"]["episode_id"])
            lint_proc = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "cli.muse7_ctl",
                    "studio",
                    "lint",
                    ep_id,
                    "--strict-continuity",
                    "--json",
                ],
                capture_output=True,
                text=True,
                env=env,
                check=False,
            )
            self.assertIn(lint_proc.returncode, (0, 1))
            lint_payload = json.loads(lint_proc.stdout)
            self.assertIn("ok", lint_payload)
            self.assertIn("status", lint_payload)
            self.assertIn("details", lint_payload)


if __name__ == "__main__":
    unittest.main()
