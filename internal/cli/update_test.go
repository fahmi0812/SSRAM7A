package cli

import (
	"os"
	"path/filepath"
	"strings"
	"testing"

	"github.com/fahmi0812/SSRAM7A/internal/harness"
)

func TestHelpMentionsHarnessResync(t *testing.T) {
	testEnv(t)
	code, out, errb := run(t, "--help")
	if code != 0 {
		t.Fatalf("help: %s %s", out, errb)
	}
	if !strings.Contains(out, "re-sync installed harnesses") {
		t.Fatalf("help missing re-sync wording: %s", out)
	}
}

func TestUpdateWithNoHarnessInstalled(t *testing.T) {
	testEnv(t)
	code, out, errb := run(t, "update")
	if code != 0 {
		t.Fatalf("update: %s %s", out, errb)
	}
	if !strings.Contains(out, "no installed harnesses to re-sync") {
		t.Fatalf("expected no-op resync: %s", out)
	}
	home, err := os.UserHomeDir()
	if err != nil {
		t.Fatal(err)
	}
	if _, err := os.Stat(filepath.Join(home, ".ssram", "harness", "grokbot")); !os.IsNotExist(err) {
		t.Fatal("update must not create a harness when none is installed")
	}
	if _, err := os.Stat(filepath.Join(home, ".local", "bin", "ssram")); !os.IsNotExist(err) {
		t.Fatal("update must not create ~/.local/bin/ssram when it was never installed")
	}
}

func TestUpdateResyncsOneInstalledHarness(t *testing.T) {
	dir := testEnv(t)
	targetDir := filepath.Join(dir, "custom-grokbot")
	code, out, errb := run(t, "install", "--target", "grokbot", "--pack", "trend", "--dir", targetDir)
	if code != 0 {
		t.Fatalf("install: %s %s", out, errb)
	}
	skill := filepath.Join(targetDir, "skills", "trend-today", "SKILL.md")
	if err := os.WriteFile(skill, []byte("stale skill\n"), 0o644); err != nil {
		t.Fatal(err)
	}
	home, err := os.UserHomeDir()
	if err != nil {
		t.Fatal(err)
	}
	localBin := filepath.Join(home, ".local", "bin", "ssram")
	if err := os.MkdirAll(filepath.Dir(localBin), 0o755); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(localBin, []byte("old-binary"), 0o755); err != nil {
		t.Fatal(err)
	}

	code, out, errb = run(t, "update")
	if code != 0 {
		t.Fatalf("update: %s %s", out, errb)
	}
	if !strings.Contains(out, "re-synced grokbot pack=trend") {
		t.Fatalf("expected grokbot trend resync: %s", out)
	}
	raw, err := os.ReadFile(skill)
	if err != nil {
		t.Fatal(err)
	}
	if strings.Contains(string(raw), "stale skill") {
		t.Fatal("update did not restore the installed skill")
	}
	if !strings.Contains(string(raw), "Trend Today") {
		t.Fatalf("re-synced skill unexpected: %s", raw)
	}
	cfg, err := os.ReadFile(filepath.Join(targetDir, "grokbot.json"))
	if err != nil {
		t.Fatal(err)
	}
	if !strings.Contains(string(cfg), `"pack": "trend"`) {
		t.Fatalf("pack changed during resync: %s", cfg)
	}
	got, err := os.ReadFile(localBin)
	if err != nil {
		t.Fatal(err)
	}
	if string(got) == "old-binary" {
		t.Fatal("existing ~/.local/bin/ssram was not updated")
	}
	found := harness.DetectInstalled()
	if len(found) != 1 || found[0].Target != "grokbot" || found[0].Pack != "trend" {
		t.Fatalf("detect=%+v", found)
	}

	code, out, errb = run(t, "update")
	if code != 0 {
		t.Fatalf("idempotent update: %s %s", out, errb)
	}
	if !strings.Contains(out, "re-synced grokbot pack=trend") {
		t.Fatalf("second update: %s", out)
	}
}
