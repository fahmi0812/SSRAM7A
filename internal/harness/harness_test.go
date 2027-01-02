package harness

import (
	"encoding/json"
	"os"
	"path/filepath"
	"runtime"
	"strings"
	"testing"
)

func TestMain(m *testing.M) {
	dir, err := os.MkdirTemp("", "ssram-harness-test-")
	if err != nil {
		panic(err)
	}
	emptyPlugins := filepath.Join(dir, "gemini-plugins")
	_ = os.MkdirAll(emptyPlugins, 0o755)
	_ = os.Setenv("SSRAM_DATA_DIR", dir)
	_ = os.Setenv("SSRAM_GEMINI_SKILLS_JSON", filepath.Join(dir, "gemini-skills.json"))
	_ = os.Setenv("SSRAM_GEMINI_PLUGINS_DIR", emptyPlugins)
	_ = os.Setenv("SSRAM_UPCOMPUTER_SKILL_DIRS", strings.Join([]string{
		filepath.Join(dir, "agents-skills"),
		filepath.Join(dir, "claude-skills"),
	}, string(os.PathListSeparator)))
	code := m.Run()
	_ = os.RemoveAll(dir)
	os.Exit(code)
}

func root(t *testing.T) string {
	t.Helper()
	_, file, _, _ := runtime.Caller(0)
	return filepath.Clean(filepath.Join(filepath.Dir(file), "..", ".."))
}

