package harness

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"strings"

	"github.com/fahmi0812/SSRAM7A/internal/paths"
	"github.com/fahmi0812/SSRAM7A/internal/pstack"
	"github.com/fahmi0812/SSRAM7A/internal/router"
)

// Options control install.
type Options struct {
	Root        string
	Target      string
	Pack        string
	Dir         string
	ProfilesDir string
	DryRun      bool
	Stdout      io.Writer
}

func defaultDir(target string) string {
	home, _ := os.UserHomeDir()
	switch target {
	case "muse":
		return filepath.Join(home, ".ssram", "harness", "muse")
	case "antigravity":
		return filepath.Join(home, ".gemini", "config", "plugins", "ssram7a")
	case "claude":
		return filepath.Join(home, ".claude", "ssram7a")
	case "cursor":
		return filepath.Join(home, ".cursor", "ssram7a")
	case "codex":
		return filepath.Join(home, ".codex", "ssram7a")
	case "opencode":
		return filepath.Join(home, ".opencode", "ssram7a")
	case "gemini":
		return filepath.Join(home, ".gemini", "ssram7a")
	case "grokbot":
		return filepath.Join(home, ".ssram", "harness", "grokbot")
	case "upcomputer":
		return filepath.Join(paths.DataDir(), "harness", "upcomputer")
	}
	return filepath.Join(home, ".ssram", "harness", target)
}

func writeFile(path, body string, dry bool) error {
	if dry {
		return nil
	}
	if err := os.MkdirAll(filepath.Dir(path), 0o755); err != nil {
		return err
	}
	return os.WriteFile(path, []byte(body), 0o644)
}

func copyTree(src, dst string, dry bool) error {
	return filepath.Walk(src, func(path string, info os.FileInfo, err error) error {
		if err != nil {
			return err
		}
		rel, err := filepath.Rel(src, path)
		if err != nil {
			return err
		}
		target := filepath.Join(dst, rel)
		if info.IsDir() {
			if dry {
				return nil
			}
			return os.MkdirAll(target, 0o755)
		}
		if dry {
			return nil
		}
		in, err := os.ReadFile(path)
		if err != nil {
			return err
		}
		if err := os.MkdirAll(filepath.Dir(target), 0o755); err != nil {
			return err
		}
		return os.WriteFile(target, in, info.Mode())
	})
}

// Install compiles and writes a harness pack.
func Install(opt Options) error {
	if !ValidTarget(opt.Target) {
		return fmt.Errorf("unknown target %q", opt.Target)
	}
	if !ValidPack(opt.Pack) {
		return fmt.Errorf("unknown pack %q", opt.Pack)
	}
	if opt.Target == "all" {
		for _, t := range Targets {
			sub := opt
			sub.Target = t
			if opt.Dir != "" {
				sub.Dir = filepath.Join(opt.Dir, t)
			} else {
				sub.Dir = ""
			}
			if err := Install(sub); err != nil {
				return err
			}
		}
		return nil
	}
	if opt.Dir == "" {
		opt.Dir = defaultDir(opt.Target)
	}
	cat, err := loadCatalog(opt.Root)
	if err != nil {
		return err
	}
	skills := skillsForPack(cat, opt.Pack)
	if opt.Target == "muse" {
		skills = museEligible(skills)
	}
	logf := func(format string, args ...any) {
		if opt.Stdout != nil {
			fmt.Fprintf(opt.Stdout, format, args...)
		}
	}
	logf("install target=%s pack=%s dir=%s dry_run=%v\n", opt.Target, opt.Pack, opt.Dir, opt.DryRun)

	var errInstall error
	switch opt.Target {
	case "muse":
		errInstall = installMuse(opt, skills, logf)
	case "antigravity":
		errInstall = installAntigravity(opt, skills, logf)
	case "grokbot":
		errInstall = installGrokbot(opt, skills, logf)
	case "upcomputer":
		errInstall = installUpcomputer(opt, skills, logf)
	default:
		errInstall = installUniversal(opt, skills, logf)
	}
	if errInstall != nil {
		return errInstall
	}
	if opt.DryRun {
		return nil
	}
	return RecordInstall(opt.Target, opt.Pack, opt.Dir)
}

