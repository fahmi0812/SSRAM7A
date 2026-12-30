package setup

import (
	"encoding/json"
	"fmt"
	"os"
	"strings"
)

// AllTargets is the canonical social-target list in Langkah 2 menu order
// (menu numbers 2-9). Menu 1 is "Semua" (all eight), menu 10 is
// "Pilih sendiri" (multi-select), which is an action, not a target.
var AllTargets = []string{
	"youtube", "instagram", "tiktok", "threads",
	"facebook", "x", "linkedin", "seleverse",
}

// DefaultTargets is the effective target set for projects whose STATE.json
// has no stored targets: the seven pre-SeleVerse platforms, so old projects
// keep their previous behaviour. It is reported, never written back.
var DefaultTargets = []string{
	"youtube", "instagram", "tiktok", "threads",
	"facebook", "x", "linkedin",
}

var targetAliases = map[string]string{
	"ig":        "instagram",
	"yt":        "youtube",
	"fb":        "facebook",
	"twitter":   "x",
	"li":        "linkedin",
	"selevista": "seleverse",
	"sele":      "seleverse",
	"youtube":   "youtube",
	"instagram": "instagram",
	"tiktok":    "tiktok",
	"threads":   "threads",
	"facebook":  "facebook",
	"x":         "x",
	"linkedin":  "linkedin",
	"seleverse": "seleverse",
}

// ParseTargets parses a --targets value into canonical target names in menu
// order, duplicates removed. Accepted tokens (comma- or space-separated):
// "1", "semua" or "all" for all eight platforms; menu numbers 2-9; platform
// names and aliases (ig, yt, fb, twitter, li, selevista, sele). Mixing
// "1"/"semua"/"all" with other tokens yields all eight. Empty input, "10"
// (Pilih sendiri is a menu action, not a target) and unknown tokens are
// errors: invalid input never silently falls back to a default.
func ParseTargets(raw string) ([]string, error) {
	var tokens []string
	for _, part := range strings.Split(strings.ToLower(strings.TrimSpace(raw)), ",") {
		fields := strings.Fields(part)
		if len(fields) == 0 {
			return nil, fmt.Errorf("targets kosong: pilih 1 (Semua), nomor 2-9, atau nama platform, mis. instagram,tiktok,seleverse")
		}
		tokens = append(tokens, fields...)
	}
	picked := map[string]bool{}
	for _, tok := range tokens {
		switch tok {
		case "1", "semua", "all":
			for _, t := range AllTargets {
				picked[t] = true
			}
		case "2", "3", "4", "5", "6", "7", "8", "9":
			picked[AllTargets[tok[0]-'2']] = true
		default:
			canonical, ok := targetAliases[tok]
			if !ok {
				return nil, fmt.Errorf("target sosmed tidak dikenal %q: pilih 1 (Semua), nomor 2-9, atau nama platform (%s)", tok, strings.Join(AllTargets, ","))
			}
			picked[canonical] = true
		}
	}
	out := make([]string, 0, len(picked))
	for _, t := range AllTargets {
		if picked[t] {
			out = append(out, t)
		}
	}
	return out, nil
}

// canonicalTargets validates an already-split target list (Options.Targets
// or a stored STATE.json value) and returns it deduped in menu order.
func canonicalTargets(list []string) ([]string, error) {
	if len(list) == 0 {
		return nil, fmt.Errorf("targets kosong: minimal 1 platform")
	}
	picked := map[string]bool{}
	for _, item := range list {
		canonical, ok := targetAliases[strings.ToLower(strings.TrimSpace(item))]
		if !ok {
			return nil, fmt.Errorf("target sosmed tidak dikenal %q: pilihan valid %s", item, strings.Join(AllTargets, ","))
		}
		picked[canonical] = true
	}
	out := make([]string, 0, len(picked))
	for _, t := range AllTargets {
		if picked[t] {
			out = append(out, t)
		}
	}
	return out, nil
}

// readStoredTargets returns the targets stored in STATE.json. found=false
// means the key is absent or empty (old project / fresh template).
func readStoredTargets(statePath string) (targets []string, found bool, err error) {
	raw, err := os.ReadFile(statePath)
	if err != nil {
		return nil, false, err
	}
	var st struct {
		Targets []string `json:"targets"`
	}
	if err := json.Unmarshal(raw, &st); err != nil {
		return nil, false, fmt.Errorf("STATE.json: %w", err)
	}
	if len(st.Targets) == 0 {
		return nil, false, nil
	}
	canonical, err := canonicalTargets(st.Targets)
	if err != nil {
		return nil, false, fmt.Errorf("STATE.json targets: %w", err)
	}
	return canonical, true, nil
}

// mergeStateTargets writes targets into STATE.json, preserving every other
// field byte-for-byte at the value level.
func mergeStateTargets(statePath string, targets []string) error {
	raw, err := os.ReadFile(statePath)
	if err != nil {
		return err
	}
	fields := map[string]json.RawMessage{}
	if err := json.Unmarshal(raw, &fields); err != nil {
		return fmt.Errorf("STATE.json: %w", err)
	}
	encoded, err := json.Marshal(targets)
	if err != nil {
		return err
	}
	fields["targets"] = encoded
	out, err := json.MarshalIndent(fields, "", "  ")
	if err != nil {
		return err
	}
	return os.WriteFile(statePath, append(out, '\n'), 0o644)
}
