package harness

import (
	"os"
	"path/filepath"
	"testing"
)

func TestDetectInstalledReadsReceiptAndDefaultDir(t *testing.T) {
	home := t.TempDir()
	t.Setenv("HOME", home)
	t.Setenv("SSRAM_DATA_DIR", filepath.Join(home, ".ssram"))
	r := root(t)

	if got := DetectInstalled(); len(got) != 0 {
		t.Fatalf("empty home should detect nothing: %+v", got)
	}

	dir := DefaultDir("claude")
	if err := Install(Options{Root: r, Target: "claude", Pack: "dev", Dir: dir}); err != nil {
		t.Fatal(err)
	}
	got := DetectInstalled()
	if len(got) != 1 || got[0].Target != "claude" || got[0].Pack != "dev" {
		t.Fatalf("detect=%+v", got)
	}

	if err := os.Remove(filepath.Join(dir, "install.json")); err != nil {
		t.Fatal(err)
	}
	if err := os.Remove(filepath.Join(home, ".ssram", "harness-installs.json")); err != nil {
		t.Fatal(err)
	}
	got = DetectInstalled()
	if len(got) != 1 || got[0].Pack != "dev" {
		t.Fatalf("legacy detect=%+v", got)
	}
}
