package setup

import (
	"encoding/json"
	"os"
	"path/filepath"
	"runtime"
	"strings"
	"testing"
)

func repoRoot(t *testing.T) string {
	t.Helper()
	_, file, _, _ := runtime.Caller(0)
	return filepath.Clean(filepath.Join(filepath.Dir(file), "..", ".."))
}

func TestFirstRunScaffoldsAndSpawns(t *testing.T) {
	t.Setenv("SSRAM_ROOT", repoRoot(t))
	dir := filepath.Join(t.TempDir(), "demo-studio")
	res, err := Run(Options{ProjectDir: dir, ProjectName: "Demo Studio"})
	if err != nil {
		t.Fatal(err)
	}
	for _, rel := range []string{"BIBLE.md", "STATE.json", "briefs", "episodes", "exports"} {
		if _, err := os.Stat(filepath.Join(dir, rel)); err != nil {
			t.Fatalf("missing %s: %v", rel, err)
		}
	}
	if len(res.CreatedFiles) == 0 {
		t.Fatal("expected created files")
	}
	if len(res.Sessions) != 2 {
		t.Fatalf("sessions=%d", len(res.Sessions))
	}
	for _, s := range res.Sessions {
		if s.Action != "spawn" {
			t.Fatalf("%s action=%s", s.Role, s.Action)
		}
		if s.ExistingID != "" {
			t.Fatalf("%s existing_id=%q", s.Role, s.ExistingID)
		}
		if strings.TrimSpace(s.BootstrapPrompt) == "" {
			t.Fatalf("%s empty bootstrap", s.Role)
		}
		if !strings.Contains(strings.ToLower(s.BootstrapPrompt), "anti-ping-pong") {
			t.Fatalf("%s prompt missing anti-ping-pong: %s", s.Role, s.BootstrapPrompt)
		}
		if !strings.Contains(s.BootstrapPrompt, `Never reply with "ok" or "thanks"`) {
			t.Fatalf("%s prompt missing ok/thanks rule", s.Role)
		}
	}
	studio := res.Sessions[0]
	scout := res.Sessions[1]
	if studio.Role != "studio" || scout.Role != "scout" {
		t.Fatalf("roles %s %s", studio.Role, scout.Role)
	}
	for _, needle := range []string{"BIBLE.md", "STATE.json", "briefs/", "ssram preset list|show|suggest", "ssram drama lint", "format_mode", "PRESET-01", "ssram render --combo|--look", "docs/playbooks/", "Never trigger Scout unless the user asks"} {
		if !strings.Contains(studio.BootstrapPrompt, needle) {
			t.Fatalf("studio prompt missing %q", needle)
		}
	}
	for _, needle := range []string{"ssram trend", "ssram preset suggest", "briefs/", "Never render video", "Google Vids/Flow"} {
		if !strings.Contains(scout.BootstrapPrompt, needle) {
			t.Fatalf("scout prompt missing %q", needle)
		}
	}
	raw, err := os.ReadFile(filepath.Join(dir, "STATE.json"))
	if err != nil {
		t.Fatal(err)
	}
	var st map[string]any
	if err := json.Unmarshal(raw, &st); err != nil {
		t.Fatal(err)
	}
	sessions, _ := st["sessions"].(map[string]any)
	if sessions["scout"] != "" || sessions["studio"] != "" {
		t.Fatalf("new STATE.json sessions should be empty: %v", sessions)
	}
}

func TestSecondRunIsIdempotent(t *testing.T) {
	t.Setenv("SSRAM_ROOT", repoRoot(t))
	dir := filepath.Join(t.TempDir(), "keep")
	if _, err := Run(Options{ProjectDir: dir}); err != nil {
		t.Fatal(err)
	}
	biblePath := filepath.Join(dir, "BIBLE.md")
	statePath := filepath.Join(dir, "STATE.json")
	if err := os.WriteFile(biblePath, []byte("# custom bible\nkeep me\n"), 0o644); err != nil {
		t.Fatal(err)
	}
	customState := []byte("{\n  \"schema\": \"ssram.studio.state.v1\",\n  \"project_slug\": \"keep\",\n  \"sessions\": {\"scout\": \"\", \"studio\": \"\"},\n  \"notes\": \"do-not-overwrite\"\n}\n")
	if err := os.WriteFile(statePath, customState, 0o644); err != nil {
		t.Fatal(err)
	}
	res, err := Run(Options{ProjectDir: dir, ProjectName: "Should Not Rewrite"})
	if err != nil {
		t.Fatal(err)
	}
	gotBible, err := os.ReadFile(biblePath)
	if err != nil {
		t.Fatal(err)
	}
	if string(gotBible) != "# custom bible\nkeep me\n" {
		t.Fatalf("BIBLE.md overwritten: %s", gotBible)
	}
	gotState, err := os.ReadFile(statePath)
	if err != nil {
		t.Fatal(err)
	}
	if string(gotState) != string(customState) {
		t.Fatalf("STATE.json overwritten: %s", gotState)
	}
	if len(res.CreatedFiles) != 0 {
		t.Fatalf("second run created %v", res.CreatedFiles)
	}
	for _, s := range res.Sessions {
		if s.Action != "spawn" {
			t.Fatalf("empty session ids should still spawn, got %s %s", s.Role, s.Action)
		}
	}
}

