package ledger

import (
	"path/filepath"
	"testing"
)

func TestWALPrefsRunsAndFTS(t *testing.T) {
	s, err := Open(filepath.Join(t.TempDir(), "ssram.db"))
	if err != nil {
		t.Fatal(err)
	}
	defer s.Close()
	mode, err := s.JournalMode()
	if err != nil {
		t.Fatal(err)
	}
	if mode != "wal" {
		t.Fatalf("journal_mode=%s", mode)
	}
	p := DefaultPrefs()
	p.SetupMode = "picture"
	p.AudioMode = "polos"
	if err := s.SavePrefs(p); err != nil {
		t.Fatal(err)
	}
	got, err := s.LoadPrefs()
	if err != nil {
		t.Fatal(err)
	}
	if got.SetupMode != "picture" || got.AudioMode != "polos" {
		t.Fatalf("%+v", got)
	}
	if err := s.RecordRun("start", "1A", "{}"); err != nil {
		t.Fatal(err)
	}
	if err := s.IndexSkill("ssram-start", "creator", "Start", "mulai setup picture menu"); err != nil {
		t.Fatal(err)
	}
	hits, err := s.SearchSkills("setup", 5)
	if err != nil {
		t.Fatal(err)
	}
	if len(hits) == 0 {
		t.Fatal("fts miss")
	}
	if err := s.SaveRenderReceipt(RenderReceipt{
		ReceiptID: "rr_1", RunID: "demo", Mode: "komik", Engine: "engines/studio",
		OutputPath: "/tmp/demo.mp4", SHA256: "abc", VideoQAOK: true, AntiRewindOK: true,
		AudioMode: "mixed_3layer",
	}); err != nil {
		t.Fatal(err)
	}
	gotR, err := s.FindReceiptByPath("/tmp/demo.mp4")
	if err != nil {
		t.Fatal(err)
	}
	if gotR.SHA256 != "abc" || !gotR.VideoQAOK || !gotR.AntiRewindOK || gotR.AudioMode != "mixed_3layer" {
		t.Fatalf("%+v", gotR)
	}
}

func TestRenderReceiptAudioModeMigration(t *testing.T) {
	path := filepath.Join(t.TempDir(), "legacy.db")
	s, err := Open(path)
	if err != nil {
		t.Fatal(err)
	}
	if _, err := s.SQL().Exec(`DROP TABLE render_receipts`); err != nil {
		t.Fatal(err)
	}
	if _, err := s.SQL().Exec(`CREATE TABLE render_receipts (
		receipt_id TEXT PRIMARY KEY,
		run_id TEXT NOT NULL DEFAULT '',
		mode TEXT NOT NULL,
		engine TEXT NOT NULL,
		output_path TEXT NOT NULL,
		sha256 TEXT NOT NULL,
		video_qa_ok INTEGER NOT NULL DEFAULT 0,
		anti_rewind_ok INTEGER NOT NULL DEFAULT 0,
		created_at TEXT NOT NULL
	)`); err != nil {
		t.Fatal(err)
	}
	_ = s.Close()
	s, err = Open(path)
	if err != nil {
		t.Fatal(err)
	}
	defer s.Close()
	if err := s.SaveRenderReceipt(RenderReceipt{
		ReceiptID: "rr_mig", RunID: "mig", Mode: "komik", Engine: "engines/studio",
		OutputPath: "/tmp/mig.mp4", SHA256: "def", VideoQAOK: true, AntiRewindOK: true,
		AudioMode: "master_audio",
	}); err != nil {
		t.Fatal(err)
	}
	got, err := s.FindReceiptByRun("mig")
	if err != nil {
		t.Fatal(err)
	}
	if got.AudioMode != "master_audio" {
		t.Fatalf("%+v", got)
	}
}
