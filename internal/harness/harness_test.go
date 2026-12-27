package harness

import (
	"os"
	"path/filepath"
	"runtime"
	"strings"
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
			if _, err := os.Stat(filepath.Join(dir, "pstack.json")); err != nil {
				t.Fatal(err)
			}
			raw, err := os.ReadFile(filepath.Join(dir, "AGENTS.md"))
			if err != nil {
				t.Fatal(err)
			}
			if !strings.Contains(string(raw), "ssram route") || !strings.Contains(string(raw), "planner") {
				t.Fatalf("antigravity AGENTS.md missing route/pstack: %s", raw)
			}
		} else {
			if _, err := os.Stat(filepath.Join(dir, "AGENTS.md")); err != nil {
				t.Fatal(err)
			}
			raw, err := os.ReadFile(filepath.Join(dir, "AGENTS.md"))
			if err != nil {
				t.Fatal(err)
			}
			if !strings.Contains(string(raw), "ssram route") {
				t.Fatalf("%s AGENTS.md missing ssram route", target)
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

func TestAntigravityMultiProfileHardlinkSync(t *testing.T) {
	r := root(t)
	base := t.TempDir()
	primary := filepath.Join(base, "primary")
	profiles := filepath.Join(base, "profiles")
	for _, name := range []string{"acct-a", "acct-b"} {
		if err := os.MkdirAll(filepath.Join(profiles, name), 0o755); err != nil {
			t.Fatal(err)
		}
	}
	if err := Install(Options{Root: r, Target: "antigravity", Pack: "3d", Dir: primary, ProfilesDir: profiles}); err != nil {
		t.Fatal(err)
	}
	src := filepath.Join(primary, "plugin.json")
	for _, name := range []string{"acct-a", "acct-b"} {
		dst := filepath.Join(profiles, name, ".gemini", "config", "plugins", "ssram7a", "plugin.json")
		if _, err := os.Stat(dst); err != nil {
			t.Fatalf("profile %s missing plugin: %v", name, err)
		}
		if !sameFile(src, dst) {
			t.Fatalf("profile %s plugin.json is not a hardlink", name)
		}
		skill := filepath.Join(profiles, name, ".gemini", "config", "plugins", "ssram7a", "skills", "blender-pro", "SKILL.md")
		if _, err := os.Stat(skill); err != nil {
			t.Fatalf("profile %s missing 3d skill: %v", name, err)
		}
	}
}

func TestMuseCreatorInstallByteBudget(t *testing.T) {
	dir := t.TempDir()
	if err := Install(Options{Root: root(t), Target: "muse", Pack: "creator", Dir: dir}); err != nil {
		t.Fatal(err)
	}
	rep := ValidateMuseDir(dir)
	if !rep.OK {
		t.Fatalf("%+v", rep)
	}
	if rep.AgentsBytes > 1600 {
		t.Fatalf("AGENTS.md %d", rep.AgentsBytes)
	}
	if rep.FrontmatterBytes >= 4800 {
		t.Fatalf("frontmatter %d", rep.FrontmatterBytes)
	}
	if rep.AssetsBytes >= 450*1024 {
		t.Fatalf("assets %d", rep.AssetsBytes)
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
