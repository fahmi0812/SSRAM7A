"""Regression tests for filmic continuity, playbook wiring, video anchors, and CONT-01..07."""
import json
import tempfile
import unittest
from pathlib import Path
from typing import Any, Dict, List

from studio.brief_compiler import compile_from_prompt, compile_from_spec
from studio.frame_sequence import build_cel_shot_waves, resample_motion_progress_frames
from studio.linter import lint_episode
from studio.presets import DEFAULT_STYLE_PRESET, load_cinematography_playbook
from studio.process_planner import ALL_GRAMMAR_IDS, expand_process_beats, load_process_grammars
from studio.prompt_compiler import (
    compile_single_clip_prompt,
    export_video_anchors,
    format_natural_continuity,
    select_lighting_setup,
)

_REPO_ROOT = Path(__file__).resolve().parent.parent
_ASSETS_DIR = _REPO_ROOT / "assets"
_DEBUG_TOKENS = ("wear=", "heading=", "state chain")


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


def _scene(scene_id: str, narration: str, visual: str, motion: str, **cam_extra: Any) -> Dict[str, Any]:
    return {
        "scene_id": scene_id,
        "duration_sec": 3.0,
        "narration": narration,
        "visual_prompt": visual,
        "visual_source": "host_image",
        "card_headline": scene_id,
        "card_subtext": narration[:40],
        "camera": _cam(motion, **cam_extra),
        "captions": [],
        "target_frames": 0,
    }


