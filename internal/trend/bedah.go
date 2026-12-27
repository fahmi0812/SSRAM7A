package trend

import (
	"os"
	"path/filepath"
	"regexp"
	"strings"
	"unicode"
)

// Match is one scored formula or finding.
type Match struct {
	ID     string  `json:"id"`
	Name   string  `json:"name"`
	Score  float64 `json:"score"`
	Reason string  `json:"reason"`
}

// BedahResult is the deterministic Go formula analysis.
type BedahResult struct {
	ID          string         `json:"id"`
	Input       string         `json:"input"`
	InputKind   string         `json:"input_kind"`
	Text        string         `json:"text"`
	Formula     Match          `json:"formula"`
	Findings    []Match        `json:"findings"`
	Hook        string         `json:"hook"`
	Pacing      string         `json:"pacing"`
	CTA         string         `json:"cta"`
	AntiPattern string         `json:"anti_pattern,omitempty"`
	Engine      string         `json:"engine"`
	DeepML      map[string]any `json:"deep_ml,omitempty"`
}

var wordRe = regexp.MustCompile(`[0-9A-Za-zÀ-ÿ]+`)

var formulaKeywords = map[string][]string{
	"F01": {"hasil", "result", "akhir", "before", "after", "reveal", "craft", "jadi"},
	"F02": {"kucing", "hewan", "animal", "ekspektasi", "reality", "loop", "kaget", "cucumber"},
	"F03": {"asmr", "macro", "emoji", "progress", "jelly", "cokelat", "dekat"},
	"F04": {"rahasia", "99%", "gak tau", "hack", "tangan", "hands", "trik", "edit"},
	"F05": {"3d", "slapstick", "lucu", "konyol", "ai animal", "9 detik"},
	"F06": {"miniatur", "metafora", "explainer", "mikro", "penjelasan"},
	"F07": {"mustahil", "impossible", "pasir", "material", "asmr"},
	"F08": {"anime", "manga", "banner", "twist", "2d", "komik"},
	"F09": {"berita", "news", "parodi", "iklan palsu", "commercial", "tv"},
	"F10": {"peliharaan", "pet", "nostalgia", "transformasi", "galaksi"},
	"F11": {"weird", "surreal", "fourth", "loop", "aneh", "jebakan"},
	"F12": {"vs", "a vs b", "battle", "transisi", "vfx", "bait", "cinematic"},
}

var findingKeywords = map[string][]string{
	"K01": {"sfx", "sound effect", "whoosh", "hemat sfx"},
	"K02": {"ding", "lonceng", "bell", "chime"},
	"K03": {"beat", "ketukan", "cut on beat", "bpm"},
	"K04": {"zoom", "push-in", "push in", "3 detik", "gerak kamera"},
	"K05": {"shake", "vfx", "goyang", "kepadatan"},
}

// ClassifyInput labels url, file, or text.
func ClassifyInput(input string) string {
	s := strings.TrimSpace(input)
	if strings.HasPrefix(s, "http://") || strings.HasPrefix(s, "https://") {
		return "url"
	}
	if st, err := os.Stat(s); err == nil && !st.IsDir() {
		return "file"
	}
	return "text"
}

func readInputText(input string) (kind, text string) {
	kind = ClassifyInput(input)
	switch kind {
	case "file":
		raw, err := os.ReadFile(input)
		if err != nil {
			return kind, filepath.Base(input)
		}
		if len(raw) > 8000 {
			raw = raw[:8000]
		}
		if isMostlyText(raw) {
			return kind, string(raw)
		}
		return kind, filepath.Base(input) + " " + strings.TrimSuffix(filepath.Base(input), filepath.Ext(input))
	case "url":
		return kind, input
	default:
		return kind, input
	}
}

func isMostlyText(raw []byte) bool {
	if len(raw) == 0 {
		return true
	}
	printable := 0
	for _, b := range raw {
		if b == '\n' || b == '\r' || b == '\t' || (b >= 32 && b < 127) || b >= 128 {
			printable++
		}
	}
	return float64(printable)/float64(len(raw)) > 0.85
}