func installGrokbot(opt Options, skills []router.Skill, logf func(string, ...any)) error {
	if err := writeFile(filepath.Join(opt.Dir, "AGENTS.md"), grokbotRules(opt.Pack), opt.DryRun); err != nil {
		return err
	}
	if err := writeFile(filepath.Join(opt.Dir, "grokbot.json"), grokbotConfig(opt.Pack), opt.DryRun); err != nil {
		return err
	}
	roles, _ := json.MarshalIndent(pstack.MultiModelRoles("grokbot"), "", "  ")
	if err := writeFile(filepath.Join(opt.Dir, "pstack.json"), string(roles)+"\n", opt.DryRun); err != nil {
		return err
	}
	engines := `{
  "engines": [
    {"id": "ai-video", "cost": "Kredit API / Gratis Kuota Harian/Promo / Gratis Kuota Harian/Promo (Browser)", "providers": ["elevenlabs", "google-omni", "google-veo", "google-flow-free", "google-browser"]},
    {"id": "html-motion", "cost": "Gratis Lokal"},
    {"id": "motion-2d", "cost": "Gratis Lokal"},
    {"id": "photo-motion", "cost": "Gratis Lokal / Ultra-Ringan", "forced_default": false}
  ]
}
`
	if err := writeFile(filepath.Join(opt.Dir, "engines.json"), engines, opt.DryRun); err != nil {
		return err
	}
	for _, s := range skills {
		srcDir := filepath.Dir(filepath.Join(opt.Root, s.Path))
		if err := copyTree(srcDir, filepath.Join(opt.Dir, "skills", s.ID), opt.DryRun); err != nil {
			return err
		}
	}
	logf("grokbot skills installed: %d\n", len(skills))
	return nil
}

func installMuse(opt Options, skills []router.Skill, logf func(string, ...any)) error {
	if err := writeFile(filepath.Join(opt.Dir, "AGENTS.md"), museAgents(), opt.DryRun); err != nil {
		return err
	}
	if err := writeFile(filepath.Join(opt.Dir, "IDENTITY.md"), museIdentity(), opt.DryRun); err != nil {
		return err
	}
	if err := writeFile(filepath.Join(opt.Dir, "autonomy.yaml"), museAutonomy(), opt.DryRun); err != nil {
		return err
	}
	kept := shrinkMuseSkills(opt.Root, skills)
	for _, sk := range kept {
		p := filepath.Join(opt.Dir, "custom-skills", sk.ID, "SKILL.md")
		if err := writeFile(p, sk.Body, opt.DryRun); err != nil {
			return err
		}
	}
	assetsSrc := filepath.Join(opt.Root, "engines", "studio", "assets")
	if st, err := os.Stat(assetsSrc); err == nil && st.IsDir() {
		if err := copyTree(assetsSrc, filepath.Join(opt.Dir, "assets"), opt.DryRun); err != nil {
			return err
		}
	}
	if !opt.DryRun {
		rep := ValidateMuseDir(opt.Dir)
		raw, _ := json.MarshalIndent(rep, "", "  ")
		logf("%s\n", raw)
		if !rep.OK {
			return fmt.Errorf("muse budget failed: %s", strings.Join(rep.Issues, "; "))
		}
	}
	logf("muse skills installed: %d\n", len(kept))
	return nil
}

func installAntigravity(opt Options, skills []router.Skill, logf func(string, ...any)) error {
	if err := writeFile(filepath.Join(opt.Dir, "plugin.json"), antigravityPlugin(opt.Pack), opt.DryRun); err != nil {
		return err
	}
	roles, _ := json.MarshalIndent(pstack.MultiModelRoles("antigravity"), "", "  ")
	if err := writeFile(filepath.Join(opt.Dir, "pstack.json"), string(roles)+"\n", opt.DryRun); err != nil {
		return err
	}
	manifest, err := mcpManifest(opt.Root)
	if err != nil {
		return err
	}
	if err := writeFile(filepath.Join(opt.Dir, "mcp_manifest.json"), manifest, opt.DryRun); err != nil {
		return err
	}
	if err := writeFile(filepath.Join(opt.Dir, "AGENTS.md"), antigravityRules(opt.Pack), opt.DryRun); err != nil {
		return err
	}
	for _, s := range skills {
		body, err := readSkill(opt.Root, s)
		if err != nil {
			return err
		}
		if len(body) > 24*1024 {
			return fmt.Errorf("antigravity skill %s exceeds 24 KB", s.ID)
		}
		srcDir := filepath.Dir(filepath.Join(opt.Root, s.Path))
		dstDir := filepath.Join(opt.Dir, "skills", s.ID)
		if err := copyTree(srcDir, dstDir, opt.DryRun); err != nil {
			return err
		}
	}
	if !opt.DryRun {
		profiles := opt.ProfilesDir
		if profiles == "" {
			profiles = defaultProfilesDir()
		}
		n, err := SyncAntigravityProfiles(opt.Dir, profiles)
		if err != nil {
			return err
		}
		logf("antigravity profiles synced: %d\n", n)
	}
	logf("antigravity skills installed: %d\n", len(skills))
	return nil
}

