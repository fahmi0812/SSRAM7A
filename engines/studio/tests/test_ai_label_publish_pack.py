"""Publish packs disclose AI generation for stylized and realistic tiers."""

import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from studio.delivery import compile_publish_pack  # noqa: E402
from studio.linter import lint_publish_pack  # noqa: E402


def _episode(language: str, disclosure: str) -> dict:
    if language == "en":
        title, topic = "System Notes", "systems"
        hook, payoff = "A short clear hook", "A short clear payoff"
    else:
        title, topic = "Catatan Sistem", "sistem"
        hook, payoff = "Hook singkat yang jelas", "Payoff singkat yang jelas"
    return {
        "episode_id": "ep-ai-label",
        "title": title,
        "topic": topic,
        "language": language,
        "aspect_ratio": "9:16",
        "target_duration_sec": 24,
        "brief_6slot": {
            "hook_tension": hook,
            "payoff_loop": payoff,
            "ai_disclosure": disclosure,
        },
    }


class AILabelPublishPackTests(unittest.TestCase):
    def test_stylized_exempt_pack_contains_bilingual_ai_line(self) -> None:
        for language in ("id", "en"):
            pack = compile_publish_pack(_episode(language, "stylized_exempt"))
            self.assertIn("AI-generated", pack)
            self.assertIn("dibuat dengan AI", pack)
            self.assertIn("Toggle the platform AI label", pack)
            self.assertIn("Aktifkan label AI", pack)
            findings = lint_publish_pack(pack, language=language, ai_disclosure="stylized_exempt")
            self.assertFalse(any(f["rule_id"] == "QA-14" for f in findings), findings)

    def test_stylized_pack_without_ai_line_fails_qa14(self) -> None:
        findings = lint_publish_pack(
            "# Paket\n\n- Status Pengungkapan (`ai_disclosure`): `stylized_exempt`\n",
            language="id",
            ai_disclosure="stylized_exempt",
        )
        self.assertTrue(any(f["rule_id"] == "QA-14" for f in findings))


if __name__ == "__main__":
    unittest.main()
