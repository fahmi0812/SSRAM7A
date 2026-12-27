#!/usr/bin/env python3
"""Offline unit tests for workers/google-video/generate.py."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "generate.py"


def run(args, env=None):
    merged = os.environ.copy()
    data = tempfile.mkdtemp(prefix="ssram-google-video-")
    merged["SSRAM_DATA_DIR"] = data
    merged["TMPDIR"] = str(Path(data) / "tmp")
    Path(merged["TMPDIR"]).mkdir(parents=True, exist_ok=True)
    if env:
        merged.update(env)
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        cwd=str(ROOT),
        env=merged,
        capture_output=True,
        text=True,
        check=False,
    )
    payload = {}
    raw = (proc.stdout or "").strip()
    if raw:
        payload = json.loads(raw)
    return proc.returncode, payload, proc.stderr


class GoogleVideoWorkerTests(unittest.TestCase):
    def test_health_ok_without_sdk_or_key(self):
        code, payload, err = run(["--health"], env={"GEMINI_API_KEY": "", "GOOGLE_API_KEY": ""})
        self.assertEqual(code, 0, err)
        self.assertTrue(payload.get("ok"))
        self.assertIn(payload.get("status"), ("ok", "optional_missing_sdk"))

    def test_dry_run_google_omni(self):
        code, payload, err = run([
            "--dry-run", "--provider", "google-omni",
            "--prompt", "slow push-in on a ceramic cup, morning window light",
            "--duration", "8", "--resolution", "360p", "--aspect-ratio", "9:16",
            "--project", "/tmp-not-used/project",
        ])
        self.assertEqual(code, 0, err + str(payload))
        self.assertTrue(payload["ok"])
        self.assertTrue(payload["dry_run"])
        self.assertFalse(payload["network"])
        self.assertEqual(payload["model"], "gemini-omni-1.2-flash")
        self.assertEqual(payload["cost_class"], "Kredit API")
        self.assertEqual(payload["api"], "gemini-developer")
        self.assertAlmostEqual(payload["estimated_cost_usd"], 0.184, places=3)
        self.assertTrue(str(payload["clips_path"]).endswith("clips/google-video.mp4"))
        self.assertEqual(payload["request"]["model"], "gemini-omni-1.2-flash")

    def test_dry_run_google_veo(self):
        code, payload, err = run([
            "--dry-run", "--provider", "google-veo", "--lite",
            "--prompt", "cinematic product orbit, one camera move",
            "--duration", "8", "--resolution", "720p", "--aspect-ratio", "16:9",
            "--first-frame", "first.png", "--last-frame", "last.png",
        ])
        self.assertEqual(code, 0, err + str(payload))
        self.assertEqual(payload["model"], "veo-3.1-lite-generate-001")
        self.assertEqual(payload["api"], "vertex-ai")
        self.assertEqual(payload["request"]["config"]["last_frame"], "last.png")
        self.assertEqual(payload["first_frame"], "first.png")
        self.assertGreater(payload["estimated_cost_usd"], 0)

    def test_dry_run_google_flow_free(self):
        code, payload, err = run([
            "--dry-run", "--provider", "google-flow-free", "--project", "./spot",
        ])
        self.assertEqual(code, 0, err + str(payload))
        self.assertEqual(payload["cost_class"], "Gratis Kuota Harian/Promo")
        self.assertEqual(payload["estimated_cost_usd"], 0.0)
        self.assertEqual(payload["api"], "import-local")

    def test_dead_endpoint_guardrail(self):
        for model in (
            "veo-3.1-generate-preview",
            "veo-2.0-generate-001",
            "veo-3.0-generate-001",
            "veo-3.1-fast-generate-preview",
        ):
            code, payload, err = run([
                "--dry-run", "--provider", "google-omni",
                "--model", model, "--prompt", "should fail",
            ])
            self.assertEqual(code, 2, f"{model}: {payload} {err}")
            self.assertFalse(payload.get("ok", True))
            msg = payload.get("error", "")
            self.assertIn("dead endpoint", msg)
            self.assertIn("gemini-omni-1.2-flash", msg)
            self.assertIn("google-veo", msg)

    def test_invalid_provider(self):
        code, payload, err = run(["--dry-run", "--provider", "sora", "--prompt", "x"])
        self.assertEqual(code, 2, err)
        self.assertIn("google-omni", payload.get("error", ""))

    def test_omni_edit_prompt_dry_run(self):
        code, payload, err = run([
            "--dry-run", "--provider", "google-omni",
            "--prompt", "base clip", "--edit-prompt", "Make the lighting warmer. Keep everything else the same.",
            "--duration", "6",
        ])
        self.assertEqual(code, 0, err)
        self.assertTrue(payload.get("multi_turn_edit"))
        self.assertIn("Keep everything else the same", payload.get("edit_prompt", ""))


if __name__ == "__main__":
    unittest.main()