func TestInstallAllHarnessesAndMuseBudget(t *testing.T) {
	t.Setenv("SSRAM_UPCOMPUTER_NO_APPLY", "1")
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
		} else if target == "grokbot" {
			if _, err := os.Stat(filepath.Join(dir, "grokbot.json")); err != nil {
				t.Fatal(err)
			}
			if _, err := os.Stat(filepath.Join(dir, "engines.json")); err != nil {
				t.Fatal(err)
			}
			raw, err := os.ReadFile(filepath.Join(dir, "AGENTS.md"))
			if err != nil {
				t.Fatal(err)
			}
			body := string(raw)
			if !strings.Contains(body, "ssram route") || !strings.Contains(body, "html-motion") || !strings.Contains(body, "Kredit API") {
				t.Fatalf("grokbot AGENTS.md missing engines/route: %s", raw)
			}
			if !strings.Contains(body, "Trend Scout") || !strings.Contains(body, "/workspace/ai-influencer/") {
				t.Fatalf("grokbot AGENTS.md missing current bot wiring: %s", raw)
			}
			if strings.Contains(body, "SIAB Engineer") {
				t.Fatalf("grokbot AGENTS.md still lists SIAB Engineer: %s", raw)
			}
			for _, bot := range []string{"Trend Scout", "Persona Studio", "Publisher", "Stack Engineer", "dr eggbot"} {
				if !strings.Contains(body, bot) {
					t.Fatalf("grokbot AGENTS.md missing bot %s: %s", bot, raw)
				}
			}
			if _, err := os.Stat(filepath.Join(dir, "skills", "elevenlabs-creative-ssram", "SKILL.md")); err != nil {
				t.Fatal("grokbot missing elevenlabs-creative-ssram")
			}
			if _, err := os.Stat(filepath.Join(dir, "skills", "html-motion-studio", "SKILL.md")); err != nil {
				t.Fatal("grokbot missing html-motion-studio")
			}
			if _, err := os.Stat(filepath.Join(dir, "skills", "google-video-studio", "SKILL.md")); err != nil {
				t.Fatal("grokbot missing google-video-studio")
			}
			if _, err := os.Stat(filepath.Join(dir, "skills", "browser-video-studio", "SKILL.md")); err != nil {
				t.Fatal("grokbot missing browser-video-studio")
			}
			if _, err := os.Stat(filepath.Join(dir, "skills", "microdrama-studio", "SKILL.md")); err != nil {
				t.Fatal("grokbot missing microdrama-studio")
			}
			if !strings.Contains(body, "drama") || !strings.Contains(body, "OPTICS-01") {
				t.Fatalf("grokbot AGENTS.md missing drama gates: %s", raw)
			}
			for _, gate := range []string{"LOC-01", "ASSET-01", "PROMPT-01", "DRAMA-04"} {
				if !strings.Contains(body, gate) {
					t.Fatalf("grokbot AGENTS.md missing %s: %s", gate, raw)
				}
			}
			cfg, err := os.ReadFile(filepath.Join(dir, "grokbot.json"))
			if err != nil {
				t.Fatal(err)
			}
			if !strings.Contains(string(cfg), "microdrama_gates") || !strings.Contains(string(cfg), "MICRODRAMA-03") {
				t.Fatalf("grokbot.json missing microdrama_gates: %s", cfg)
			}
			if !strings.Contains(string(cfg), "Trend Scout") || !strings.Contains(string(cfg), "/workspace/ai-influencer/") {
				t.Fatalf("grokbot.json missing current bot wiring: %s", cfg)
			}
			if strings.Contains(string(cfg), "SIAB Engineer") {
				t.Fatalf("grokbot.json still lists SIAB Engineer: %s", cfg)
			}
			for _, bot := range []string{"Trend Scout", "Persona Studio", "Publisher", "Stack Engineer", "dr eggbot"} {
				if !strings.Contains(string(cfg), bot) {
					t.Fatalf("grokbot.json missing bot %s: %s", bot, cfg)
				}
			}
			for _, gate := range []string{"LOC-01", "ASSET-01", "PROMPT-01", "DRAMA-04"} {
				if !strings.Contains(string(cfg), gate) {
					t.Fatalf("grokbot.json missing %s: %s", gate, cfg)
				}
			}
		} else if target == "upcomputer" {
			if _, err := os.Stat(filepath.Join(dir, "upcomputer.json")); err != nil {
				t.Fatal(err)
			}
			if _, err := os.Stat(filepath.Join(dir, "setup-prompt.md")); err != nil {
				t.Fatal(err)
			}
			if _, err := os.Stat(filepath.Join(dir, "skills", "ssram", "SKILL.md")); err != nil {
				t.Fatalf("upcomputer creator pack missing skills/ssram/SKILL.md: %v", err)
			}
			if _, err := os.Stat(filepath.Join(dir, "skills", "lumitome")); err == nil {
				t.Fatalf("upcomputer creator pack should not create skills/lumitome")
			}
			entries, err := os.ReadDir(filepath.Join(dir, "skills"))
			if err != nil {
				t.Fatal(err)
			}
			if len(entries) != 1 {
				t.Fatalf("upcomputer creator pack should only create 1 entrypoint skill, got %d", len(entries))
			}
			var mf UpcomputerManifest
			rawMf, err := os.ReadFile(filepath.Join(dir, "upcomputer.json"))
			if err != nil {
				t.Fatal(err)
			}
			if err := json.Unmarshal(rawMf, &mf); err != nil {
				t.Fatal(err)
			}
			if len(mf.ManagedSkillPaths) != 2 {
				t.Fatalf("upcomputer creator pack want 2 managed skill paths (entrypoint + creator pack), got %+v", mf.ManagedSkillPaths)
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
		raw, err := os.ReadFile(filepath.Join(dir, "AGENTS.md"))
		if err != nil {
			t.Fatalf("%s AGENTS.md: %v", target, err)
		}
		body := string(raw)
		if !strings.Contains(body, "preset") || !strings.Contains(body, "drama") {
			t.Fatalf("%s AGENTS.md missing preset/drama guidance: %s", target, raw)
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

func TestMuseSourceBudgetsAndFrontmatter(t *testing.T) {
	r := root(t)
	agents := MuseAgents()
	if len([]byte(agents)) > 1550 {
		t.Fatalf("AGENTS.md %d B exceeds 1550", len([]byte(agents)))
	}
	if 1600-len([]byte(agents)) < 50 {
		t.Fatalf("AGENTS.md headroom %d < 50", 1600-len([]byte(agents)))
	}
	if !strings.Contains(agents, "Brain: ssram brain seed|move") {
		t.Fatal("AGENTS.md missing Brain rule")
	}
	for _, needle := range []string{"preset", "drama", "PRESET-01", "format_mode", "list|show|suggest", "--combo|--look", "/setup", "setup", "ssram setup"} {
		if !strings.Contains(agents, needle) {
			t.Fatalf("AGENTS.md missing %s", needle)
		}
	}
	rep := SourceBudget(r)
	if !rep.OK {
		t.Fatalf("%+v", rep)
	}
	cat, err := loadCatalog(r)
	if err != nil {
		t.Fatal(err)
	}
	over := 0
	for _, s := range cat.Skills {
		if !s.MuseEligible {
			continue
		}
		body, err := readSkill(r, s)
		if err != nil {
			t.Fatal(err)
		}
		n, err := frontmatterBytes(body)
		if err != nil {
			t.Fatalf("%s: %v", s.ID, err)
		}
		if n > 140 {
			over++
		}
	}
	if over > 0 && (4800-rep.FrontmatterBytes) < 500 {
		t.Fatalf("muse frontmatter over 140 B on %d skills and aggregate headroom %d < 500", over, 4800-rep.FrontmatterBytes)
	}
}

func TestGrokbotInstallDoesNotAffectMuseBudget(t *testing.T) {
	r := root(t)
	base := t.TempDir()
	grok := filepath.Join(base, "grokbot")
	muse := filepath.Join(base, "muse")
	if err := Install(Options{Root: r, Target: "grokbot", Pack: "creator", Dir: grok}); err != nil {
		t.Fatal(err)
	}
	if err := Install(Options{Root: r, Target: "muse", Pack: "creator", Dir: muse}); err != nil {
		t.Fatal(err)
	}
	rep := ValidateMuseDir(muse)
	if !rep.OK {
		t.Fatalf("muse budget after grokbot install: %+v", rep)
	}
	if rep.AgentsBytes >= 1600 {
		t.Fatalf("AGENTS.md %d exceeds 1600", rep.AgentsBytes)
	}
	if 1600-rep.AgentsBytes < 50 {
		t.Fatalf("AGENTS.md headroom %d < 50", 1600-rep.AgentsBytes)
	}
	if _, err := os.Stat(filepath.Join(muse, "custom-skills", "elevenlabs-creative-ssram", "SKILL.md")); err == nil {
		t.Fatal("muse must not install grokbot-only elevenlabs skill")
	}
	if _, err := os.Stat(filepath.Join(muse, "custom-skills", "html-motion-studio", "SKILL.md")); err == nil {
		t.Fatal("muse must not install grokbot-only html-motion skill")
	}
	if _, err := os.Stat(filepath.Join(muse, "custom-skills", "google-video-studio", "SKILL.md")); err == nil {
		t.Fatal("muse must not install grokbot-only google-video skill")
	}
	if _, err := os.Stat(filepath.Join(muse, "custom-skills", "microdrama-studio", "SKILL.md")); err == nil {
		t.Fatal("muse must not install grokbot-only microdrama skill")
	}
	if _, err := os.Stat(filepath.Join(muse, "custom-skills", "browser-video-studio", "SKILL.md")); err != nil {
		t.Fatal("muse must install browser-video-studio")
	}
	src := SourceBudget(r)
	if src.AgentsBytes >= 1600 {
		t.Fatalf("source AGENTS.md %d exceeds 1600", src.AgentsBytes)
	}
	if 1600-src.AgentsBytes < 50 {
		t.Fatalf("source AGENTS.md headroom %d < 50", 1600-src.AgentsBytes)
	}
	if src.FrontmatterBytes >= 4800 {
		t.Fatalf("frontmatter %d", src.FrontmatterBytes)
	}
	if src.SkillCount != 23 {
		t.Fatalf("muse skill_count %d, want 23", src.SkillCount)
	}
}

func TestCompiledHarnessesIncludePresetAndDrama(t *testing.T) {
	t.Setenv("SSRAM_UPCOMPUTER_NO_APPLY", "1")
	r := root(t)
	base := t.TempDir()
	for _, target := range Targets {
		dir := filepath.Join(base, target)
		if err := Install(Options{Root: r, Target: target, Pack: "creator", Dir: dir}); err != nil {
			t.Fatalf("%s: %v", target, err)
		}
		raw, err := os.ReadFile(filepath.Join(dir, "AGENTS.md"))
		if err != nil {
			t.Fatalf("%s AGENTS.md: %v", target, err)
		}
		body := string(raw)
		if !strings.Contains(body, "preset") || !strings.Contains(body, "drama") {
			t.Fatalf("%s AGENTS.md missing preset/drama guidance: %s", target, raw)
		}
		if !strings.Contains(body, "setup") {
			t.Fatalf("%s AGENTS.md missing setup guidance: %s", target, raw)
		}
		if target == "muse" {
			rep := ValidateMuseDir(dir)
			if !rep.OK {
				t.Fatalf("muse ValidateMuseDir: %+v", rep)
			}
			src := SourceBudget(r)
			if !src.OK {
				t.Fatalf("muse SourceBudget: %+v", src)
			}
			if src.AgentsBytes >= 1600 {
				t.Fatalf("muse AGENTS.md %d B exceeds 1600", src.AgentsBytes)
			}
			if 1600-src.AgentsBytes < 50 {
				t.Fatalf("muse AGENTS.md headroom %d < 50", 1600-src.AgentsBytes)
			}
		}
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

func TestInstallUpcomputerPacksPortabilityAndDrift(t *testing.T) {
	t.Setenv("SSRAM_UPCOMPUTER_NO_APPLY", "1")
	r := root(t)
	t.Setenv("SSRAM_DATA_DIR", t.TempDir())

	cases := []struct {
		pack        string
		wantCreator bool
		wantDev     bool
	}{
		{"full", true, true},
		{"creator", true, false},
		{"3d", true, false},
		{"trend", true, false},
		{"dev", false, true},
	}

	for _, tc := range cases {
		caseTmp := t.TempDir()
		dir := filepath.Join(caseTmp, tc.pack)
		skillsJSON := filepath.Join(caseTmp, "skills.json")
		var out strings.Builder
		if err := Install(Options{Root: r, Target: "upcomputer", Pack: tc.pack, Dir: dir, GeminiSkillsConfigPath: skillsJSON, Stdout: &out}); err != nil {
			t.Fatalf("pack=%s install failed: %v", tc.pack, err)
		}
		var mf UpcomputerManifest
		rawMf, err := os.ReadFile(filepath.Join(dir, "upcomputer.json"))
		if err != nil {
			t.Fatalf("pack=%s missing upcomputer.json: %v", tc.pack, err)
		}
		if err := json.Unmarshal(rawMf, &mf); err != nil {
			t.Fatalf("pack=%s invalid upcomputer.json: %v", tc.pack, err)
		}
		wantManaged := 1 + len(packList(tc.pack))
		if len(mf.ManagedSkillPaths) != wantManaged {
			t.Fatalf("pack=%s managed_skill_paths=%d (%+v), want %d", tc.pack, len(mf.ManagedSkillPaths), mf.ManagedSkillPaths, wantManaged)
		}
		promptRaw, err := os.ReadFile(filepath.Join(dir, "setup-prompt.md"))
		if err != nil {
			t.Fatalf("pack=%s missing setup-prompt.md: %v", tc.pack, err)
		}
		prompt := string(promptRaw)
		if strings.Contains(prompt, r) || strings.Contains(prompt, "Downloads") || strings.Contains(prompt, "~/.local/bin/ssram") {
			t.Fatalf("pack=%s setup-prompt.md leaked host-specific path", tc.pack)
		}
		if tc.wantCreator != strings.Contains(prompt, "ssram-planner") {
			t.Fatalf("pack=%s wantCreator=%v mismatch", tc.pack, tc.wantCreator)
		}
		if tc.wantDev != strings.Contains(prompt, "lumi-thinking") {
			t.Fatalf("pack=%s wantDev=%v mismatch", tc.pack, tc.wantDev)
		}
		for _, banned := range []string{
			"lumi low",
			"lumi normal",
			"lumi medium",
			"lumi high",
			"lumi ultra",
			"5-tier",
			"preset table",
			"gemini-4-neon",
			"gemini-4-carbon",
			"grok-4.7",
		} {
			if strings.Contains(prompt, banned) {
				t.Fatalf("pack=%s setup-prompt.md must not contain %q", tc.pack, banned)
			}
		}
		if tc.wantDev {
			for _, want := range []string{
				"lumi-thinking",
				"lumi-search",
				"lumi-builder",
				"lumi-reviewer",
				"REMOVE any existing `<!-- LUMITOME_UPCOMPUTER_BEGIN",
			} {
				if !strings.Contains(prompt, want) {
					t.Fatalf("pack=%s setup-prompt.md missing expected dev directive %q", tc.pack, want)
				}
			}
		} else if strings.Contains(prompt, "LUMITOME_UPCOMPUTER") {
			t.Fatalf("pack=%s non-dev setup-prompt.md must not reference LUMITOME_UPCOMPUTER", tc.pack)
		}
		if !strings.Contains(out.String(), "changed=true") {
			t.Fatalf("pack=%s first install should report changed=true: %s", tc.pack, out.String())
		}

		// Re-install with identical pack must report changed=false (no drift spam)
		out.Reset()
		if err := Install(Options{Root: r, Target: "upcomputer", Pack: tc.pack, Dir: dir, GeminiSkillsConfigPath: skillsJSON, Stdout: &out}); err != nil {
			t.Fatalf("pack=%s second install failed: %v", tc.pack, err)
		}
		if !strings.Contains(out.String(), "changed=false") {
			t.Fatalf("pack=%s identical re-install should report changed=false: %s", tc.pack, out.String())
		}
	}

	// Verify DetectInstalled and ResyncInstalled work cleanly for upcomputer
	found := DetectInstalled()
	hasUp := false
	for _, rec := range found {
		if rec.Target == "upcomputer" {
			hasUp = true
			break
		}
	}
	if !hasUp {
		t.Fatalf("DetectInstalled did not find upcomputer: %+v", found)
	}
}

func TestUpcomputerSkillsBridgeMergePruneAndFailClosed(t *testing.T) {
	t.Setenv("SSRAM_UPCOMPUTER_NO_APPLY", "1")
	r := root(t)
	tmp := t.TempDir()
	t.Setenv("SSRAM_DATA_DIR", filepath.Join(tmp, "data"))
	skillsJSON := filepath.Join(tmp, "gemini", "config", "skills.json")

	// Seed existing user skills.json with unknown top-level key, inherits, and user entry with exclude.
	if err := os.MkdirAll(filepath.Dir(skillsJSON), 0o755); err != nil {
		t.Fatal(err)
	}
	seed := `{
  "$schema": "https://example.invalid/skills.schema.json",
  "inherits": [{"path": "/tmp/user-shared-skills.json"}],
  "entries": [
    {"path": "/tmp/my-custom-skills", "exclude": ["draft-skill"]}
  ]
}
`
	if err := os.WriteFile(skillsJSON, []byte(seed), 0o644); err != nil {
		t.Fatal(err)
	}

	dir := filepath.Join(tmp, "upcomputer-a")
	// 1. Dry-run must not write skills/ or mutate skills.json.
	if err := Install(Options{Root: r, Target: "upcomputer", Pack: "full", Dir: dir, GeminiSkillsConfigPath: skillsJSON, DryRun: true}); err != nil {
		t.Fatalf("dry-run failed: %v", err)
	}
	if _, err := os.Stat(dir); err == nil {
		t.Fatalf("dry-run should not create %s", dir)
	}
	afterDry, _ := os.ReadFile(skillsJSON)
	if string(afterDry) != seed {
		t.Fatalf("dry-run modified skills.json")
	}

	// 2. Full pack creates both ssram and lumitome entry skills and merges cleanly into skills.json
	//    with <absDir>/skills first followed by all 4 pack skill directories (with exclude on dev only).
	if err := Install(Options{Root: r, Target: "upcomputer", Pack: "full", Dir: dir, GeminiSkillsConfigPath: skillsJSON}); err != nil {
		t.Fatalf("full install failed: %v", err)
	}
	for _, id := range []string{"ssram", "lumitome"} {
		if _, err := os.Stat(filepath.Join(dir, "skills", id, "SKILL.md")); err != nil {
			t.Fatalf("full pack missing %s/SKILL.md: %v", id, err)
		}
	}

	readSkillsJSON := func() (map[string]json.RawMessage, []map[string]any) {
		t.Helper()
		raw, err := os.ReadFile(skillsJSON)
		if err != nil {
			t.Fatal(err)
		}
		var doc map[string]json.RawMessage
		if err := json.Unmarshal(raw, &doc); err != nil {
			t.Fatalf("invalid skills.json: %v\n%s", err, raw)
		}
		var entries []map[string]any
		if err := json.Unmarshal(doc["entries"], &entries); err != nil {
			t.Fatalf("invalid entries: %v", err)
		}
		return doc, entries
	}

	absRoot, err := canonicalDir(r)
	if err != nil {
		t.Fatal(err)
	}
	absDir, err := canonicalDir(dir)
	if err != nil {
		t.Fatal(err)
	}

	doc, entries := readSkillsJSON()
	if string(doc["$schema"]) != `"https://example.invalid/skills.schema.json"` {
		t.Fatalf("lost unknown top-level $schema key: %s", doc["$schema"])
	}
	if !strings.Contains(string(doc["inherits"]), "/tmp/user-shared-skills.json") {
		t.Fatalf("lost inherits key: %s", doc["inherits"])
	}
	// 1 user entry + 1 entrypoint skills dir + 4 pack dirs = 6 entries
	if len(entries) != 6 {
		t.Fatalf("want 6 entries (user + entrypoint + 4 packs), got %d: %+v", len(entries), entries)
	}
	if entries[0]["path"] != "/tmp/my-custom-skills" {
		t.Fatalf("user entry altered: %+v", entries[0])
	}
	wantFullPaths := []string{
		filepath.Join(absDir, "skills"),
		filepath.Join(absRoot, "packs", "creator", "skills"),
		filepath.Join(absRoot, "packs", "dev", "skills"),
		filepath.Join(absRoot, "packs", "3d", "skills"),
		filepath.Join(absRoot, "packs", "trend", "skills"),
	}
	for i, want := range wantFullPaths {
		got := entries[i+1]
		if got["path"] != want {
			t.Fatalf("entry[%d] path=%v, want %s", i+1, got["path"], want)
		}
		_, hasExclude := got["exclude"]
		if strings.HasSuffix(want, filepath.Join("packs", "dev", "skills")) {
			if !hasExclude {
				t.Fatalf("dev pack entry missing exclude list: %+v", got)
			}
			excl, _ := got["exclude"].([]any)
			if len(excl) != len(upcomputerDevExcludedSkills) {
				t.Fatalf("dev pack exclude len=%d, want %d: %+v", len(excl), len(upcomputerDevExcludedSkills), excl)
			}
		} else if hasExclude {
			t.Fatalf("non-dev entry should omit exclude key: %+v", got)
		}
	}

	// 3. Pack downgrade full -> creator removes lumitome and prunes dev/3d/trend from skills.json.
	if err := Install(Options{Root: r, Target: "upcomputer", Pack: "creator", Dir: dir, GeminiSkillsConfigPath: skillsJSON}); err != nil {
		t.Fatalf("creator install failed: %v", err)
	}
	if _, err := os.Stat(filepath.Join(dir, "skills", "ssram", "SKILL.md")); err != nil {
		t.Fatalf("creator pack missing ssram: %v", err)
	}
	if _, err := os.Stat(filepath.Join(dir, "skills", "lumitome")); err == nil {
		t.Fatalf("creator pack should remove stale lumitome dir")
	}
	_, entries = readSkillsJSON()
	if len(entries) != 3 {
		t.Fatalf("creator switch should have 3 entries (user + entrypoint + creator), got %d: %+v", len(entries), entries)
	}

	// 4. Pack switch creator -> dev removes ssram, creates lumitome, prunes creator, adds dev with exclude.
	if err := Install(Options{Root: r, Target: "upcomputer", Pack: "dev", Dir: dir, GeminiSkillsConfigPath: skillsJSON}); err != nil {
		t.Fatalf("dev install failed: %v", err)
	}
	if _, err := os.Stat(filepath.Join(dir, "skills", "lumitome", "SKILL.md")); err != nil {
		t.Fatalf("dev pack missing lumitome: %v", err)
	}
	if _, err := os.Stat(filepath.Join(dir, "skills", "ssram")); err == nil {
		t.Fatalf("dev pack should remove stale ssram dir")
	}
	_, entries = readSkillsJSON()
	if len(entries) != 3 {
		t.Fatalf("dev switch should have 3 entries (user + entrypoint + dev), got %d: %+v", len(entries), entries)
	}
	if _, hasExclude := entries[2]["exclude"]; !hasExclude {
		t.Fatalf("dev pack entry missing exclude after switch: %+v", entries[2])
	}

	// 5. Repo move (rootA -> rootB) prunes old rootA pack paths cleanly, and relative opt.Root normalizes to abs path.
	rootB := filepath.Join(tmp, "repo-moved")
	if err := os.MkdirAll(filepath.Join(rootB, "registry"), 0o755); err != nil {
		t.Fatal(err)
	}
	catRaw, err := os.ReadFile(filepath.Join(r, "registry", "catalog.json"))
	if err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(rootB, "registry", "catalog.json"), catRaw, 0o644); err != nil {
		t.Fatal(err)
	}
	if err := os.MkdirAll(filepath.Join(rootB, "packs", "dev", "skills"), 0o755); err != nil {
		t.Fatal(err)
	}
	wd, err := os.Getwd()
	if err != nil {
		t.Fatal(err)
	}
	relRootB, err := filepath.Rel(wd, rootB)
	if err != nil {
		relRootB = rootB
	}
	if err := Install(Options{Root: relRootB, Target: "upcomputer", Pack: "dev", Dir: dir, GeminiSkillsConfigPath: skillsJSON}); err != nil {
		t.Fatalf("repo-move install failed: %v", err)
	}
	absRootB, err := canonicalDir(rootB)
	if err != nil {
		t.Fatal(err)
	}
	_, entries = readSkillsJSON()
	if len(entries) != 3 {
		t.Fatalf("repo move should keep 3 entries (old root pruned), got %d: %+v", len(entries), entries)
	}
	wantMovedDev := filepath.Join(absRootB, "packs", "dev", "skills")
	if entries[2]["path"] != wantMovedDev || !filepath.IsAbs(entries[2]["path"].(string)) {
		t.Fatalf("repo move path=%v, want abs %s", entries[2]["path"], wantMovedDev)
	}

	// 6. Corrupt skills.json must fail-closed without overwriting.
	corrupt := "{not valid json"
	if err := os.WriteFile(skillsJSON, []byte(corrupt), 0o644); err != nil {
		t.Fatal(err)
	}
	if err := Install(Options{Root: r, Target: "upcomputer", Pack: "full", Dir: dir, GeminiSkillsConfigPath: skillsJSON}); err == nil {
		t.Fatalf("expected error on corrupt skills.json, got nil")
	}
	afterCorrupt, _ := os.ReadFile(skillsJSON)
	if string(afterCorrupt) != corrupt {
		t.Fatalf("corrupt skills.json was overwritten!")
	}
}

func TestUpcomputerMultiProviderSymlinksAndSiblingPlugins(t *testing.T) {
	t.Setenv("SSRAM_UPCOMPUTER_NO_APPLY", "1")
	r := root(t)
	tmp := t.TempDir()
	t.Setenv("SSRAM_DATA_DIR", filepath.Join(tmp, "data"))

	geminiCfgDir := filepath.Join(tmp, "gemini", "config")
	pluginsDir := filepath.Join(geminiCfgDir, "plugins")
	skillsJSON := filepath.Join(geminiCfgDir, "skills.json")
	agentsSkills := filepath.Join(tmp, "agents", "skills")
	claudeSkills := filepath.Join(tmp, "claude", "skills")
	dir := filepath.Join(tmp, "upcomputer")

	// Seed config.json disabling "disabled-pref" and leaving "egm" enabled.
	if err := os.MkdirAll(pluginsDir, 0o755); err != nil {
		t.Fatal(err)
	}
	cfgJSON := `{"plugins":{"disabled-pref":{"enabled":false},"egm":{"enabled":true}}}`
	if err := os.WriteFile(filepath.Join(geminiCfgDir, "config.json"), []byte(cfgJSON), 0o644); err != nil {
		t.Fatal(err)
	}

	writePlugin := func(name, manifestRel, manifestBody, skillID string) {
		pDir := filepath.Join(pluginsDir, name)
		mp := filepath.Join(pDir, manifestRel)
		if err := os.MkdirAll(filepath.Dir(mp), 0o755); err != nil {
			t.Fatal(err)
		}
		if err := os.WriteFile(mp, []byte(manifestBody), 0o644); err != nil {
			t.Fatal(err)
		}
		sDir := filepath.Join(pDir, "skills", skillID)
		if err := os.MkdirAll(sDir, 0o755); err != nil {
			t.Fatal(err)
		}
		if err := os.WriteFile(filepath.Join(sDir, "SKILL.md"), []byte("---\nname: "+skillID+"\n---\n"), 0o644); err != nil {
			t.Fatal(err)
		}
	}

	writePlugin("egm", ".antigravity-plugin/plugin.json", `{"name":"egm"}`, "egm-review")
	writePlugin("disabled-pref", "plugin.json", `{"name":"disabled-pref"}`, "should-not-link")
	writePlugin("disabled-manifest", "plugin.json", `{"name":"disabled-manifest","disabled":true}`, "manifest-disabled-skill")
	writePlugin("ssram7a", "plugin.json", `{"name":"ssram7a"}`, "ssram-dup")

	// Seed a real user directory in agentsSkills/ssram to verify we NEVER overwrite real user dirs.
	userRealDir := filepath.Join(agentsSkills, "ssram")
	if err := os.MkdirAll(userRealDir, 0o755); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(userRealDir, "USER_KEEP.txt"), []byte("keep"), 0o644); err != nil {
		t.Fatal(err)
	}

	opt := Options{
		Root:                   r,
		Target:                 "upcomputer",
		Pack:                   "dev",
		Dir:                    dir,
		GeminiSkillsConfigPath: skillsJSON,
		GeminiPluginsDir:       pluginsDir,
		ProviderSkillDirs:      []string{agentsSkills, claudeSkills},
	}
	if err := Install(opt); err != nil {
		t.Fatalf("install failed: %v", err)
	}

	// Verify egm-review is linked in both agentsSkills and claudeSkills, while disabled plugins and lumitome-normal are excluded.
	for _, providerDir := range []string{agentsSkills, claudeSkills} {
		for _, want := range []string{"lumitome", "egm-review", "loopdesign"} {
			lp := filepath.Join(providerDir, want)
			info, err := os.Lstat(lp)
			if err != nil {
				t.Fatalf("%s missing %s: %v", providerDir, want, err)
			}
			if info.Mode()&os.ModeSymlink == 0 {
				t.Fatalf("%s/%s is not a symlink", providerDir, want)
			}
		}
		for _, banned := range []string{"should-not-link", "manifest-disabled-skill", "ssram-dup", "lumitome-normal"} {
			if _, err := os.Lstat(filepath.Join(providerDir, banned)); err == nil {
				t.Fatalf("%s must not link %s", providerDir, banned)
			}
		}
	}

	// User's real directory in agentsSkills/ssram must be completely untouched.
	if _, err := os.Stat(filepath.Join(userRealDir, "USER_KEEP.txt")); err != nil {
		t.Fatalf("user real dir was clobbered: %v", err)
	}

	// Remove egm plugin (creating a dangling symlink) and re-install -> stale symlink must be pruned cleanly.
	if err := os.RemoveAll(filepath.Join(pluginsDir, "egm")); err != nil {
		t.Fatal(err)
	}
	if err := Install(opt); err != nil {
		t.Fatalf("re-install after plugin removal failed: %v", err)
	}
	for _, providerDir := range []string{agentsSkills, claudeSkills} {
		if _, err := os.Lstat(filepath.Join(providerDir, "egm-review")); !os.IsNotExist(err) {
			t.Fatalf("dangling egm-review symlink in %s was not pruned", providerDir)
		}
	}
}
