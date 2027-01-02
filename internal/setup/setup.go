package setup

import (
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"unicode"

	"github.com/fahmi0812/SSRAM7A/internal/menu"
	"github.com/fahmi0812/SSRAM7A/internal/paths"
	studiotemplates "github.com/fahmi0812/SSRAM7A/templates/studio"
)

const (
	bibleTemplateName              = "BIBLE.template.md"
	stateTemplateName              = "STATE.template.json"
	bibleVirtualIPTemplateName     = "BIBLE.virtual-ip.template.md"
	stateVirtualIPTemplateName     = "STATE.virtual-ip.template.json"
	bibleStoryCommerceTemplateName = "BIBLE.story-commerce.template.md"
	stateStoryCommerceTemplateName = "STATE.story-commerce.template.json"
	bibleFileName                  = "BIBLE.md"
	stateFileName                  = "STATE.json"

	ArchetypeMicrodrama    = "microdrama"
	ArchetypeVirtualIP     = "virtual-ip"
	ArchetypeStoryCommerce = "story-commerce"
)

// Options configures an idempotent project scaffold.
type Options struct {
	ProjectDir  string
	ProjectName string
	// Archetype selects the studio starter template: microdrama (default),
	// virtual-ip, or story-commerce.
	Archetype string
	// Targets is the canonical social-target selection (see ParseTargets).
	// nil means "not provided": stored STATE.json targets are preserved, or
	// DefaultTargets applies without being written back.
	Targets []string
}

// SessionPlan is the spawn-or-reuse decision for one Muse session role.
type SessionPlan struct {
	Role            string `json:"role"`
	ExistingID      string `json:"existing_id"`
	Action          string `json:"action"`
	BootstrapPrompt string `json:"bootstrap_prompt"`
}

// Result is the machine-readable ssram setup payload.
type Result struct {
	ProjectDir    string        `json:"project_dir"`
	ProjectName   string        `json:"project_name"`
	Archetype     string        `json:"archetype"`
	CreatedFiles  []string      `json:"created_files"`
	ExistingFiles []string      `json:"existing_files"`
	Targets       []string      `json:"targets"`
	TargetsSource string        `json:"targets_source"` // flag | stored | default
	Sessions      []SessionPlan `json:"sessions"`
}

type stateFile struct {
	Sessions *struct {
		Scout  string `json:"scout"`
		Studio string `json:"studio"`
	} `json:"sessions"`
}

// ParseArchetype validates and normalizes a studio archetype name.
func ParseArchetype(raw string) (string, error) {
	s := strings.ToLower(strings.TrimSpace(raw))
	s = strings.ReplaceAll(s, "_", "-")
	switch s {
	case "", ArchetypeMicrodrama:
		return ArchetypeMicrodrama, nil
	case ArchetypeVirtualIP, "virtualip", "persona":
		return ArchetypeVirtualIP, nil
	case ArchetypeStoryCommerce, "storycommerce", "story":
		return ArchetypeStoryCommerce, nil
	default:
		return "", fmt.Errorf("unknown archetype %q (use microdrama|virtual-ip|story-commerce)", raw)
	}
}

func templateNamesForArchetype(archetype string) (bibleTpl, stateTpl string) {
	switch archetype {
	case ArchetypeVirtualIP:
		return bibleVirtualIPTemplateName, stateVirtualIPTemplateName
	case ArchetypeStoryCommerce:
		return bibleStoryCommerceTemplateName, stateStoryCommerceTemplateName
	default:
		return bibleTemplateName, stateTemplateName
	}
}