// AnalyzeBedah scores F01–F12 and K01–K05 with zero ML dependencies.
func AnalyzeBedah(lib *Library, input string) BedahResult {
	kind, text := readInputText(input)
	norm := normalize(text)
	best := Match{ID: "F04", Name: "fallback", Score: 0.1, Reason: "default hands-on hack"}
	for _, f := range lib.Formulas {
		score, reason := scoreFormula(norm, f)
		if score > best.Score {
			best = Match{ID: f.ID, Name: f.Name, Score: score, Reason: reason}
		}
	}
	var findings []Match
	for _, k := range lib.Findings {
		score, reason := scoreFinding(norm, k)
		if score >= 0.35 {
			findings = append(findings, Match{ID: k.ID, Name: k.ID, Score: score, Reason: reason})
		}
	}
	if len(findings) == 0 {
		if k := lib.FindingByID("K04"); k != nil {
			findings = append(findings, Match{ID: "K04", Name: "K04", Score: 0.4, Reason: "default opening motion in first 3s"})
		}
	}
	formula := lib.FormulaByID(best.ID)
	hook := ""
	pacing := "Adem & Kebaca (2.0-3.5s)"
	if formula != nil {
		hook = formula.Hook03s
		if formula.DurationS.Target > 0 && formula.DurationS.Target <= 13 {
			pacing = "Cepat"
		}
	}
	cta := detectCTA(norm)
	anti := ""
	if strings.Contains(norm, "slideshow") || strings.Contains(norm, "canva") {
		anti = lib.AntiPatterns[0]
	}
	return BedahResult{
		Input:       input,
		InputKind:   kind,
		Text:        text,
		Formula:     best,
		Findings:    findings,
		Hook:        hook,
		Pacing:      pacing,
		CTA:         cta,
		AntiPattern: anti,
		Engine:      "go-deterministic",
	}
}

func scoreFormula(norm string, f Formula) (float64, string) {
	score := 0.15
	var hits []string
	for _, kw := range formulaKeywords[f.ID] {
		if strings.Contains(norm, kw) {
			score += 0.22
			hits = append(hits, kw)
		}
	}
	for _, tok := range wordRe.FindAllString(strings.ToLower(f.Name+" "+f.Hook03s), -1) {
		if len(tok) < 4 {
			continue
		}
		if strings.Contains(norm, tok) {
			score += 0.08
			hits = append(hits, tok)
		}
	}
	if f.Narration && (strings.Contains(norm, "jelasin") || strings.Contains(norm, "tutorial") || strings.Contains(norm, "cara")) {
		score += 0.1
	}
	if score > 1 {
		score = 1
	}
	reason := "lexical overlap"
	if len(hits) > 0 {
		reason = "matched " + strings.Join(uniq(hits), ", ")
	}
	return score, reason
}

func scoreFinding(norm string, k Finding) (float64, string) {
	score := 0.1
	var hits []string
	for _, kw := range findingKeywords[k.ID] {
		if strings.Contains(norm, kw) {
			score += 0.3
			hits = append(hits, kw)
		}
	}
	if score > 1 {
		score = 1
	}
	reason := "weak signal"
	if len(hits) > 0 {
		reason = "matched " + strings.Join(hits, ", ")
	}
	return score, reason
}

func detectCTA(norm string) string {
	switch {
	case strings.Contains(norm, "komen") || strings.Contains(norm, "comment"):
		return "comment"
	case strings.Contains(norm, "follow") || strings.Contains(norm, "subscribe") || strings.Contains(norm, "ikuti"):
		return "follow"
	case strings.Contains(norm, "beli") || strings.Contains(norm, "checkout") || strings.Contains(norm, "keranjang"):
		return "shop"
	default:
		return "watch-to-end"
	}
}

func normalize(s string) string {
	s = strings.ToLower(s)
	var b strings.Builder
	for _, r := range s {
		if unicode.IsLetter(r) || unicode.IsDigit(r) || r == '%' || unicode.IsSpace(r) {
			b.WriteRune(r)
		} else {
			b.WriteByte(' ')
		}
	}
	return strings.Join(strings.Fields(b.String()), " ")
}

func uniq(in []string) []string {
	seen := map[string]bool{}
	var out []string
	for _, s := range in {
		if seen[s] {
			continue
		}
		seen[s] = true
		out = append(out, s)
	}
	return out
}
