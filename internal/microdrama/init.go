package microdrama

import (
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"strings"
)

// Starter returns a compliant 60-90s 9:16 episode.json scaffold.
func Starter(brand string) EpisodeSpec {
	spec := ValidEpisode1()
	brand = strings.ToLower(strings.TrimSpace(brand))
	if brand == "" {
		brand = BrandStudioZXZ
	}
	spec.Brand = brand
	if brand == BrandStudioZXZ {
		spec.Language = LanguageEnglish
		spec.SubtitleMode = SubtitleCleanEN
	}
	spec.AIDisclosureRequired = true
	spec.AspectRatio = AspectVertical
	if spec.TargetDurationSec < TargetDurationMin || spec.TargetDurationSec > TargetDurationMax {
		spec.TargetDurationSec = 75
	}
	return spec
}

// WriteStarter creates dir/episode.json.
func WriteStarter(dir, brand string) (string, error) {
	if strings.TrimSpace(dir) == "" {
		return "", fmt.Errorf("drama init requires a directory")
	}
	if err := os.MkdirAll(dir, 0o755); err != nil {
		return "", err
	}
	path := filepath.Join(dir, "episode.json")
	raw, err := json.MarshalIndent(Starter(brand), "", "  ")
	if err != nil {
		return "", err
	}
	raw = append(raw, '\n')
	if err := os.WriteFile(path, raw, 0o644); err != nil {
		return "", err
	}
	return path, nil
}

// SelfCheck lints the built-in valid and slop fixtures for ssram check.
func SelfCheck() map[string]any {
	valid := Lint(ValidEpisode1())
	legacy := Lint(LegacyValidEpisode1())
	slop := Lint(SlopEpisode())
	ok := valid.OK && len(valid.Warnings) == 0 && legacy.OK && !slop.OK
	rep := map[string]any{
		"ok":              ok,
		"gates":           Gates,
		"valid_ok":        valid.OK,
		"valid_warnings":  len(valid.Warnings),
		"legacy_ok":       legacy.OK,
		"legacy_warnings": len(legacy.Warnings),
		"slop_blocked":    !slop.OK,
		"valid_findings":  len(valid.Findings),
		"slop_findings":   len(slop.Findings),
	}
	if !valid.OK {
		rep["valid_report"] = valid
	}
	if slop.OK {
		rep["error"] = "slop fixture unexpectedly passed"
	}
	return rep
}
