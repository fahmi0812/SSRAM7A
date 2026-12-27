package trend

import (
	"fmt"
	"strings"
)

// Idea is a structured content brief mapped onto menu 1–5.
type Idea struct {
	ID         string   `json:"id"`
	Niche      string   `json:"niche"`
	FormulaID  string   `json:"formula_id"`
	FindingIDs []string `json:"finding_ids"`
	Mode       string   `json:"mode"`
	MenuCode   string   `json:"menu_code"`
	Title      string   `json:"title"`
	Hook       string   `json:"hook"`
	Brief      string   `json:"brief"`
	ShotBrief  string   `json:"shot_brief"`
	Preset     string   `json:"preset"`
}

// Handoff is a saved /riset -> /buat bridge row.
type Handoff struct {
	ID          string `json:"id"`
	IdeaID      string `json:"idea_id"`
	Mode        string `json:"mode"`
	MenuCode    string `json:"menu_code"`
	Topic       string `json:"topic"`
	HookFormula string `json:"hook_formula"`
	Preset      string `json:"preset"`
	ShotBrief   string `json:"shot_brief"`
	CreatedAt   string `json:"created_at"`
	ConsumedAt  string `json:"consumed_at,omitempty"`
}

var modeAliases = map[string]string{
	"1": "ugc", "1a": "ugc", "1b": "ugc", "1c": "ugc", "1d": "ugc", "1e": "ugc",
	"2": "komik", "2a": "komik", "2b": "komik", "2c": "komik", "2d": "komik", "2e": "komik",
	"3": "kartun", "3a": "kartun", "3b": "kartun", "3c": "kartun", "3d": "kartun",
	"4": "remake", "4a": "remake", "4b": "remake", "4c": "remake", "4d": "remake",
	"5": "clip", "5a": "clip", "5b": "clip", "5c": "clip",
	"ugc": "ugc", "komik": "komik", "kartun": "kartun", "remake": "remake", "clip": "clip", "sosmed": "sosmed",
}

// NormalizeMode maps 1–5 / 1A–5C onto make modes.
func NormalizeMode(mode string) string {
	return modeAliases[strings.ToLower(strings.TrimSpace(mode))]
}

func formulaMode(formulaID, niche, requested string) (mode, menu string) {
	if m := NormalizeMode(requested); m != "" {
		return m, menuFor(m, formulaID, niche)
	}
	n := strings.ToLower(niche)
	switch {
	case strings.Contains(n, "komik") || formulaID == "F08":
		return "komik", "2A"
	case formulaID == "F12" || strings.Contains(n, "ugc"):
		return "ugc", "1D"
	case formulaID == "F04" || formulaID == "F01":
		return "ugc", "1B"
	case strings.Contains(n, "clip"):
		return "clip", "5A"
	case formulaID == "F05" || formulaID == "F11":
		return "kartun", "3B"
	default:
		return "remake", "4A"
	}
}

func menuFor(mode, formulaID, niche string) string {
	switch mode {
	case "ugc":
		if formulaID == "F12" {
			return "1D"
		}
		return "1A"
	case "komik":
		return "2A"
	case "kartun":
		return "3B"
	case "remake":
		return "4A"
	case "clip":
		return "5A"
	default:
		return "1A"
	}
}

// GenerateIdeas builds structured briefs from formulas and optional niche.
func GenerateIdeas(lib *Library, niche, formulaID, mode string, trends []Item) []Idea {
	niche = strings.TrimSpace(niche)
	if niche == "" {
		niche = "tech"
	}
	var formulas []Formula
	if formulaID != "" {
		if f := lib.FormulaByID(formulaID); f != nil {
			formulas = append(formulas, *f)
		} else if k := lib.FindingByID(formulaID); k != nil {
			// K-ids still produce a brief using F04 as the visual chassis.
			if f := lib.FormulaByID("F04"); f != nil {
				formulas = append(formulas, *f)
			}
		}
	}
	if len(formulas) == 0 {
		formulas = lib.Formulas
		if len(formulas) > 5 {
			formulas = formulas[:5]
		}
	}
	topic := niche
	if len(trends) > 0 {
		topic = trends[0].Title
	}
	var ideas []Idea
	for i, f := range formulas {
		mk, menu := formulaMode(f.ID, niche, mode)
		title := fmt.Sprintf("%s · %s", f.Name, topic)
		hook := f.Hook03s
		shot := strings.Join(f.Structure, " | ")
		brief := fmt.Sprintf("Mode %s (%s). Formula %s. Hook 0-3s: %s. Topic: %s. CTA watch-to-end. Opening motion K04.", mk, menu, f.ID, hook, topic)
		ideas = append(ideas, Idea{
			ID:         fmt.Sprintf("idea-%s-%d", strings.ToLower(f.ID), i+1),
			Niche:      niche,
			FormulaID:  f.ID,
			FindingIDs: []string{"K04", "K02"},
			Mode:       mk,
			MenuCode:   menu,
			Title:      title,
			Hook:       hook,
			Brief:      brief,
			ShotBrief:  shot,
			Preset:     "Kontrol Auto · Intensitas Brutal · Pacing Adem & Kebaca · Audio 3-Layer",
		})
	}
	return ideas
}

// HandoffFromIdea snapshots an idea for `ssram make --from-trend`.
func HandoffFromIdea(idea Idea) Handoff {
	return Handoff{
		IdeaID:      idea.ID,
		Mode:        idea.Mode,
		MenuCode:    idea.MenuCode,
		Topic:       idea.Title,
		HookFormula: idea.FormulaID,
		Preset:      idea.Preset,
		ShotBrief:   idea.ShotBrief,
	}
}
