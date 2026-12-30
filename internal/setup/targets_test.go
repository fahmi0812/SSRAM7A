package setup

import (
	"encoding/json"
	"os"
	"path/filepath"
	"reflect"
	"testing"
)

func TestParseTargetsSemuaIsEight(t *testing.T) {
	for _, raw := range []string{"1", "semua", "all", "SEMUA"} {
		got, err := ParseTargets(raw)
		if err != nil {
			t.Fatalf("ParseTargets(%q): %v", raw, err)
		}
		if !reflect.DeepEqual(got, AllTargets) || len(got) != 8 {
			t.Fatalf("ParseTargets(%q)=%v, want 8 %v", raw, got, AllTargets)
		}
	}
	// Mixed with Semua: still all eight (documented behaviour).
	got, err := ParseTargets("1,3")
	if err != nil || !reflect.DeepEqual(got, AllTargets) {
		t.Fatalf("ParseTargets(1,3)=%v err=%v", got, err)
	}
}

func TestParseTargetsMultiNumericAndNames(t *testing.T) {
	got, err := ParseTargets("9,3,4")
	if err != nil {
		t.Fatal(err)
	}
	want := []string{"instagram", "tiktok", "seleverse"}
	if !reflect.DeepEqual(got, want) {
		t.Fatalf("multi numeric=%v want %v (menu order)", got, want)
	}
	got, err = ParseTargets("seleverse,ig,yt,instagram,twitter,fb,li,selevista,sele")
	if err != nil {
		t.Fatal(err)
	}
	want = []string{"youtube", "instagram", "facebook", "x", "linkedin", "seleverse"}
	if !reflect.DeepEqual(got, want) {
		t.Fatalf("names+alias+dedupe=%v want %v", got, want)
	}
	got, err = ParseTargets("2")
	if err != nil || !reflect.DeepEqual(got, []string{"youtube"}) {
		t.Fatalf("single=%v err=%v", got, err)
	}
}

func TestParseTargetsInvalid(t *testing.T) {
	for _, raw := range []string{"", "  ", "10", "0", "11", "myspace", "3,,4", "instagram,unknown"} {
		if got, err := ParseTargets(raw); err == nil {
			t.Fatalf("ParseTargets(%q)=%v, want error", raw, got)
		}
	}
}

func TestSetupWithTargetsStoredAndMerged(t *testing.T) {
	t.Setenv("SSRAM_ROOT", repoRoot(t))
	dir := filepath.Join(t.TempDir(), "targets")
	if err := os.MkdirAll(dir, 0o755); err != nil {
		t.Fatal(err)
	}
	old := []byte("{\n  \"schema\": \"ssram.studio.state.v1\",\n  \"project_slug\": \"targets\",\n  \"sessions\": {\"scout\": \"s1\", \"studio\": \"s2\"},\n  \"notes\": \"keep-me\",\n  \"quota\": {\"flow_credits_remaining\": 42}\n}\n")
	if err := os.WriteFile(filepath.Join(dir, "STATE.json"), old, 0o644); err != nil {
		t.Fatal(err)
	}
	targets, err := ParseTargets("3,4,9")
	if err != nil {
		t.Fatal(err)
	}
	res, err := Run(Options{ProjectDir: dir, Targets: targets})
	if err != nil {
		t.Fatal(err)
	}
	if res.TargetsSource != "flag" || !reflect.DeepEqual(res.Targets, targets) {
		t.Fatalf("result targets=%v source=%s", res.Targets, res.TargetsSource)
	}
	raw, err := os.ReadFile(filepath.Join(dir, "STATE.json"))
	if err != nil {
		t.Fatal(err)
	}
	var st map[string]any
	if err := json.Unmarshal(raw, &st); err != nil {
		t.Fatal(err)
	}
	if st["notes"] != "keep-me" {
		t.Fatalf("existing field lost: %v", st)
	}
	if quota, _ := st["quota"].(map[string]any); quota["flow_credits_remaining"] != float64(42) {
		t.Fatalf("quota lost: %v", st["quota"])
	}
	if sessions, _ := st["sessions"].(map[string]any); sessions["scout"] != "s1" || sessions["studio"] != "s2" {
		t.Fatalf("sessions lost: %v", st["sessions"])
	}
	stored, _ := st["targets"].([]any)
	if len(stored) != 3 || stored[0] != "instagram" || stored[1] != "tiktok" || stored[2] != "seleverse" {
		t.Fatalf("stored targets=%v", st["targets"])
	}
	// Re-run without --targets preserves stored selection.
	res, err = Run(Options{ProjectDir: dir})
	if err != nil {
		t.Fatal(err)
	}
	if res.TargetsSource != "stored" || !reflect.DeepEqual(res.Targets, targets) {
		t.Fatalf("stored run targets=%v source=%s", res.Targets, res.TargetsSource)
	}
}

func TestSetupOldStateWithoutTargetsUsesDefault7(t *testing.T) {
	t.Setenv("SSRAM_ROOT", repoRoot(t))
	dir := filepath.Join(t.TempDir(), "old")
	if err := os.MkdirAll(dir, 0o755); err != nil {
		t.Fatal(err)
	}
	old := []byte("{\n  \"schema\": \"ssram.studio.state.v1\",\n  \"project_slug\": \"old\",\n  \"sessions\": {\"scout\": \"\", \"studio\": \"\"},\n  \"notes\": \"do-not-overwrite\"\n}\n")
	statePath := filepath.Join(dir, "STATE.json")
	if err := os.WriteFile(statePath, old, 0o644); err != nil {
		t.Fatal(err)
	}
	res, err := Run(Options{ProjectDir: dir})
	if err != nil {
		t.Fatal(err)
	}
	if res.TargetsSource != "default" || !reflect.DeepEqual(res.Targets, DefaultTargets) || len(res.Targets) != 7 {
		t.Fatalf("default targets=%v source=%s", res.Targets, res.TargetsSource)
	}
	for _, target := range res.Targets {
		if target == "seleverse" {
			t.Fatal("default must not include seleverse")
		}
	}
	got, err := os.ReadFile(statePath)
	if err != nil {
		t.Fatal(err)
	}
	if string(got) != string(old) {
		t.Fatalf("old STATE.json must stay unchanged:\n%s", got)
	}
}

func TestSetupInvalidTargetsWritesNothing(t *testing.T) {
	t.Setenv("SSRAM_ROOT", repoRoot(t))
	dir := filepath.Join(t.TempDir(), "never-created")
	if _, err := Run(Options{ProjectDir: dir, Targets: []string{"myspace"}}); err == nil {
		t.Fatal("want error for invalid targets")
	}
	if _, err := os.Stat(dir); !os.IsNotExist(err) {
		t.Fatalf("invalid targets must not create scaffold, stat err=%v", err)
	}
}
