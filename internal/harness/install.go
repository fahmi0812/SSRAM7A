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
	"runtime"
	"sort"
	"strings"

	"github.com/fahmi0812/SSRAM7A/internal/paths"
	"github.com/fahmi0812/SSRAM7A/internal/pstack"
	"github.com/fahmi0812/SSRAM7A/internal/router"
)

// Options control install.
type Options struct {
	Root                   string
	Target                 string
	Pack                   string
	Dir                    string
	ProfilesDir            string
	GeminiSkillsConfigPath string
	GeminiPluginsDir       string
	ProviderSkillDirs      []string
	DryRun                 bool
	Stdout                 io.Writer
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

func resolveAntigravityUserHome() string {
	if runtime.GOOS == "windows" {
		if v := os.Getenv("USERPROFILE"); v != "" {
			return v
		}
		if d, p := os.Getenv("HOMEDRIVE"), os.Getenv("HOMEPATH"); d != "" && p != "" {
			return d + p
		}
	} else if v := os.Getenv("HOME"); v != "" {
		return v
	}
	home, _ := os.UserHomeDir()
	return home
}

func resolveAntigravitySkillsConfigPath(opt Options) string {
	if opt.GeminiSkillsConfigPath != "" {
		return filepath.Clean(opt.GeminiSkillsConfigPath)
	}
	if v := strings.TrimSpace(os.Getenv("SSRAM_GEMINI_SKILLS_JSON")); v != "" {
		return filepath.Clean(v)
	}
	return filepath.Join(resolveAntigravityUserHome(), ".gemini", "config", "skills.json")
}

func resolveAntigravityPluginsDir(opt Options) string {
	if opt.GeminiPluginsDir != "" {
		return filepath.Clean(opt.GeminiPluginsDir)
	}
	if v, ok := os.LookupEnv("SSRAM_GEMINI_PLUGINS_DIR"); ok {
		v = strings.TrimSpace(v)
		if v == "" {
			return ""
		}
		return filepath.Clean(v)
	}
	return filepath.Join(resolveAntigravityUserHome(), ".gemini", "config", "plugins")
}

func resolveUpcomputerProviderSkillDirs(opt Options) []string {
	if opt.ProviderSkillDirs != nil {
		out := make([]string, 0, len(opt.ProviderSkillDirs))
		for _, d := range opt.ProviderSkillDirs {
			if strings.TrimSpace(d) != "" {
				out = append(out, filepath.Clean(d))
			}
		}
		return out
	}
	if raw, ok := os.LookupEnv("SSRAM_UPCOMPUTER_SKILL_DIRS"); ok {
		raw = strings.TrimSpace(raw)
		if raw == "" {
			return nil
		}
		parts := filepath.SplitList(raw)
		out := make([]string, 0, len(parts))
		for _, d := range parts {
			if strings.TrimSpace(d) != "" {
				out = append(out, filepath.Clean(d))
			}
		}
		return out
	}
	home := resolveAntigravityUserHome()
	// Minimal zero-duplicate matrix verified against Up.computer drivers:
	// - ~/.agents/skills covers Grok Build (Cursor), Codex, OpenCode, Pi, and ACP agents.
	// - ~/.claude/skills covers Claude Code (which ignores ~/.agents/skills).
	return []string{
		filepath.Join(home, ".agents", "skills"),
		filepath.Join(home, ".claude", "skills"),
	}
}

func discoverEnabledSiblingPluginSkillDirs(pluginsDir string) []string {
	if pluginsDir == "" {
		return nil
	}
	entries, err := os.ReadDir(pluginsDir)
	if err != nil {
		return nil
	}

	// Read sibling config.json for explicit plugin enabled/disabled preferences.
	prefs := map[string]struct {
		Enabled *bool `json:"enabled"`
	}{}
	configPath := filepath.Join(filepath.Dir(pluginsDir), "config.json")
	if raw, err := os.ReadFile(configPath); err == nil {
		var cfg struct {
			Plugins map[string]struct {
				Enabled *bool `json:"enabled"`
			} `json:"plugins"`
		}
		if json.Unmarshal(raw, &cfg) == nil && cfg.Plugins != nil {
			prefs = cfg.Plugins
		}
	}

	manifestPaths := [][]string{
		{".antigravity-plugin", "plugin.json"},
		{".gemini-plugin", "plugin.json"},
		{"plugin.json"},
	}

	names := make([]string, 0, len(entries))
	for _, e := range entries {
		names = append(names, e.Name())
	}
	sort.Strings(names)

	var out []string
	for _, name := range names {
		if name == "ssram7a" || strings.HasPrefix(name, ".") {
			continue
		}
		var enabledPref *bool
		if p, ok := prefs[name]; ok {
			enabledPref = p.Enabled
		}
		if enabledPref != nil && !*enabledPref {
			continue
		}
		pluginDir := filepath.Join(pluginsDir, name)
		info, err := os.Stat(pluginDir)
		if err != nil || !info.IsDir() {
			continue
		}
		// Require a valid plugin manifest and honor manifest disabled:true unless enabled:true overrides it.
		manifestValid := false
		manifestDisabled := false
		for _, segs := range manifestPaths {
			mp := filepath.Join(append([]string{pluginDir}, segs...)...)
			raw, err := os.ReadFile(mp)
			if err != nil {
				continue
			}
			// Strip optional UTF-8 BOM.
			trimmed := strings.TrimPrefix(string(raw), "\uFEFF")
			var mf struct {
				Disabled *bool `json:"disabled"`
			}
			if json.Unmarshal([]byte(trimmed), &mf) == nil {
				manifestValid = true
				if mf.Disabled != nil && *mf.Disabled {
					manifestDisabled = true
				}
			}
			break
		}
		if !manifestValid {
			continue
		}
		if manifestDisabled && (enabledPref == nil || !*enabledPref) {
			continue
		}
		skillsDir := filepath.Join(pluginDir, "skills")
		if st, err := os.Stat(skillsDir); err == nil && st.IsDir() {
			if canon, err := canonicalDir(skillsDir); err == nil {
				out = append(out, canon)
			} else {
				out = append(out, filepath.Clean(skillsDir))
			}
		}
	}
	return out
}

func pathHasPrefixDir(target, root string) bool {
	ct := filepath.Clean(target)
	cr := filepath.Clean(root)
	if sameCleanedPath(ct, cr) {
		return true
	}
	sep := string(filepath.Separator)
	prefix := cr
	if !strings.HasSuffix(prefix, sep) {
		prefix += sep
	}
	if runtime.GOOS == "windows" {
		return strings.HasPrefix(strings.ToLower(ct), strings.ToLower(prefix))
	}
	return strings.HasPrefix(ct, prefix)
}

func isUnderAnyRoot(target string, roots []string) bool {
	for _, r := range roots {
		if r != "" && pathHasPrefixDir(target, r) {
			return true
		}
	}
	return false
}

func collectDesiredSymlinkSkills(desiredEntries []geminiSkillsEntry) map[string]string {
	// First-wins precedence: entrypoints > SSRAM7A packs > enabled sibling plugins.
	desired := map[string]string{}
	for _, entry := range desiredEntries {
		excluded := map[string]struct{}{}
		for _, ex := range entry.Exclude {
			excluded[ex] = struct{}{}
		}
		children, err := os.ReadDir(entry.Path)
		if err != nil {
			continue
		}
		sort.Slice(children, func(i, j int) bool { return children[i].Name() < children[j].Name() })
		for _, ch := range children {
			name := ch.Name()
			if strings.HasPrefix(name, ".") {
				continue
			}
			if _, skip := excluded[name]; skip {
				continue
			}
			if _, exists := desired[name]; exists {
				continue
			}
			childDir := filepath.Join(entry.Path, name)
			info, err := os.Stat(childDir)
			if err != nil || !info.IsDir() {
				continue
			}
			if _, err := os.Stat(filepath.Join(childDir, "SKILL.md")); err != nil {
				continue
			}
			desired[name] = filepath.Clean(childDir)
		}
	}
	return desired
}

func syncProviderSkillSymlinks(
	targetDirs []string,
	desired map[string]string,
	prevDirs, prevNames, prevTargetRoots, currentTargetRoots []string,
	dry bool,
	logf func(string, ...any),
) ([]string, []string) {
	allManagedRoots := make([]string, 0, len(prevTargetRoots)+len(currentTargetRoots))
	allManagedRoots = append(allManagedRoots, prevTargetRoots...)
	allManagedRoots = append(allManagedRoots, currentTargetRoots...)

	readLexicalLinkTarget := func(linkPath string) (string, bool) {
		info, err := os.Lstat(linkPath)
		if err != nil || info.Mode()&os.ModeSymlink == 0 {
			return "", false
		}
		rawTarget, err := os.Readlink(linkPath)
		if err != nil {
			return "", false
		}
		if !filepath.IsAbs(rawTarget) {
			rawTarget = filepath.Join(filepath.Dir(linkPath), rawTarget)
		}
		return filepath.Clean(rawTarget), true
	}

	// Prune stale symlinks from previously managed (dir, name) pairs.
	for _, dir := range prevDirs {
		if dir == "" {
			continue
		}
		inCurrentDirs := false
		for _, cd := range targetDirs {
			if sameCleanedPath(dir, cd) {
				inCurrentDirs = true
				break
			}
		}
		for _, name := range prevNames {
			if inCurrentDirs {
				if _, stillWanted := desired[name]; stillWanted {
					continue
				}
			}
			linkPath := filepath.Join(dir, name)
			resolved, isLink := readLexicalLinkTarget(linkPath)
			if !isLink || !isUnderAnyRoot(resolved, allManagedRoots) {
				continue
			}
			if !dry {
				_ = os.Remove(linkPath)
			}
		}
	}

	sortedNames := make([]string, 0, len(desired))
	for name := range desired {
		sortedNames = append(sortedNames, name)
	}
	sort.Strings(sortedNames)

	activeDirs := make([]string, 0, len(targetDirs))
	linkedCount := 0
	skippedConflicts := 0
	symlinkFailed := false

	for _, dir := range targetDirs {
		if dir == "" {
			continue
		}
		cleanDir := filepath.Clean(dir)
		if !dry {
			if err := os.MkdirAll(cleanDir, 0o755); err != nil {
				logf("warning: could not create provider skills dir %s: %v\n", cleanDir, err)
				continue
			}
		}
		activeDirs = append(activeDirs, cleanDir)
		for _, name := range sortedNames {
			wantTarget := desired[name]
			linkPath := filepath.Join(cleanDir, name)
			info, err := os.Lstat(linkPath)
			if err == nil {
				if info.Mode()&os.ModeSymlink == 0 {
					// Never overwrite a real directory or file owned by the user.
					skippedConflicts++
					continue
				}
				curTarget, ok := readLexicalLinkTarget(linkPath)
				if !ok || !isUnderAnyRoot(curTarget, allManagedRoots) {
					// Never overwrite a user-created symlink pointing elsewhere.
					skippedConflicts++
					continue
				}
				if sameCleanedPath(curTarget, wantTarget) {
					linkedCount++
					continue
				}
				if !dry {
					_ = os.Remove(linkPath)
				}
			} else if !os.IsNotExist(err) {
				skippedConflicts++
				continue
			}
			if !dry {
				if err := os.Symlink(wantTarget, linkPath); err != nil {
					if !symlinkFailed {
						logf("warning: symlink failed in %s (e.g. Windows without symlink privileges): %v\n", cleanDir, err)
						symlinkFailed = true
					}
					break
				}
			}
			linkedCount++
		}
	}
	if len(activeDirs) > 0 {
		logf("upcomputer provider symlinks synced (%d skills across %d dirs: %s; skipped_conflicts=%d)\n",
			len(sortedNames), len(activeDirs), strings.Join(activeDirs, ", "), skippedConflicts)
	}
	return activeDirs, sortedNames
}

func sameCleanedPath(a, b string) bool {
	ca := filepath.Clean(a)
	cb := filepath.Clean(b)
	if runtime.GOOS == "windows" {
		return strings.EqualFold(ca, cb)
	}
	return ca == cb
}

type geminiSkillsEntry struct {
	Path    string   `json:"path"`
	Exclude []string `json:"exclude,omitempty"`
}

var upcomputerDevExcludedSkills = []string{
	"lumitome-low",
	"lumitome-normal",
	"lumitome-medium",
	"lumitome-high",
	"lumitome-ultra",
	"lumitome-status",
}

func canonicalDir(p string) (string, error) {
	abs, err := filepath.Abs(p)
	if err != nil {
		return "", err
	}
	abs = filepath.Clean(abs)
	if resolved, err := filepath.EvalSymlinks(abs); err == nil {
		return filepath.Clean(resolved), nil
	}
	return abs, nil
}

func desiredUpcomputerSkillEntries(absRoot, absDir, pack string, siblingPluginSkillDirs []string) []geminiSkillsEntry {
	var out []geminiSkillsEntry
	// Emit Up.computer-native entrypoints ($ssram, $lumitome) first so they always win first-wins precedence.
	if upcomputerIncludesCreator(pack) || upcomputerIncludesDev(pack) {
		out = append(out, geminiSkillsEntry{
			Path: filepath.Clean(filepath.Join(absDir, "skills")),
		})
	}
	for _, p := range packList(pack) {
		packSkillsDir := filepath.Clean(filepath.Join(absRoot, "packs", p, "skills"))
		info, err := os.Stat(packSkillsDir)
		if err != nil || !info.IsDir() {
			continue
		}
		entry := geminiSkillsEntry{Path: packSkillsDir}
		if p == "dev" {
			entry.Exclude = append([]string(nil), upcomputerDevExcludedSkills...)
		}
		out = append(out, entry)
	}
	for _, pluginDir := range siblingPluginSkillDirs {
		if pluginDir != "" {
			out = append(out, geminiSkillsEntry{Path: filepath.Clean(pluginDir)})
		}
	}
	return out
}

func syncUpcomputerEntrySkills(absDir, pack string, dry bool) error {
	skillsDir := filepath.Join(absDir, "skills")
	ssramDir := filepath.Join(skillsDir, "ssram")
	lumiDir := filepath.Join(skillsDir, "lumitome")

	if upcomputerIncludesCreator(pack) {
		if err := writeFile(filepath.Join(ssramDir, "SKILL.md"), upcomputerSSRAMSkill(pack), dry); err != nil {
			return err
		}
	} else if !dry {
		if err := os.RemoveAll(ssramDir); err != nil {
			return err
		}
	}

	if upcomputerIncludesDev(pack) {
		if err := writeFile(filepath.Join(lumiDir, "SKILL.md"), upcomputerLumitomeSkill(), dry); err != nil {
			return err
		}
	} else if !dry {
		if err := os.RemoveAll(lumiDir); err != nil {
			return err
		}
	}
	return nil
}

func mergeGeminiSkillsConfig(configPath string, prevManaged []string, desiredEntries []geminiSkillsEntry, dry bool) error {
	mode := os.FileMode(0o644)
	root := map[string]json.RawMessage{}

	info, statErr := os.Stat(configPath)
	if statErr == nil {
		mode = info.Mode().Perm()
		raw, err := os.ReadFile(configPath)
		if err != nil {
			return fmt.Errorf("read %s: %w", configPath, err)
		}
		if len(strings.TrimSpace(string(raw))) > 0 {
			if err := json.Unmarshal(raw, &root); err != nil {
				return fmt.Errorf("parse %s: invalid JSON object (refusing to overwrite): %w", configPath, err)
			}
			if root == nil {
				return fmt.Errorf("parse %s: root must be a JSON object (refusing to overwrite)", configPath)
			}
		}
	} else if !os.IsNotExist(statErr) {
		return fmt.Errorf("stat %s: %w", configPath, statErr)
	}

	var existingEntries []json.RawMessage
	if rawEntries, ok := root["entries"]; ok && len(strings.TrimSpace(string(rawEntries))) > 0 && strings.TrimSpace(string(rawEntries)) != "null" {
		if err := json.Unmarshal(rawEntries, &existingEntries); err != nil {
			return fmt.Errorf("parse %s: \"entries\" must be a JSON array (refusing to overwrite): %w", configPath, err)
		}
	}

	isManaged := func(p string) bool {
		for _, m := range prevManaged {
			if sameCleanedPath(p, m) {
				return true
			}
		}
		for _, d := range desiredEntries {
			if sameCleanedPath(p, d.Path) {
				return true
			}
		}
		return false
	}

	kept := make([]json.RawMessage, 0, len(existingEntries)+len(desiredEntries))
	for _, item := range existingEntries {
		var probe struct {
			Path string `json:"path"`
		}
		if err := json.Unmarshal(item, &probe); err == nil && probe.Path != "" && isManaged(probe.Path) {
			continue
		}
		kept = append(kept, item)
	}
	for _, entry := range desiredEntries {
		cleanEntry := geminiSkillsEntry{
			Path:    filepath.Clean(entry.Path),
			Exclude: entry.Exclude,
		}
		encoded, err := json.Marshal(cleanEntry)
		if err != nil {
			return err
		}
		kept = append(kept, json.RawMessage(encoded))
	}

	encodedEntries, err := json.Marshal(kept)
	if err != nil {
		return err
	}
	root["entries"] = json.RawMessage(encodedEntries)

	if dry {
		return nil
	}

	out, err := json.MarshalIndent(root, "", "  ")
	if err != nil {
		return err
	}
	out = append(out, '\n')

	dir := filepath.Dir(configPath)
	if err := os.MkdirAll(dir, 0o755); err != nil {
		return fmt.Errorf("mkdir %s: %w", dir, err)
	}
	tmp, err := os.CreateTemp(dir, ".skills.json.tmp-*")
	if err != nil {
		return fmt.Errorf("create temp in %s: %w", dir, err)
	}
	tmpPath := tmp.Name()
	cleanup := func() { _ = os.Remove(tmpPath) }
	if _, err := tmp.Write(out); err != nil {
		_ = tmp.Close()
		cleanup()
		return err
	}
	if err := tmp.Chmod(mode); err != nil {
		_ = tmp.Close()
		cleanup()
		return err
	}
	if err := tmp.Close(); err != nil {
		cleanup()
		return err
	}
	if err := os.Rename(tmpPath, configPath); err != nil {
		cleanup()
		return fmt.Errorf("rename %s -> %s: %w", tmpPath, configPath, err)
	}
	return nil
}

func installUpcomputer(opt Options, skills []router.Skill, logf func(string, ...any)) error {
	absRoot, err := canonicalDir(opt.Root)
	if err != nil {
		return err
	}
	absDir, err := canonicalDir(opt.Dir)
	if err != nil {
		return err
	}

	basePrompt := upcomputerSetupPrompt(opt.Pack, "000000000000")
	sum := sha256.Sum256([]byte(basePrompt))
	promptSHA := hex.EncodeToString(sum[:])[:12]
	promptBody := upcomputerSetupPrompt(opt.Pack, promptSHA)

	var prev UpcomputerManifest
	prevLoaded := false
	if raw, err := os.ReadFile(filepath.Join(absDir, "upcomputer.json")); err == nil {
		if json.Unmarshal(raw, &prev) == nil && prev.PromptSHA256 != "" {
			prevLoaded = true
		}
	}

	if err := syncUpcomputerEntrySkills(absDir, opt.Pack, opt.DryRun); err != nil {
		return err
	}
	pluginsDir := resolveAntigravityPluginsDir(opt)
	siblingPluginDirs := discoverEnabledSiblingPluginSkillDirs(pluginsDir)
	desiredEntries := desiredUpcomputerSkillEntries(absRoot, absDir, opt.Pack, siblingPluginDirs)
	managedPaths := make([]string, 0, len(desiredEntries))
	for _, entry := range desiredEntries {
		managedPaths = append(managedPaths, entry.Path)
	}

	skillsCfgPath := resolveAntigravitySkillsConfigPath(opt)
	if prevLoaded && prev.GeminiSkillsConfigPath != "" && !sameCleanedPath(prev.GeminiSkillsConfigPath, skillsCfgPath) && len(prev.ManagedSkillPaths) > 0 {
		if _, err := os.Stat(prev.GeminiSkillsConfigPath); err == nil {
			if err := mergeGeminiSkillsConfig(prev.GeminiSkillsConfigPath, prev.ManagedSkillPaths, nil, opt.DryRun); err != nil {
				return err
			}
		}
	}
	if err := mergeGeminiSkillsConfig(skillsCfgPath, prev.ManagedSkillPaths, desiredEntries, opt.DryRun); err != nil {
		return err
	}

	currentTargetRoots := []string{
		filepath.Clean(filepath.Join(absDir, "skills")),
		filepath.Clean(filepath.Join(absRoot, "packs")),
	}
	if pluginsDir != "" {
		if canonPlugins, err := canonicalDir(pluginsDir); err == nil {
			currentTargetRoots = append(currentTargetRoots, canonPlugins)
		} else {
			currentTargetRoots = append(currentTargetRoots, filepath.Clean(pluginsDir))
		}
	}
	desiredSymlinks := collectDesiredSymlinkSkills(desiredEntries)
	providerDirs := resolveUpcomputerProviderSkillDirs(opt)
	activeSymlinkDirs, managedSymlinkNames := syncProviderSkillSymlinks(
		providerDirs,
		desiredSymlinks,
		prev.ManagedSymlinkDirs,
		prev.ManagedSymlinkNames,
		prev.ManagedSymlinkTargetRoots,
		currentTargetRoots,
		opt.DryRun,
		logf,
	)

	if err := writeFile(filepath.Join(absDir, "AGENTS.md"), upcomputerRules(opt.Pack), opt.DryRun); err != nil {
		return err
	}
	if err := writeFile(filepath.Join(absDir, "upcomputer.json"), upcomputerConfig(opt.Pack, promptSHA, len(skills), skillsCfgPath, managedPaths, activeSymlinkDirs, managedSymlinkNames, currentTargetRoots), opt.DryRun); err != nil {
		return err
	}
	promptPath := filepath.Join(absDir, "setup-prompt.md")
	if err := writeFile(promptPath, promptBody, opt.DryRun); err != nil {
		return err
	}

	logf("upcomputer skills bridge (%d dirs, pack=%s) registered in %s (Antigravity + Grok Build/Codex/OpenCode/Pi via ~/.agents/skills + Claude via ~/.claude/skills; run Ctrl+K -> Restart agent session to refresh / and $ menus)\n",
		len(desiredEntries), opt.Pack, skillsCfgPath)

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
