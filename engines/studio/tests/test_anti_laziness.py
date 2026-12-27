"""Mandatory ultrathink policy, route execution_policy, and LAZY-01..03 fail-closed gates."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core.config import Muse7Config, load_config
from registry.skill_router import SkillRouter
from studio.brief_compiler import compile_from_prompt
from studio.contracts import AssetMode
from studio.critic import evaluate_critic
from studio.linter import lint_episode, scan_anti_laziness


def _clean_episode() -> dict:
    return {
        "episode_id": "lazy_clean",
        "title": "Cgroup swap pressure on a small Linux VM",
        "topic": "virtio balloon memory reclaim",
        "language": "en",
        "aspect_ratio": "9:16",
        "style_preset": "cyber-forensics",
        "asset_mode": "hybrid_ai",
        "audio_mode": "lavfi_ambient",
        "brief_6slot": {
            "hook_tension": "A quiet balloon driver can stall the whole VM.",
            "audience_stakes": "Builds freeze when reclaim starts without warning.",
            "core_twist": "The guest looks idle while the host pulls pages back.",
            "proof_evidence": "MemAvailable drops before swap writes appear.",
            "payoff_loop": "Watch MemAvailable before the next compile.",
            "style_preset": "cyber-forensics",
            "ai_disclosure": "stylized_exempt",
        },
        "scenes": [
            {
                "scene_id": "S01",
                "duration_sec": 3.0,
                "narration": "Watch the balloon driver pull pages without a warning.",
                "visual_prompt": "Close guest terminal beside a falling MemAvailable gauge, cyan rim light, 9:16 framing",
                "card_headline": "Silent reclaim",
                "card_subtext": "Watch MemAvailable",
                "camera": {
                    "motion": "push_in_subtle",
                    "zoom_start": 1.0,
                    "zoom_end": 1.08,
                    "pan_x_start": 0.0,
                    "pan_x_end": 0.0,
                    "pan_y_start": 0.0,
                    "pan_y_end": 0.0,
                    "roll_deg": 0.0,
                },
                "captions": [],
            },
            {
                "scene_id": "S02",
                "duration_sec": 4.0,
                "narration": "Swap writes start after the host takes those pages.",
                "visual_prompt": "Amber swap queue climbing on a second monitor while the compile stalls, 9:16 framing",
                "card_headline": "Swap starts",
                "card_subtext": "Queue climbs",
                "camera": {
                    "motion": "pull_out_reveal",
                    "zoom_start": 1.08,
                    "zoom_end": 1.0,
                    "pan_x_start": 0.0,
                    "pan_x_end": 0.0,
                    "pan_y_start": 0.0,
                    "pan_y_end": 0.0,
                    "roll_deg": 0.0,
                },
                "captions": [],
            },
        ],
    }


class TestExecutionPolicyDefaults(unittest.TestCase):
    def test_repo_autonomy_and_config_force_ultrathink(self) -> None:
        cfg = Muse7Config(home_override=REPO_ROOT)
        policy = cfg.get_execution_policy()
        self.assertEqual(policy["thinking_mode"], "ultrathink_persistent")
        self.assertTrue(policy["mandatory_ultrathink"])
        self.assertFalse(policy["allow_lazy_shortcuts"])
        self.assertFalse(policy["allow_shortcuts"])
        self.assertTrue(policy["anti_laziness"])
        self.assertTrue(policy["require_full_verification_before_done"])
        self.assertGreaterEqual(int(policy["max_persistence_passes"]), 1)
        self.assertEqual(policy["required_gates"], ["plan", "lint", "critic", "verify"])
        raw = (REPO_ROOT / "autonomy.yaml").read_text(encoding="utf-8")
        self.assertIn("ultrathink_persistent", raw)
        self.assertIn("allow_lazy_shortcuts: false", raw)

    def test_omitted_execution_policy_stays_on(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / "autonomy.yaml").write_text(
                "autonomy:\n  auto_approve_safe_read: true\n",
                encoding="utf-8",
            )
            cfg = Muse7Config(home_override=home)
            policy = cfg.get_execution_policy()
            self.assertEqual(policy["thinking_mode"], "ultrathink_persistent")
            self.assertFalse(policy["allow_lazy_shortcuts"])
            self.assertTrue(policy["mandatory_ultrathink"])
            self.assertEqual(policy["max_persistence_passes"], 3)

    def test_yaml_cannot_disable_mandatory_gates(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / "autonomy.yaml").write_text(
                "execution_policy:\n"
                "  thinking_mode: fast\n"
                "  mandatory_ultrathink: false\n"
                "  allow_lazy_shortcuts: true\n"
                "  require_full_verification_before_done: false\n"
                "  max_persistence_passes: 2\n",
                encoding="utf-8",
            )
            policy = Muse7Config(home_override=home).get_execution_policy()
            self.assertEqual(policy["thinking_mode"], "ultrathink_persistent")
            self.assertTrue(policy["mandatory_ultrathink"])
            self.assertFalse(policy["allow_lazy_shortcuts"])
            self.assertTrue(policy["require_full_verification_before_done"])
            self.assertEqual(policy["max_persistence_passes"], 2)


class TestRouteExecutionPolicy(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "muse7.db"
        self.router = SkillRouter(self.db_path, REPO_ROOT / "registry" / "synonyms_id_en.json")
        self.router.build_index(
            custom_skills_dir=REPO_ROOT / "custom-skills",
            catalog_path=REPO_ROOT / "registry" / "skill_catalog.json",
        )

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_route_list_compat_and_policy_envelope(self) -> None:
        results = self.router.route("studio brief HOST_SYSCALL_BATCH S00 shorts mp4", top_k=3)
        self.assertIsInstance(results, list)
        self.assertGreater(len(results), 0)
        payload = self.router.route_with_policy("studio brief HOST_SYSCALL_BATCH S00 shorts mp4", top_k=3)
        policy = payload["execution_policy"]
        self.assertEqual(policy["thinking_mode"], "ultrathink_persistent")
        self.assertFalse(policy["allow_shortcuts"])
        self.assertTrue(policy["anti_laziness"])
        self.assertEqual(policy["required_gates"], ["plan", "lint", "critic", "verify"])
        self.assertIn("FactGate", policy["persistence_directive"])
        self.assertEqual(payload["results"], results)

    def test_cli_route_always_emits_execution_policy(self) -> None:
        env = os.environ.copy()
        env["MUSE7_HOME"] = str(REPO_ROOT)
        env["MUSE7_DATA_DIR"] = str(Path(self.tmp.name) / "data")
        Path(env["MUSE7_DATA_DIR"]).mkdir(parents=True, exist_ok=True)
        proc = subprocess.run(
            [sys.executable, str(REPO_ROOT / "cli" / "muse7_ctl.py"), "route", "shorts mp4", "--json"],
            cwd=str(REPO_ROOT),
            env=env,
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertIn("execution_policy", data)
        self.assertEqual(data["execution_policy"]["thinking_mode"], "ultrathink_persistent")
        self.assertFalse(data["execution_policy"]["allow_shortcuts"])
        self.assertTrue(data["execution_policy"]["anti_laziness"])
        self.assertIsInstance(data["results"], list)


class TestAntiLazinessLintAndCritic(unittest.TestCase):
    def test_clean_episode_passes_lazy_gates(self) -> None:
        ep = _clean_episode()
        report = lint_episode(ep, process_mode="compact_process")
        lazy = [f for f in report["findings"] if str(f["rule_id"]).startswith("LAZY-")]
        self.assertEqual(lazy, [])
        critic = evaluate_critic(ep, objective="saves", strict=True, learned_rules=[])
        self.assertFalse(any(f["rule_id"] == "CRITIC-07" for f in critic["findings"]))

    def test_compiled_prompt_episode_stays_clean(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ep = compile_from_prompt(
                "How Linux memory cgroup limits stop swap thrashing",
                episode_id="lazy_compiled",
                style_preset="cyber-forensics",
                asset_mode=AssetMode.HYBRID_AI,
                studio_dir=Path(tmp),
                save=False,
            )
        self.assertTrue(ep["qa_summary"]["passed"], ep["qa_summary"])
        self.assertFalse(any(str(f["rule_id"]).startswith("LAZY-") for f in ep["qa_summary"]["findings"]))

    def test_placeholder_stubs_fail_closed(self) -> None:
        ep = _clean_episode()
        ep["scenes"][0]["narration"] = "TODO finish this hook later."
        ep["scenes"][1]["visual_prompt"] = "placeholder shot TBD [insert lighting]"
        ep["scenes"][1]["card_headline"] = "lorem ipsum"
        report = lint_episode(ep)
        lazy01 = [f for f in report["findings"] if f["rule_id"] == "LAZY-01"]
        self.assertGreaterEqual(len(lazy01), 3)
        self.assertTrue(all(f["severity"] == "ERROR" for f in lazy01))
        self.assertFalse(report["passed"])

    def test_duplicate_visual_prompts_fail_closed(self) -> None:
        ep = _clean_episode()
        ep["scenes"][1]["visual_prompt"] = ep["scenes"][0]["visual_prompt"]
        report = lint_episode(ep)
        self.assertTrue(any(f["rule_id"] == "LAZY-02" and f["severity"] == "ERROR" for f in report["findings"]))
        self.assertFalse(report["passed"])

        near = _clean_episode()
        near["scenes"][1]["visual_prompt"] = near["scenes"][0]["visual_prompt"] + "."
        near_report = lint_episode(near)
        self.assertTrue(any(f["rule_id"] == "LAZY-02" for f in near_report["findings"]))

    def test_shallow_visual_prompt_fails_when_process_mode_on(self) -> None:
        ep = _clean_episode()
        ep["scenes"][0]["visual_prompt"] = "wide view"
        closed = lint_episode(ep, process_mode="compact_process")
        self.assertTrue(any(f["rule_id"] == "LAZY-03" and f["severity"] == "ERROR" for f in closed["findings"]))
        self.assertFalse(closed["passed"])

        off = lint_episode(ep, process_mode="off")
        self.assertFalse(any(f["rule_id"] == "LAZY-03" for f in off["findings"]))

    def test_critic_flags_lazy_incomplete_execution(self) -> None:
        ep = _clean_episode()
        ep["scenes"][0]["narration"] = "TBD hook ..."
        loose = evaluate_critic(ep, objective="saves", strict=False, learned_rules=[])
        self.assertTrue(any(f["rule_id"] == "CRITIC-07" and f["severity"] == "WARN" for f in loose["findings"]))
        strict = evaluate_critic(ep, objective="saves", strict=True, learned_rules=[])
        self.assertTrue(any(f["rule_id"] == "CRITIC-07" and f["severity"] == "ERROR" for f in strict["findings"]))
        self.assertFalse(strict["passed"])
        self.assertTrue(scan_anti_laziness(ep))


class TestByteBudgetCompliance(unittest.TestCase):
    def test_agent_skill_and_autonomy_budgets(self) -> None:
        agents_b = (REPO_ROOT / "AGENTS.md").stat().st_size
        identity_b = (REPO_ROOT / "IDENTITY.md").stat().st_size
        autonomy_b = (REPO_ROOT / "autonomy.yaml").stat().st_size
        self.assertLessEqual(agents_b, 1600)
        self.assertLessEqual(autonomy_b, 1450)
        self.assertLess(agents_b + identity_b + autonomy_b, 4096)
        skill = REPO_ROOT / "custom-skills" / "muse7-video-agency" / "SKILL.md"
        self.assertLess(skill.stat().st_size, 6144)
        agents = (REPO_ROOT / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("ultrathink", agents.lower())
        self.assertIn("LAZY-01", agents)
        skill_text = skill.read_text(encoding="utf-8")
        self.assertIn("Persistent Ultrathink", skill_text)
        self.assertIn("FactGate", skill_text)


if __name__ == "__main__":
    unittest.main()