func TestReuseWhenSessionIDsPresent(t *testing.T) {
	t.Setenv("SSRAM_ROOT", repoRoot(t))
	dir := filepath.Join(t.TempDir(), "reuse")
	if _, err := Run(Options{ProjectDir: dir}); err != nil {
		t.Fatal(err)
	}
	statePath := filepath.Join(dir, "STATE.json")
	raw, err := os.ReadFile(statePath)
	if err != nil {
		t.Fatal(err)
	}
	var st map[string]any
	if err := json.Unmarshal(raw, &st); err != nil {
		t.Fatal(err)
	}
	st["sessions"] = map[string]any{"scout": "scout-session-1", "studio": "studio-session-9"}
	updated, err := json.MarshalIndent(st, "", "  ")
	if err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(statePath, append(updated, '\n'), 0o644); err != nil {
		t.Fatal(err)
	}
	res, err := Run(Options{ProjectDir: dir})
	if err != nil {
		t.Fatal(err)
	}
	got := map[string]SessionPlan{}
	for _, s := range res.Sessions {
		got[s.Role] = s
	}
	if got["studio"].Action != "reuse" || got["studio"].ExistingID != "studio-session-9" {
		t.Fatalf("studio reuse: %+v", got["studio"])
	}
	if got["scout"].Action != "reuse" || got["scout"].ExistingID != "scout-session-1" {
		t.Fatalf("scout reuse: %+v", got["scout"])
	}
}

func TestEmbeddedTemplatesFromAnyCwd(t *testing.T) {
	emptyRoot := t.TempDir()
	t.Setenv("SSRAM_ROOT", emptyRoot)
	wd, err := os.Getwd()
	if err != nil {
		t.Fatal(err)
	}
	tmp := t.TempDir()
	if err := os.Chdir(tmp); err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { _ = os.Chdir(wd) })

	dir := filepath.Join(tmp, "portable")
	res, err := Run(Options{ProjectDir: dir})
	if err != nil {
		t.Fatal(err)
	}
	bible, err := os.ReadFile(filepath.Join(dir, "BIBLE.md"))
	if err != nil {
		t.Fatal(err)
	}
	if !strings.Contains(string(bible), "Shared Folder Contract") {
		t.Fatalf("embedded BIBLE missing contract: %s", bible)
	}
	state, err := os.ReadFile(filepath.Join(dir, "STATE.json"))
	if err != nil {
		t.Fatal(err)
	}
	if !strings.Contains(string(state), `"sessions"`) {
		t.Fatalf("embedded STATE missing sessions: %s", state)
	}
	if res.Sessions[0].Action != "spawn" || res.Sessions[1].Action != "spawn" {
		t.Fatalf("expected spawn: %+v", res.Sessions)
	}
}

func TestArchetypeScaffoldsAndValidation(t *testing.T) {
	t.Setenv("SSRAM_ROOT", t.TempDir()) // force embedded templates
	for _, tc := range []struct {
		archetype  string
		bibleCheck string
		stateCheck string
	}{
		{ArchetypeVirtualIP, "5-View Turnaround", `"archetype": "virtual-ip"`},
		{ArchetypeStoryCommerce, "ssram story-plan", `"archetype": "story-commerce"`},
	} {
		dir := filepath.Join(t.TempDir(), tc.archetype)
		res, err := Run(Options{ProjectDir: dir, ProjectName: "Test " + tc.archetype, Archetype: tc.archetype})
		if err != nil {
			t.Fatalf("%s: %v", tc.archetype, err)
		}
		if res.Archetype != tc.archetype {
			t.Fatalf("got archetype %q, want %q", res.Archetype, tc.archetype)
		}
		bible, err := os.ReadFile(filepath.Join(dir, "BIBLE.md"))
		if err != nil || !strings.Contains(string(bible), tc.bibleCheck) {
			t.Fatalf("%s BIBLE missing %q", tc.archetype, tc.bibleCheck)
		}
		state, err := os.ReadFile(filepath.Join(dir, "STATE.json"))
		if err != nil || !strings.Contains(string(state), tc.stateCheck) {
			t.Fatalf("%s STATE missing %q", tc.archetype, tc.stateCheck)
		}
	}

	badDir := filepath.Join(t.TempDir(), "bad")
	if _, err := Run(Options{ProjectDir: badDir, Archetype: "unknown-mode"}); err == nil {
		t.Fatal("invalid archetype must fail")
	}
	if _, err := os.Stat(badDir); !os.IsNotExist(err) {
		t.Fatal("invalid archetype must not create project directory")
	}
}

func TestBrandLeakFreeGeneratedOutput(t *testing.T) {
	t.Setenv("SSRAM_ROOT", repoRoot(t))
	dir := filepath.Join(t.TempDir(), "generic")
	res, err := Run(Options{ProjectDir: dir, ProjectName: "Generic Project"})
	if err != nil {
		t.Fatal(err)
	}
	var blob strings.Builder
	blob.WriteString(FormatHuman(res))
	raw, _ := json.Marshal(res)
	blob.Write(raw)
	for _, name := range []string{"BIBLE.md", "STATE.json"} {
		body, err := os.ReadFile(filepath.Join(dir, name))
		if err != nil {
			t.Fatal(err)
		}
		blob.Write(body)
	}
	text := strings.ToLower(blob.String())
	for _, leak := range []string{"@studiozxz", "studiozxz", "clara", "vivienne", "julian", "fahmi", "146805480"} {
		if strings.Contains(text, leak) {
			t.Fatalf("brand leak %q in generated setup output", leak)
		}
	}
}
