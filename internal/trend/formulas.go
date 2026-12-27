package trend

import (
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"regexp"
	"strings"
)

var (
	formulaIDRe = regexp.MustCompile(`^F[0-9]{2}$`)
	findingIDRe = regexp.MustCompile(`^K[0-9]{2}$`)
)

// Evidence is one traceable metric row.
type Evidence struct {
	Metric string `json:"metric"`
	Value  string `json:"value"`
	N      int    `json:"n"`
}

// Finding is a K01–K05 hook/komik finding.
type Finding struct {
	ID       string     `json:"id"`
	Text     string     `json:"text"`
	Evidence []Evidence `json:"evidence"`
}

// Duration is the target/min/max window for a formula.
type Duration struct {
	Target float64 `json:"target"`
	Min    float64 `json:"min"`
	Max    float64 `json:"max"`
}

// Example is a source clip cited by a formula.
type Example struct {
	URL   string `json:"url"`
	Views *int   `json:"views"`
	Likes *int   `json:"likes"`
}

// Formula is one F01–F12 viral recipe.
type Formula struct {
	ID           string     `json:"id"`
	Name         string     `json:"name"`
	Type         string     `json:"type"`
	Markets      []string   `json:"markets"`
	Platforms    []string   `json:"platforms"`
	Aspect       string     `json:"aspect"`
	DurationS    Duration   `json:"duration_s"`
	FirstCutS    *float64   `json:"first_cut_s"`
	Shots        *int       `json:"shots"`
	MotionBy02s  bool       `json:"motion_by_0_2s"`
	Hook03s      string     `json:"hook_0_3s"`
	Structure    []string   `json:"structure"`
	Audio        string     `json:"audio"`
	Narration    bool       `json:"narration"`
	OnScreenText string     `json:"on_screen_text"`
	Evidence     []Evidence `json:"evidence"`
	Examples     []Example  `json:"examples"`
	AIProduction string     `json:"ai_production"`
	SFXPerSec    *float64   `json:"sfx_per_sec,omitempty"`
	BeatSyncPct  *float64   `json:"beat_sync_pct,omitempty"`
	VFXPatterns  []string   `json:"vfx_patterns,omitempty"`
	SoundDesign  string     `json:"sound_design,omitempty"`
}

// Sample describes the bedah corpus.
type Sample struct {
	Videos       int `json:"videos"`
	VisualTagged int `json:"visual_tagged"`
}

// Library is the canonical formulas.json payload.
type Library struct {
	SchemaVersion int       `json:"schema_version"`
	GeneratedAt   string    `json:"generated_at"`
	SourcePage    string    `json:"source_page"`
	Sample        Sample    `json:"sample"`
	Findings      []Finding `json:"findings"`
	Formulas      []Formula `json:"formulas"`
	AntiPatterns  []string  `json:"anti_patterns"`
	Limits        []string  `json:"limits"`
}

// DefaultFormulasPath is registry/formulas.json under the repo root.
func DefaultFormulasPath(root string) string {
	return filepath.Join(root, "registry", "formulas.json")
}

// LoadFormulas reads and validates the canonical library.
func LoadFormulas(path string) (*Library, error) {
	raw, err := os.ReadFile(path)
	if err != nil {
		return nil, err
	}
	return ParseFormulas(raw)
}

// ParseFormulas validates schema_version 1, F01–F12, and K01–K05.
func ParseFormulas(raw []byte) (*Library, error) {
	var lib Library
	if err := json.Unmarshal(raw, &lib); err != nil {
		return nil, fmt.Errorf("formulas.json: %w", err)
	}
	if err := ValidateLibrary(&lib); err != nil {
		return nil, err
	}
	return &lib, nil
}

// ValidateLibrary enforces the TrendRadar formulas contract.
func ValidateLibrary(lib *Library) error {
	if lib == nil {
		return fmt.Errorf("formulas library is nil")
	}
	if lib.SchemaVersion != 1 {
		return fmt.Errorf("schema_version must be 1")
	}
	if len(lib.GeneratedAt) < 20 {
		return fmt.Errorf("generated_at must be an ISO-8601 timestamp")
	}
	if strings.TrimSpace(lib.SourcePage) == "" {
		return fmt.Errorf("source_page required")
	}
	if lib.Sample.Videos < 1 || lib.Sample.VisualTagged < 1 {
		return fmt.Errorf("sample videos/visual_tagged must be >= 1")
	}
	if len(lib.Formulas) != 12 {
		return fmt.Errorf("formulas.json must contain 12 formulas, got %d", len(lib.Formulas))
	}
	if len(lib.Findings) != 5 {
		return fmt.Errorf("formulas.json must contain 5 findings, got %d", len(lib.Findings))
	}
	seenF := map[string]bool{}
	for i, f := range lib.Formulas {
		id := strings.ToUpper(strings.TrimSpace(f.ID))
		if !formulaIDRe.MatchString(id) {
			return fmt.Errorf("formulas[%d].id must match F00", i)
		}
		if seenF[id] {
			return fmt.Errorf("duplicate formula id %s", id)
		}
		seenF[id] = true
		if strings.TrimSpace(f.Name) == "" || strings.TrimSpace(f.Hook03s) == "" {
			return fmt.Errorf("%s missing name or hook_0_3s", id)
		}
		switch f.Type {
		case "evergreen_upgrade", "current", "out_of_box":
		default:
			return fmt.Errorf("%s has invalid type %q", id, f.Type)
		}
		if len(f.Structure) == 0 || len(f.Evidence) == 0 || len(f.Examples) == 0 {
			return fmt.Errorf("%s missing structure/evidence/examples", id)
		}
	}
	for _, id := range []string{"F01", "F02", "F03", "F04", "F05", "F06", "F07", "F08", "F09", "F10", "F11", "F12"} {
		if !seenF[id] {
			return fmt.Errorf("missing formula %s", id)
		}
	}
	seenK := map[string]bool{}
	for i, k := range lib.Findings {
		id := strings.ToUpper(strings.TrimSpace(k.ID))
		if !findingIDRe.MatchString(id) {
			return fmt.Errorf("findings[%d].id must match K00", i)
		}
		if seenK[id] {
			return fmt.Errorf("duplicate finding id %s", id)
		}
		seenK[id] = true
		if strings.TrimSpace(k.Text) == "" || len(k.Evidence) == 0 {
			return fmt.Errorf("%s missing text or evidence", id)
		}
	}
	for _, id := range []string{"K01", "K02", "K03", "K04", "K05"} {
		if !seenK[id] {
			return fmt.Errorf("missing finding %s", id)
		}
	}
	if len(lib.AntiPatterns) == 0 || len(lib.Limits) == 0 {
		return fmt.Errorf("anti_patterns and limits required")
	}
	return nil
}

func (lib *Library) FormulaByID(id string) *Formula {
	id = strings.ToUpper(strings.TrimSpace(id))
	for i := range lib.Formulas {
		if lib.Formulas[i].ID == id {
			return &lib.Formulas[i]
		}
	}
	return nil
}

func (lib *Library) FindingByID(id string) *Finding {
	id = strings.ToUpper(strings.TrimSpace(id))
	for i := range lib.Findings {
		if lib.Findings[i].ID == id {
			return &lib.Findings[i]
		}
	}
	return nil
}