def _episode(scenes: List[Dict[str, Any]], topic: str = "uji gerak film") -> Dict[str, Any]:
    return {
        "schema_version": "3.1",
        "episode_id": "ep-filmic-motion",
        "title": "Uji Gerak Film",
        "topic": topic,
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
            "hook_tension": "Gerak harus kontinu.",
            "audience_stakes": "Teleport merusak cerita.",
            "core_twist": "Proses fisik menjaga ruang.",
            "proof_evidence": "Lint CONT dan prompt timeline.",
            "payoff_loop": "Setiap transisi punya langkah.",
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


class TestFilmicMotionPipeline(unittest.TestCase):
    def test_playbook_presets_compile_into_prompts(self) -> None:
        playbook = load_cinematography_playbook(assets_dir=_ASSETS_DIR)
        self.assertEqual(len(playbook["lighting_roles"]["setups"]), 34)
        self.assertGreaterEqual(len(playbook["camera_functions"]), 15)
        ep = compile_from_prompt(
            "Demo produk di meja kerja",
            episode_id="ep-playbook-compile",
            target_duration_sec=12,
            lighting="golden_hour",
            save=False,
        )
        clip = compile_single_clip_prompt(ep, lighting="golden_hour", assets_dir=_ASSETS_DIR)
        block_3 = clip["blocks"]["3_lighting"].lower()
        self.assertIn("golden_hour", block_3)
        self.assertTrue(any(key in block_3 for key in playbook["lighting_roles"]["setups"]))
        picked = select_lighting_setup(
            scene=_scene("S01", "Tokoh di dungeon.", "dark dungeon volumetric dust", "push_in_subtle"),
            assets_dir=_ASSETS_DIR,
        )
        self.assertEqual(picked["id"], "volumetric")
        override = select_lighting_setup(override="rembrandt", assets_dir=_ASSETS_DIR)
        self.assertEqual(override["id"], "rembrandt")
        self.assertIn("[Camera]", clip["blocks"]["5_timeline"])
        self.assertIn("[Physical Locomotion / Action Delta]", clip["blocks"]["5_timeline"])
        self.assertIn("[Secondary Physics & Eye Arc]", clip["blocks"]["5_timeline"])
        self.assertIn("[Audio/Foley]", clip["blocks"]["5_timeline"])
        self.assertIn("teleport", clip["blocks"]["7_negatives"].lower())

    def test_zero_debug_tokens_in_visual_prompts(self) -> None:
        ep = compile_from_prompt(
            "Laras keluar guild, menelusuri jalan ke dungeon, masuk gerbang, lalu bertarung melawan slime",
            episode_id="ep-no-debug",
            target_duration_sec=20,
            process_mode="full_process",
            save=False,
        )
        clip = compile_single_clip_prompt(ep, assets_dir=_ASSETS_DIR)
        corpus = clip["prompt_text"] + json.dumps(clip["blocks"])
        for token in _DEBUG_TOKENS:
            self.assertNotIn(token, corpus)
        prose = format_natural_continuity(ep["scenes"][0])
        for token in _DEBUG_TOKENS:
            self.assertNotIn(token, prose)
        with tempfile.TemporaryDirectory(dir=str(Path.home() / ".muse7" / "tmp")) as td:
            out = export_video_anchors(ep, Path(td), assets_dir=_ASSETS_DIR)
            payload = json.loads(out.read_text(encoding="utf-8"))
            blob = json.dumps(payload)
            for token in _DEBUG_TOKENS:
                self.assertNotIn(token, blob)

    def test_all_eight_grammars_expand_without_canned_narration(self) -> None:
        data = load_process_grammars(assets_dir=_ASSETS_DIR)
        self.assertEqual(set(data["grammars"]), set(ALL_GRAMMAR_IDS))
        probes = {
            "leave_room": [
                _scene("S01", "Laras di dalam guild.", "inside guild hall", "push_in_subtle"),
                _scene("S02", "Laras keluar menuju jalan.", "leaving guild toward street", "lateral_dolly"),
            ],
            "enter_room": [
                _scene("S01", "Laras di koridor.", "stone corridor", "lateral_dolly"),
                _scene("S02", "Laras masuk dungeon.", "enter dungeon cave", "front_tracking"),
            ],
            "journey_travel": [
                _scene("S01", "Laras di pasar.", "street market stall", "push_in_subtle"),
                _scene("S02", "Laras menuju hutan.", "forest path approach", "lateral_dolly"),
            ],
            "battle_exchange": [
                _scene("S01", "Laras melihat slime.", "sees slime in dungeon", "push_in_subtle"),
                _scene("S02", "Laras bertarung melawan slime.", "battle slime dungeon", "slow_orbit"),
            ],
            "chase_pursuit": [
                _scene("S01", "Musuh muncul.", "enemy appears", "push_in_subtle"),
                _scene("S02", "Laras kabur dikejar musuh.", "flee from enemy", "front_tracking"),
            ],
            "craft_or_transform": [
                _scene("S01", "Bahan di meja.", "raw parts on bench", "topdown_lock_off"),
                _scene("S02", "Laras merakit alat.", "craft tool on bench", "push_in_subtle"),
            ],
            "dialogue_walk_talk": [
                _scene("S01", "Dua tokoh diam.", "two speakers stand", "push_in_subtle"),
                _scene("S02", "Mereka bicara sambil berjalan.", "walk and talk down hall", "front_tracking"),
            ],
            "outfit_or_scene_wipe": [
                _scene("S01", "Laras di kamar.", "bedroom interior", "push_in_subtle"),
                _scene("S02", "Laras ganti kostum.", "outfit change wipe", "lateral_dolly"),
            ],
        }
        bans = [b.lower() for b in data.get("canned_narration_bans") or []]
        for grammar_id, scenes in probes.items():
            res = expand_process_beats(scenes, mode="full_process", language="id", assets_dir=_ASSETS_DIR)
            self.assertGreaterEqual(res["inserted_bridges"], 1, grammar_id)
            corpus = " ".join(f"{sc.get('narration') or ''} {sc.get('visual_prompt') or ''}" for sc in res["scenes"]).lower()
            for ban in bans:
                self.assertNotIn(ban, corpus, f"{grammar_id} leaked {ban}")
            self.assertTrue(any(str((sc.get("camera") or {}).get("grammar_id") or "") == grammar_id for sc in res["scenes"]), grammar_id)

    def test_video_anchors_emit_first_last_and_motion_prompts(self) -> None:
        spec = {
            "title": "Anchor Gerak",
            "topic": "Laras keluar guild lalu masuk dungeon",
            "language": "id",
            "aspect_ratio": "9:16",
            "style_preset": DEFAULT_STYLE_PRESET,
            "process_mode": "full_process",
            "scenes": [
                _scene("S01", "Laras di guild.", "standing inside guild hall", "push_in_subtle"),
                _scene("S02", "Laras masuk dungeon.", "enter dungeon cave", "front_tracking"),
            ],
        }
        ep = compile_from_spec(spec, episode_id="ep-video-anchors", save=False, process_mode="full_process")
        with tempfile.TemporaryDirectory(dir=str(Path.home() / ".muse7" / "tmp")) as td:
            out = export_video_anchors(ep, Path(td), assets_dir=_ASSETS_DIR, realism_profile="cinematic_film")
            payload = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(payload["format"], "video_anchors")
        self.assertGreaterEqual(len(payload["scenes"]), 2)
        travel_seen = False
        for item in payload["scenes"]:
            self.assertTrue(item["first_frame_prompt"].strip())
            self.assertTrue(item["last_frame_prompt"].strip())
            self.assertTrue(item["motion_video_prompt"].strip())
            self.assertIn("Continuous real-time motion", item["motion_video_prompt"])
            if "parallax" in item["motion_video_prompt"] or "move through space" in item["motion_video_prompt"]:
                travel_seen = True
        self.assertTrue(travel_seen)

    def test_cel_frames_chain_and_unlock_travel_bridge(self) -> None:
        scenes = [
            _scene("S01", "Laras berdiri.", "ready stance", "push_in_subtle", process_phase="setup"),
            _scene(
                "S02",
                "",
                "walk the corridor",
                "lateral_dolly",
                process_phase="travel_or_process",
                transition_from_prev="travel_bridge",
            ),
        ]
        plan = build_cel_shot_waves(scenes, cel_preset="limited_anime")
        items = [item for wave in plan["waves"] for item in wave]
        self.assertEqual(items[0]["shot_id"], "S00")
        frames = [item for item in items if item["shot_id"] != "S00"]
        self.assertEqual(frames[0]["depends_on"], "S00")
        self.assertEqual(frames[1]["depends_on"], frames[0]["target_id"])
        travel_prompts = [item["prompt"] for item in frames if item["shot_id"] == "S02"]
        self.assertTrue(travel_prompts)
        self.assertTrue(all("unlock camera and background" in p for p in travel_prompts))
        locked_prompts = [item["prompt"] for item in frames if item["shot_id"] == "S01"]
        self.assertTrue(all("unlock camera and background" not in p for p in locked_prompts))

    def test_resample_motion_progress_keeps_ends(self) -> None:
        tmp_root = Path.home() / ".muse7" / "tmp"
        tmp_root.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=str(tmp_root)) as td:
            paths = []
            for idx in range(6):
                path = Path(td) / f"f{idx}.bin"
                path.write_bytes(bytes([idx]) * 32)
                paths.append(path)
            picked = resample_motion_progress_frames(paths, 3)
            self.assertEqual(picked[0], paths[0])
            self.assertEqual(picked[-1], paths[-1])
            self.assertEqual(len(picked), 3)

    def test_cont_rules_fail_closed_on_process_mode(self) -> None:
        jump = [
            _scene("S01", "Tokoh berdiskusi di guild.", "guild hall interior", "push_in_subtle"),
            _scene("S02", "Tokoh berdiri di dungeon.", "dark dungeon chamber", "pan_right_editorial"),
        ]
        warn = lint_episode(_episode(jump), assets_dir=_ASSETS_DIR)
        self.assertEqual([f["severity"] for f in warn["findings"] if f["rule_id"] == "CONT-01"], ["WARN"])
        closed = lint_episode(_episode(jump), assets_dir=_ASSETS_DIR, process_mode="compact_process")
        self.assertFalse(closed["passed"])
        self.assertEqual([f["severity"] for f in closed["findings"] if f["rule_id"] == "CONT-01"], ["ERROR"])

        combat = [
            _scene("S01", "Laras melihat slime.", "wide view", "push_in_subtle"),
            _scene("S02", "Laras bertarung dan langsung menang.", "quiet frame", "pan_right_editorial"),
        ]
        combat_closed = lint_episode(_episode(combat), assets_dir=_ASSETS_DIR, process_mode="full_process")
        self.assertTrue(any(f["rule_id"] == "CONT-05" and f["severity"] == "ERROR" for f in combat_closed["findings"]))

        static_action = [
            _scene("S01", "Tokoh berdiri diam.", "standing still in arena", "static_lock_off", process_phase="action"),
            _scene("S02", "Tokoh tetap berdiri.", "motionless stance", "static_lock_off", process_phase="action"),
            _scene("S03", "Tokoh diam lagi.", "static stand", "static_lock_off", process_phase="action"),
            _scene("S04", "Tokoh selesai.", "settle", "push_in_subtle", process_phase="reaction"),
        ]
        static_report = lint_episode(_episode(static_action), assets_dir=_ASSETS_DIR, strict_continuity=True)
        self.assertTrue(any(f["rule_id"] == "CONT-06" for f in static_report["findings"]))

        canned = [
            _scene("S01", "Dia merapikan barang dan menarik napas.", "ready room", "push_in_subtle"),
        ]
        canned_report = lint_episode(_episode(canned), assets_dir=_ASSETS_DIR, strict_continuity=True)
        self.assertTrue(any(f["rule_id"] == "CONT-07" and f["severity"] == "ERROR" for f in canned_report["findings"]))

        mismatch = [
            _scene(
                "S01",
                "Laras bersiap.",
                "ready stance",
                "push_in_subtle",
                end_state={"location": "guild_town", "posture": "standing_ready", "prop": "sword"},
            ),
            _scene(
                "S02",
                "Laras bergerak.",
                "corridor frame",
                "lateral_dolly",
                start_state={"location": "dungeon_cave", "posture": "seated", "prop": "staff"},
            ),
        ]
        mismatch_closed = lint_episode(_episode(mismatch), assets_dir=_ASSETS_DIR, process_mode="compact_process")
        self.assertTrue(any(f["rule_id"] == "CONT-02" and f["severity"] == "ERROR" for f in mismatch_closed["findings"]))


if __name__ == "__main__":
    unittest.main()