func installUniversal(opt Options, skills []router.Skill, logf func(string, ...any)) error {
	if err := writeFile(filepath.Join(opt.Dir, "AGENTS.md"), universalRules(opt.Target, opt.Pack), opt.DryRun); err != nil {
		return err
	}
	roles, _ := json.MarshalIndent(pstack.MultiModelRoles(opt.Target), "", "  ")
	if err := writeFile(filepath.Join(opt.Dir, "pstack.json"), string(roles)+"\n", opt.DryRun); err != nil {
		return err
	}
	for _, s := range skills {
		srcDir := filepath.Dir(filepath.Join(opt.Root, s.Path))
		if err := copyTree(srcDir, filepath.Join(opt.Dir, "skills", s.ID), opt.DryRun); err != nil {
			return err
		}
	}
	logf("%s skills installed: %d\n", opt.Target, len(skills))
	return nil
}

func installUpcomputer(opt Options, skills []router.Skill, logf func(string, ...any)) error {
	basePrompt := upcomputerSetupPrompt(opt.Pack, "000000000000")
	sum := sha256.Sum256([]byte(basePrompt))
	promptSHA := hex.EncodeToString(sum[:])[:12]
	promptBody := upcomputerSetupPrompt(opt.Pack, promptSHA)

	var prev UpcomputerManifest
	prevLoaded := false
	if raw, err := os.ReadFile(filepath.Join(opt.Dir, "upcomputer.json")); err == nil {
		if json.Unmarshal(raw, &prev) == nil && prev.PromptSHA256 != "" {
			prevLoaded = true
		}
	}

	if err := writeFile(filepath.Join(opt.Dir, "AGENTS.md"), upcomputerRules(opt.Pack), opt.DryRun); err != nil {
		return err
	}
	if err := writeFile(filepath.Join(opt.Dir, "upcomputer.json"), upcomputerConfig(opt.Pack, promptSHA, len(skills)), opt.DryRun); err != nil {
		return err
	}
	promptPath := filepath.Join(opt.Dir, "setup-prompt.md")
	if err := writeFile(promptPath, promptBody, opt.DryRun); err != nil {
		return err
	}

	changed := !prevLoaded || prev.PromptSHA256 != promptSHA || prev.Pack != opt.Pack
	logf("upcomputer manifest written (pack=%s workers=%d prompt_sha256=%s changed=%v)\n",
		opt.Pack, len(upcomputerWorkers(opt.Pack)), promptSHA, changed)
	if !opt.DryRun && changed {
		if os.Getenv("SSRAM_UPCOMPUTER_NO_APPLY") == "" {
			if upBin, err := exec.LookPath("up"); err == nil {
				logf("applying SSRAM7A workers & instructions to Up.computer via %s...\n", upBin)
				addCmd := exec.Command(upBin, "project", "add", opt.Root)
				_ = addCmd.Run()
				syncCmd := exec.Command(upBin, "thread", "start", "--title", "Sync SSRAM7A", "--wait", opt.Root, "-")
				syncCmd.Stdin = strings.NewReader(promptBody)
				if opt.Stdout != nil {
					syncCmd.Stdout = opt.Stdout
					syncCmd.Stderr = opt.Stdout
				}
				if err := syncCmd.Run(); err == nil {
					logf("upcomputer auto-sync complete (workers and instructions applied)\n")
					return nil
				}
				logf("upcomputer auto-sync skipped (Up.computer server not reachable or needs input); fallback to manual paste below.\n")
			}
		}
		logf("upcomputer sync prompt: %s\n", promptPath)
		logf("paste setup-prompt.md into an Up.computer chat thread to apply/sync workers and instructions.\n")
		if _, err := exec.LookPath("up"); err == nil {
			logf("CLI retry (when Up.computer is running): up thread start --title \"Sync SSRAM7A\" --wait %q - < %q\n", opt.Root, promptPath)
		}
	}
	return nil
}
