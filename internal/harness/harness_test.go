package harness

import (
	"os"
	"path/filepath"
	"runtime"
	"testing"
)

func root(t *testing.T) string {
	t.Helper()
	_, file, _, _ := runtime.Caller(0)
	return filepath.Clean(filepath.Join(filepath.Dir(file), "..", ".."))
}

func TestInstallAllHarnessesAndMuseBudget(t *testing.T) {
	r := root(t)
	base := t.TempDir()
	for _, target := range Targets {
		dir := filepath.Join(base, target)
		if err := Install(Options{Root: r, Target: target, Pack: "creator", Dir: dir}); err != nil {
			t.Fatalf("%s: %v", target, err)
		}
		if target == "muse" {
			rep := ValidateMuseDir(dir)
			if !rep.OK {
				t.Fatalf("muse budget: %+v", rep)
			}
			if rep.AgentsBytes > 1600 {
				t.Fatalf("AGENTS.md %d", rep.AgentsBytes)
			}
			if rep.FrontmatterBytes >= 4800 {
				t.Fatalf("frontmatter %d", rep.FrontmatterBytes)
			}
			if _, err := os.Stat(filepath.Join(dir, "AGENTS.md")); err != nil {
				t.Fatal(err)
			}
		} else if target == "antigravity" {
			if _, err := os.Stat(filepath.Join(dir, "mcp_manifest.json")); err != nil {
				t.Fatal(err)
			}
		} else {
			if _, err := os.Stat(filepath.Join(dir, "AGENTS.md")); err != nil {
				t.Fatal(err)
			}
		}
	}
}

func TestMuseFullPackStillFitsBudget(t *testing.T) {
	dir := t.TempDir()
	if err := Install(Options{Root: root(t), Target: "muse", Pack: "full", Dir: dir}); err != nil {
		t.Fatal(err)
	}
	rep := ValidateMuseDir(dir)
	if !rep.OK {
		t.Fatalf("%+v", rep)
	}
}

func TestDryRunDoesNotWrite(t *testing.T) {
	dir := filepath.Join(t.TempDir(), "out")
	if err := Install(Options{Root: root(t), Target: "cursor", Pack: "dev", Dir: dir, DryRun: true}); err != nil {
		t.Fatal(err)
	}
	if _, err := os.Stat(dir); err == nil {
		t.Fatal("dry-run should not create dir")
	}
}
