"""Tests for multi-social ops: radar, distro, queue, desk, cuan, proof."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tools import social_ops as ops

REPO_ROOT = Path(__file__).resolve().parent.parent


class TestSocialOps(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "muse7.db"

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_all_seven_platforms_in_distro(self) -> None:
        result = ops.distro("3 kesalahan hook yang bikin penonton pergi")
        platforms = [row["platform"] for row in result["drafts"]]
        self.assertEqual(platforms, list(ops.DEFAULT_PLATFORMS))
        self.assertEqual(result["count"], 7)
        drafts = [row["draft"] for row in result["drafts"]]
        self.assertEqual(len(set(drafts)), 7)
        self.assertIn("A5", result["a5"])

    def test_radar_quiet_when_below_bar(self) -> None:
        rows = [{
            "platform": "tiktok",
            "text": "halo",
            "mentions": 0,
            "engagement": 1,
            "age_hours": 400,
        }]
        result = ops.radar(rows, bar=90)
        self.assertEqual(result["status"], "QUIET")
        self.assertEqual(result["briefs"], [])

    def test_radar_briefs_when_signal_clears(self) -> None:
        rows = [{
            "platform": "x",
            "source": "@akun",
            "text": "3 kesalahan hook yang bikin kamu kehilangan penonton",
            "mentions": 12,
            "engagement": 2400,
            "age_hours": 6,
        }]
        result = ops.radar(rows, bar=40, keywords=["hook"])
        self.assertEqual(result["status"], "ACTION")
        self.assertGreaterEqual(result["cleared"], 1)
        self.assertEqual(result["briefs"][0]["platform"], "x")
        self.assertIn(result["briefs"][0]["angle"], ("reply", "quote"))

    def test_queue_roundtrip_sqlite(self) -> None:
        added = ops.queue_add("ide inti", "linkedin", draft="Catatan kerja.", db_path=self.db)
        listed = ops.queue_list(db_path=self.db)
        self.assertEqual(listed["count"], 1)
        self.assertEqual(listed["items"][0]["item_id"], added["item_id"])
        self.assertEqual(listed["items"][0]["status"], "draft")
        updated = ops.queue_set_status(added["item_id"], "approved", db_path=self.db)
        self.assertEqual(updated["status"], "approved")

    def test_distro_enqueue_writes_seven_rows(self) -> None:
        packed = ops.distro_enqueue("Peluncuran komik bersuara", db_path=self.db)
        self.assertEqual(len(packed["queued"]), 7)
        listed = ops.queue_list(db_path=self.db)
        self.assertEqual(listed["count"], 7)

    def test_desk_pack_three_aspects(self) -> None:
        script = "Hook tiga detik. Isi bukti. Penutup balik ke hook."
        for aspect in ("9:16", "1:1", "16:9"):
            pack = ops.desk_pack(script, aspect=aspect, title="Hook komik",
                                 alt_text="Panel komik dengan teks hook")
            self.assertEqual(pack["aspect"], aspect)
            self.assertTrue(pack["timestamps"])
            self.assertTrue(pack["alt_text"])
            self.assertIn("instagram", pack["platforms"])
            self.assertIn("linkedin", pack["platforms"])

    def test_cuan_cadence_and_loop_closer(self) -> None:
        lead = ops.cuan_add("Sari", "instagram", intent="kolaborasi komik", db_path=self.db)
        self.assertEqual(lead["day0_draft"]["day_offset"], 0)
        self.assertEqual(lead["day0_draft"]["status"], "draft")
        due = ops.cuan_due(db_path=self.db)
        self.assertGreaterEqual(due["due_count"], 1)
        ops.cuan_advance(lead["lead_id"], db_path=self.db)
        ops.cuan_advance(lead["lead_id"], db_path=self.db)
        done = ops.cuan_advance(lead["lead_id"], db_path=self.db)
        self.assertEqual(done["status"], "waiting")
        loops = ops.cuan_due(db_path=self.db)
        self.assertGreaterEqual(loops["unclosed_count"], 1)
        closed = ops.cuan_close(lead["lead_id"], status="closed", db_path=self.db)
        self.assertEqual(closed["status"], "closed")
        after = ops.cuan_due(db_path=self.db)
        self.assertEqual(after["unclosed_count"], 0)

    def test_proof_never_invents_metrics(self) -> None:
        result = ops.proof_draft(
            "Klien selesai 3 episode komik. Revisi 1 putaran.",
            metrics={"views": 1200},
            client="Studio A",
        )
        self.assertEqual(result["verified_metrics"]["views"], 1200)
        self.assertIn("follows", result["missing_metrics"])
        self.assertIn("{{angka}}", result["case_study"])
        self.assertNotIn("follows=999", result["case_study"])
        labels = {h["label"] for h in result["hook_hypotheses"]}
        self.assertTrue(labels <= {"hipotesis", "sebagian", "terverifikasi"})

    def test_cli_distro_and_sosmed_menu(self) -> None:
        proc = subprocess.run(
            [sys.executable, "tools/social_ops.py", "distro",
             "--text", "Satu ide inti untuk semua sosmed", "--json"],
            cwd=REPO_ROOT, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        payload = json.loads(proc.stdout)
        self.assertEqual(payload["count"], 7)

        env = os.environ.copy()
        env["MUSE7_DATA_DIR"] = self.tmp.name
        env["MUSE7_HOME"] = str(REPO_ROOT)
        menu = subprocess.run(
            [sys.executable, "cli/muse7_ctl.py", "sosmed", "--json"],
            cwd=REPO_ROOT, capture_output=True, text=True, timeout=30, env=env,
        )
        self.assertEqual(menu.returncode, 0, menu.stderr)
        data = json.loads(menu.stdout)
        self.assertIn("linkedin", data["platforms"])
        self.assertIn("radar", data["modes"])

    def test_caption_linkedin_limit(self) -> None:
        from tools.social_agent import caption_lint
        result = caption_lint("Catatan LinkedIn 3 bukti.", platform="linkedin")
        self.assertEqual(result["platform"], "linkedin")
        length = [c for c in result["checks"] if c["check"] == "length"][0]
        self.assertEqual(length["status"], "PASS")

    def test_seleverse_platform_and_aliases(self) -> None:
        self.assertIn("seleverse", ops.ALL_PLATFORMS)
        self.assertEqual(len(ops.ALL_PLATFORMS), 8)
        self.assertNotIn("seleverse", ops.DEFAULT_PLATFORMS)
        self.assertEqual(ops.canonical_platform("selevista"), "seleverse")
        self.assertEqual(ops.canonical_platform("sele"), "seleverse")
        from tools.social_agent import caption_lint
        over = caption_lint("a" * 501, platform="seleverse")
        length = [c for c in over["checks"] if c["check"] == "length"][0]
        self.assertEqual(length["status"], "FAIL")

    def test_load_targets_defaults_and_saved(self) -> None:
        self.assertEqual(ops.load_targets(None), list(ops.DEFAULT_PLATFORMS))
        proj = Path(self.tmp.name) / "proj"
        proj.mkdir()
        self.assertEqual(ops.load_targets(proj), list(ops.DEFAULT_PLATFORMS))
        (proj / "STATE.json").write_text(json.dumps(
            {"targets": ["instagram", "tiktok", "seleverse", "ig"]}))
        self.assertEqual(ops.load_targets(proj),
                         ["instagram", "tiktok", "seleverse"])
        (proj / "STATE.json").write_text(json.dumps({"targets": []}))
        self.assertEqual(ops.load_targets(proj), list(ops.DEFAULT_PLATFORMS))
        (proj / "STATE.json").write_text(json.dumps({"targets": ["nope"]}))
        with self.assertRaises(ValueError):
            ops.load_targets(proj)

    def test_distro_uses_project_targets_via_cli(self) -> None:
        proj = Path(self.tmp.name) / "proj2"
        proj.mkdir()
        (proj / "STATE.json").write_text(json.dumps(
            {"targets": ["instagram", "seleverse"]}))
        env = os.environ.copy()
        env["MUSE7_DATA_DIR"] = self.tmp.name
        env["MUSE7_HOME"] = str(REPO_ROOT)
        proc = subprocess.run(
            [sys.executable, "cli/muse7_ctl.py", "sosmed", "distro",
             "--text", "Satu ide inti", "--project", str(proj), "--json"],
            cwd=REPO_ROOT, capture_output=True, text=True, timeout=30, env=env)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        payload = json.loads(proc.stdout)
        self.assertEqual(payload["platforms"], ["instagram", "seleverse"])
        cap = subprocess.run(
            [sys.executable, "cli/muse7_ctl.py", "sosmed", "caption",
             "--text", "Halo 3 bukti nyata", "--project", str(proj), "--json"],
            cwd=REPO_ROOT, capture_output=True, text=True, timeout=30, env=env)
        self.assertEqual(cap.returncode, 0, cap.stderr)
        cap_payload = json.loads(cap.stdout)
        self.assertEqual(cap_payload["targets"], ["instagram", "seleverse"])
        self.assertEqual(len(cap_payload["results"]), 2)

    def test_audit_plan_short_video_modes(self) -> None:
        audit = ops.audit_profile("Profil microdrama 20 detik",
                                  platforms=["instagram", "seleverse"])
        self.assertEqual(audit["targets"], ["instagram", "seleverse"])
        self.assertIn("A5", audit["a5"])
        sele_checks = {c["check"] for c in audit["platforms"][1]["checks"]}
        self.assertIn("sele_manual_posting", sele_checks)
        plan = ops.content_plan("Microdrama harian", days=7,
                                platforms=["tiktok", "seleverse"])
        self.assertEqual(len(plan["entries"]), 7)
        self.assertEqual(plan["entries"][1]["platform"], "seleverse")
        with self.assertRaises(ValueError):
            ops.content_plan("x", days=14)
        brief = ops.short_video_brief("Dia kembali setelah 3 tahun. Twist di akhir.",
                                      platforms=["seleverse"])
        self.assertEqual(brief["targets"], ["seleverse"])
        self.assertTrue(brief["shotlist"])
        self.assertIn("3 menit", brief["platforms"][0]["note"])

    def test_cli_audit_plan_short_video_dispatch(self) -> None:
        env = os.environ.copy()
        env["MUSE7_DATA_DIR"] = self.tmp.name
        env["MUSE7_HOME"] = str(REPO_ROOT)
        for action, extra in (("audit", []), ("plan", ["--days", "7"]),
                              ("short-video", [])):
            proc = subprocess.run(
                [sys.executable, "cli/muse7_ctl.py", "sosmed", action,
                 "--text", "Microdrama 20 detik twist akhir",
                 "--platforms", "instagram,seleverse", "--json"] + extra,
                cwd=REPO_ROOT, capture_output=True, text=True, timeout=30, env=env)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            payload = json.loads(proc.stdout)
            self.assertEqual(payload["mode"], action)
            self.assertEqual(payload["targets"], ["instagram", "seleverse"])

    def test_queue_approval_bound_to_content(self) -> None:
        added = ops.queue_add("ide", "seleverse", draft="Brief final",
                              due_at=ops.parse_due("2026-12-31T19:00:00+07:00"),
                              media_path="ep1.mp4", account="@studiozxz",
                              db_path=self.db)
        with self.assertRaises(ValueError):
            ops.queue_set_status(added["item_id"], "scheduled", db_path=self.db)
        approved = ops.queue_approve(added["item_id"], db_path=self.db)
        self.assertTrue(approved["approval_hash"])
        scheduled = ops.queue_set_status(added["item_id"], "scheduled",
                                         db_path=self.db)
        self.assertEqual(scheduled["status"], "scheduled")
        edited = ops.queue_edit(added["item_id"], draft="Brief berubah",
                                db_path=self.db)
        self.assertEqual(edited["status"], "draft")
        self.assertEqual(edited["approval_hash"], "")
        with self.assertRaises(ValueError):
            ops.queue_set_status(added["item_id"], "posted_manual",
                                 db_path=self.db)
        ops.queue_approve(added["item_id"], db_path=self.db)
        posted = ops.queue_set_status(added["item_id"], "posted_manual",
                                      db_path=self.db)
        self.assertEqual(posted["status"], "posted_manual")

    def test_queue_migrates_old_db(self) -> None:
        import sqlite3
        old = Path(self.tmp.name) / "old.db"
        with sqlite3.connect(old) as conn:
            conn.execute(
                "CREATE TABLE social_queue (item_id TEXT PRIMARY KEY,"
                " idea TEXT NOT NULL, platform TEXT NOT NULL,"
                " format TEXT NOT NULL DEFAULT '', draft TEXT NOT NULL DEFAULT '',"
                " status TEXT NOT NULL DEFAULT 'draft', due_at REAL,"
                " created_at REAL NOT NULL, updated_at REAL NOT NULL)")
            conn.execute(
                "INSERT INTO social_queue VALUES ('q-old','ide','tiktok','',"
                "'draft lama','draft',NULL,1,1)")
            conn.commit()
        listed = ops.queue_list(db_path=old)
        self.assertEqual(listed["count"], 1)
        self.assertEqual(listed["items"][0]["media_path"], "")
        approved = ops.queue_approve("q-old", db_path=old)
        self.assertTrue(approved["approval_hash"])

    def test_cli_queue_approve_edit(self) -> None:
        env = os.environ.copy()
        env["MUSE7_DATA_DIR"] = self.tmp.name
        env["MUSE7_HOME"] = str(REPO_ROOT)
        def run(*argv):
            return subprocess.run(
                [sys.executable, "cli/muse7_ctl.py", "sosmed", "queue",
                 "--db", str(self.db), "--json"] + list(argv),
                cwd=REPO_ROOT, capture_output=True, text=True, timeout=30, env=env)
        add = run("--op", "add", "--platform", "seleverse",
                  "--text", "Brief final", "--due", "2026-12-31T19:00:00+07:00",
                  "--media", "ep1.mp4", "--account", "@studiozxz")
        self.assertEqual(add.returncode, 0, add.stderr)
        item_id = json.loads(add.stdout)["item_id"]
        bad = run("--op", "set", "--id", item_id, "--status", "scheduled")
        self.assertNotEqual(bad.returncode, 0)
        ok = run("--op", "approve", "--id", item_id)
        self.assertEqual(ok.returncode, 0, ok.stderr)
        ok2 = run("--op", "set", "--id", item_id, "--status", "scheduled")
        self.assertEqual(ok2.returncode, 0, ok2.stderr)
        edit = run("--op", "edit", "--id", item_id, "--text", "Brief baru")
        self.assertEqual(json.loads(edit.stdout)["status"], "draft")

    def _sele_fetcher(self, calls, sse=False):
        def fetch(url, payload, headers):
            calls.append(payload.get("method"))
            method = payload.get("method")
            if method == "initialize":
                body = {"jsonrpc": "2.0", "id": 1,
                        "result": {"protocolVersion": "2025-03-26"}}
                return 200, {"Mcp-Session-Id": "s1"}, json.dumps(body)
            if method == "notifications/initialized":
                return 202, {}, ""
            if method == "tools/list":
                body = {"jsonrpc": "2.0", "id": 2, "result": {"tools": [
                    {"name": "verse_catalogue_search",
                     "inputSchema": {"type": "object", "properties": {
                         "query": {"type": "string"},
                         "limit": {"type": "integer"}}}}]}}
                return 200, {}, json.dumps(body)
            body = {"jsonrpc": "2.0", "id": 3, "result": {"content": [
                {"type": "text", "text": json.dumps({"items": [
                    {"title": "Love twist ep1",
                     "url": "https://seleverse.com/x/1"},
                    {"title": "Drama dua", "link": "https://seleverse.com/x/2",
                     "views": 42}]})}]}}
            if sse:
                return 200, {}, "event: message\ndata: " + json.dumps(body) + "\n\n"
            return 200, {}, json.dumps(body)
        return fetch

    def test_radar_sele_fixture_cache_and_gate(self) -> None:
        calls = []
        out = ops.radar_sele("microdrama", db_path=self.db,
                             fetcher=self._sele_fetcher(calls), day="2026-12-30")
        self.assertEqual(out["count"], 2)
        self.assertEqual(out["signals"][0]["platform"], "seleverse")
        self.assertEqual(out["signals"][0]["views"], "belum ada")
        self.assertEqual(out["signals"][1]["views"], 42)
        self.assertFalse(out["cached"])
        calls2 = []
        cached = ops.radar_sele("microdrama", db_path=self.db,
                                fetcher=self._sele_fetcher(calls2),
                                day="2026-12-30")
        self.assertTrue(cached["cached"])
        self.assertEqual(calls2, [])
        proj = Path(self.tmp.name) / "nosele"
        proj.mkdir()
        (proj / "STATE.json").write_text(json.dumps({"targets": ["tiktok"]}))
        with self.assertRaises(ValueError):
            ops.radar_sele("microdrama", db_path=self.db, force=True,
                           fetcher=self._sele_fetcher([]), project_dir=proj)

    def test_radar_sele_sse_and_network_failure(self) -> None:
        out = ops.radar_sele("drama", db_path=self.db,
                             fetcher=self._sele_fetcher([], sse=True),
                             day="2026-12-30")
        self.assertEqual(out["count"], 2)
        def boom(url, payload, headers):
            raise OSError("network down")
        with self.assertRaises(ValueError):
            ops.radar_sele("lain", db_path=self.db, fetcher=boom,
                           day="2026-12-30")
        def forbidden(url, payload, headers):
            return 403, {}, "blocked"
        with self.assertRaises(ValueError):
            ops.radar_sele("lain2", db_path=self.db, fetcher=forbidden,
                           day="2026-12-30")


if __name__ == "__main__":
    unittest.main()
