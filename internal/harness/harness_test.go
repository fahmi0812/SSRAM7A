package harness

import (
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
	_ = os.Setenv("SSRAM_DATA_DIR", dir)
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
			if _, err := os.Stat(filepath.Join(dir, "skills")); err == nil {
				t.Fatalf("upcomputer should not duplicate skills/ directory on disk")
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
		dir := filepath.Join(t.TempDir(), tc.pack)
		var out strings.Builder
		if err := Install(Options{Root: r, Target: "upcomputer", Pack: tc.pack, Dir: dir, Stdout: &out}); err != nil {
			t.Fatalf("pack=%s install failed: %v", tc.pack, err)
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
		if err := Install(Options{Root: r, Target: "upcomputer", Pack: tc.pack, Dir: dir, Stdout: &out}); err != nil {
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
