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
	}); err != nil {
		t.Fatal(err)
	}
	gotR, err := s.FindReceiptByPath("/tmp/demo.mp4")
	if err != nil {
		t.Fatal(err)
	}
	if gotR.SHA256 != "abc" || !gotR.VideoQAOK || !gotR.AntiRewindOK {
		t.Fatalf("%+v", gotR)
	}
}