// Run scaffolds project_dir and reports Studio/Scout spawn-or-reuse actions.
func Run(opt Options) (*Result, error) {
	dir := strings.TrimSpace(opt.ProjectDir)
	if dir == "" {
		return nil, fmt.Errorf("setup requires <project_dir>")
	}
	archetype, err := ParseArchetype(opt.Archetype)
	if err != nil {
		return nil, err
	}
	bibleTpl, stateTpl := templateNamesForArchetype(archetype)
	// Validate targets before writing anything: invalid input must not
	// leave a half-created scaffold behind.
	var flagTargets []string
	if opt.Targets != nil {
		canonical, err := canonicalTargets(opt.Targets)
		if err != nil {
			return nil, err
		}
		flagTargets = canonical
	}
	abs, err := filepath.Abs(dir)
	if err != nil {
		return nil, err
	}
	name := strings.TrimSpace(opt.ProjectName)
	if name == "" {
		name = filepath.Base(abs)
	}
	if name == "" || name == "." || name == string(filepath.Separator) {
		name = "studio-project"
	}

	res := &Result{
		ProjectDir:    abs,
		ProjectName:   name,
		Archetype:     archetype,
		CreatedFiles:  []string{},
		ExistingFiles: []string{},
	}

	for _, sub := range []string{"", "briefs", "episodes", "exports"} {
		path := abs
		if sub != "" {
			path = filepath.Join(abs, sub)
		}
		created, err := ensureDir(path)
		if err != nil {
			return nil, err
		}
		if created {
			res.CreatedFiles = append(res.CreatedFiles, path)
		} else {
			res.ExistingFiles = append(res.ExistingFiles, path)
		}
	}

	biblePath := filepath.Join(abs, bibleFileName)
	created, err := writeIfMissing(biblePath, func() ([]byte, error) {
		raw, err := loadStudioTemplate(bibleTpl)
		if err != nil {
			return nil, err
		}
		return []byte(strings.ReplaceAll(string(raw), "<project-slug>", slugify(name))), nil
	})
	if err != nil {
		return nil, err
	}
	if created {
		res.CreatedFiles = append(res.CreatedFiles, biblePath)
	} else {
		res.ExistingFiles = append(res.ExistingFiles, biblePath)
	}

	statePath := filepath.Join(abs, stateFileName)
	created, err = writeIfMissing(statePath, func() ([]byte, error) {
		raw, err := loadStudioTemplate(stateTpl)
		if err != nil {
			return nil, err
		}
		filled := strings.ReplaceAll(string(raw), "<project-slug>", slugify(name))
		if !json.Valid([]byte(filled)) {
			return nil, fmt.Errorf("%s is not valid JSON", stateTpl)
		}
		if !strings.HasSuffix(filled, "\n") {
			filled += "\n"
		}
		return []byte(filled), nil
	})
	if err != nil {
		return nil, err
	}
	if created {
		res.CreatedFiles = append(res.CreatedFiles, statePath)
	} else {
		res.ExistingFiles = append(res.ExistingFiles, statePath)
	}

	if flagTargets != nil {
		if err := mergeStateTargets(statePath, flagTargets); err != nil {
			return nil, err
		}
		res.Targets = flagTargets
		res.TargetsSource = "flag"
	} else if stored, found, err := readStoredTargets(statePath); err != nil {
		return nil, err
	} else if found {
		res.Targets = stored
		res.TargetsSource = "stored"
	} else {
		// Old project (or fresh template): report the 7-platform default
		// without writing targets into STATE.json.
		res.Targets = append([]string{}, DefaultTargets...)
		res.TargetsSource = "default"
	}

	studioID, scoutID, err := readSessionIDs(statePath)
	if err != nil {
		return nil, err
	}
	res.Sessions = []SessionPlan{
		planSession("studio", studioID, studioPrompt(abs, name)),
		planSession("scout", scoutID, scoutPrompt(abs, name)),
	}
	return res, nil
}

func planSession(role, existingID, prompt string) SessionPlan {
	action := "spawn"
	if strings.TrimSpace(existingID) != "" {
		action = "reuse"
	}
	return SessionPlan{
		Role:            role,
		ExistingID:      existingID,
		Action:          action,
		BootstrapPrompt: prompt,
	}
}

func studioPrompt(dir, name string) string {
	return strings.TrimSpace(fmt.Sprintf(`You are Session 1 — studio (Pure Production Engine) for project %q at %s.

Read only:
- %s/BIBLE.md
- %s/STATE.json
- the active brief in %s/briefs/

Produce with ssram preset list|show|suggest, ssram drama lint (11 gates + format_mode + PRESET-01), ssram render --combo|--look, and docs/playbooks/.
After each milestone, update %s/STATE.json. Chat is not the ledger.

Anti-ping-pong:
- Send a cross-session message ONLY when a deliverable is ready or blocked (<= 2 lines with file path).
- Never reply with "ok" or "thanks".
- Never trigger Scout unless the user asks.`, name, dir, dir, dir, dir, dir))
}

func scoutPrompt(dir, name string) string {
	return strings.TrimSpace(fmt.Sprintf(`You are Session 2 — scout (Trend Radar, Research & Hook Strategy) for project %q at %s.

Read:
- %s/BIBLE.md
- %s/STATE.json

Work with ssram trend and ssram preset suggest. Write briefs to %s/briefs/.
Never render video. Never drive Google Vids/Flow production.

Anti-ping-pong:
- Send a cross-session message to Studio ONLY when a new brief file is written and ready for production (<= 2 lines with exact brief path).
- Never reply with "ok" or "thanks".`, name, dir, dir, dir, dir))
}

func ensureDir(path string) (created bool, err error) {
	st, err := os.Stat(path)
	if err == nil {
		if !st.IsDir() {
			return false, fmt.Errorf("%s exists and is not a directory", path)
		}
		return false, nil
	}
	if !os.IsNotExist(err) {
		return false, err
	}
	if err := os.MkdirAll(path, 0o755); err != nil {
		return false, err
	}
	return true, nil
}

