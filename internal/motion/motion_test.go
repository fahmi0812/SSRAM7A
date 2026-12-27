package motion

import (
	"encoding/json"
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

func TestHealthPropsRigLinter(t *testing.T) {
	t.Setenv("SSRAM_ROOT", root(t))
	t.Setenv("SSRAM_DATA_DIR", t.TempDir())
	rep := CheckHealth(root(t))
	if !rep.OK {
		t.Fatalf("health: %+v", rep)
	}
	if rep.Props < 30 {
		t.Fatalf("props %d", rep.Props)
	}
	if !rep.Linter {
		t.Fatal("linter missing")
	}
}

func TestPreviewKartunModes(t *testing.T) {
	t.Setenv("SSRAM_ROOT", root(t))
	t.Setenv("SSRAM_DATA_DIR", t.TempDir())
	for _, mode := range []string{"3A", "3B", "3C", "3D"} {
		payload, err := Preview(Options{Submode: mode, Prompt: "stickman", Preview: true})
		if err != nil {
			t.Fatal(err)
		}
		if payload["ok"] != true {
			t.Fatalf("%s preview: %v", mode, payload)
		}
		if payload["submode"] != mode {
			t.Fatalf("submode %v", payload["submode"])
		}
	}
}

func TestPropsCount(t *testing.T) {
	t.Setenv("SSRAM_ROOT", root(t))
	payload, err := Props()
	if err != nil {
		t.Fatal(err)
	}
	if payload["ok"] != true {
		t.Fatalf("%v", payload)
	}
}

func TestLintValidDemoTimeline(t *testing.T) {
	t.Setenv("SSRAM_ROOT", root(t))
	dir := t.TempDir()
	t.Setenv("SSRAM_DATA_DIR", dir)
	preview, err := Preview(Options{Submode: "3A", Prompt: "uji lint"})
	if err != nil {
		t.Fatal(err)
	}
	tl := preview["timeline"]
	if tl == nil {
		t.Fatal("preview missing timeline")
	}
	path := filepath.Join(dir, "timeline.json")
	raw, err := json.Marshal(tl)
	if err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(path, raw, 0o644); err != nil {
		t.Fatal(err)
	}
	result, err := Lint(path)
	if err != nil {
		t.Fatal(err)
	}
	if result["ok"] != true {
		t.Fatalf("lint: %v", result)
	}
}