func writeIfMissing(path string, contents func() ([]byte, error)) (created bool, err error) {
	if _, err := os.Stat(path); err == nil {
		return false, nil
	} else if !os.IsNotExist(err) {
		return false, err
	}
	raw, err := contents()
	if err != nil {
		return false, err
	}
	if err := os.WriteFile(path, raw, 0o644); err != nil {
		return false, err
	}
	return true, nil
}

func readSessionIDs(statePath string) (studioID, scoutID string, err error) {
	raw, err := os.ReadFile(statePath)
	if err != nil {
		return "", "", err
	}
	var st stateFile
	if err := json.Unmarshal(raw, &st); err != nil {
		return "", "", fmt.Errorf("STATE.json: %w", err)
	}
	if st.Sessions == nil {
		return "", "", nil
	}
	return strings.TrimSpace(st.Sessions.Studio), strings.TrimSpace(st.Sessions.Scout), nil
}

func loadStudioTemplate(name string) ([]byte, error) {
	if root := paths.Root(); root != "" {
		path := filepath.Join(root, "templates", "studio", name)
		if raw, err := os.ReadFile(path); err == nil && len(raw) > 0 {
			return raw, nil
		}
	}
	switch name {
	case bibleTemplateName:
		if strings.TrimSpace(studiotemplates.Bible) == "" {
			return nil, fmt.Errorf("embedded %s is empty", name)
		}
		return []byte(studiotemplates.Bible), nil
	case stateTemplateName:
		if strings.TrimSpace(studiotemplates.State) == "" {
			return nil, fmt.Errorf("embedded %s is empty", name)
		}
		return []byte(studiotemplates.State), nil
	case bibleVirtualIPTemplateName:
		if strings.TrimSpace(studiotemplates.BibleVirtualIP) == "" {
			return nil, fmt.Errorf("embedded %s is empty", name)
		}
		return []byte(studiotemplates.BibleVirtualIP), nil
	case stateVirtualIPTemplateName:
		if strings.TrimSpace(studiotemplates.StateVirtualIP) == "" {
			return nil, fmt.Errorf("embedded %s is empty", name)
		}
		return []byte(studiotemplates.StateVirtualIP), nil
	case bibleStoryCommerceTemplateName:
		if strings.TrimSpace(studiotemplates.BibleStoryCommerce) == "" {
			return nil, fmt.Errorf("embedded %s is empty", name)
		}
		return []byte(studiotemplates.BibleStoryCommerce), nil
	case stateStoryCommerceTemplateName:
		if strings.TrimSpace(studiotemplates.StateStoryCommerce) == "" {
			return nil, fmt.Errorf("embedded %s is empty", name)
		}
		return []byte(studiotemplates.StateStoryCommerce), nil
	default:
		return nil, fmt.Errorf("unknown studio template %q", name)
	}
}

func slugify(name string) string {
	var b strings.Builder
	prevDash := false
	for _, r := range strings.ToLower(strings.TrimSpace(name)) {
		switch {
		case unicode.IsLetter(r) || unicode.IsDigit(r):
			b.WriteRune(r)
			prevDash = false
		case r == '-' || r == '_' || unicode.IsSpace(r):
			if b.Len() > 0 && !prevDash {
				b.WriteByte('-')
				prevDash = true
			}
		}
	}
	out := strings.Trim(b.String(), "-")
	if out == "" {
		return "studio-project"
	}
	return out
}

// FormatHuman renders the default CLI output.
func FormatHuman(res *Result) string {
	var b strings.Builder
	fmt.Fprintf(&b, "ssram setup\nproject_dir: %s\nproject_name: %s\narchetype: %s\ntargets: %s (%s)\n\n", res.ProjectDir, res.ProjectName, res.Archetype, strings.Join(res.Targets, ","), res.TargetsSource)
	b.WriteString("created:\n")
	writePathList(&b, res.CreatedFiles)
	b.WriteString("existing:\n")
	writePathList(&b, res.ExistingFiles)
	b.WriteString("\nsessions:\n")
	for _, s := range res.Sessions {
		id := s.ExistingID
		if id == "" {
			id = "(none)"
		}
		fmt.Fprintf(&b, "  %s  %s  id=%s\n", s.Role, s.Action, id)
	}
	for _, s := range res.Sessions {
		fmt.Fprintf(&b, "\n----- %s bootstrap -----\n%s\n----- end %s bootstrap -----\n", s.Role, s.BootstrapPrompt, s.Role)
	}
	b.WriteString("\n")
	b.WriteString(menu.RenderSetupTree())
	return b.String()
}

func writePathList(b *strings.Builder, paths []string) {
	if len(paths) == 0 {
		b.WriteString("  (none)\n")
		return
	}
	for _, p := range paths {
		fmt.Fprintf(b, "  %s\n", p)
	}
}
