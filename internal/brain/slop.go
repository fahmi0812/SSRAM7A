package brain

import (
	"fmt"
	"regexp"
	"strings"
	"unicode/utf8"

	"github.com/fahmi0812/SSRAM7A/internal/ledger"
)

const (
	GateBRAIN01 = "BRAIN-01"
	GateBRAIN02 = "BRAIN-02"
)

// CheckResult is a deterministic anti-slop / anti-generic verdict.
type CheckResult struct {
	OK     bool     `json:"ok"`
	Gate   string   `json:"gate,omitempty"`
	Issues []string `json:"issues,omitempty"`
}

var vagueAvoided = map[string]struct{}{
	"generic": {}, "biasa": {}, "standard": {}, "standar": {}, "default": {},
	"normal": {}, "typical": {}, "biasa saja": {}, "yang biasa": {}, "umum": {},
	"safe": {}, "basic": {}, "simple": {}, "n/a": {}, "none": {}, "todo": {},
}

var slopPatterns = []*regexp.Regexp{
	regexp.MustCompile(`(?i)bukan sekadar .{1,40},?\s*tapi`),
	regexp.MustCompile(`(?i)not just .{1,40},?\s*(it's|it is|but)`),
	regexp.MustCompile(`(?i)di era digital ini`),
	regexp.MustCompile(`(?i)in today's fast-paced world`),
	regexp.MustCompile(`(?i)siap membawa .{0,40} ke level berikutnya`),
	regexp.MustCompile(`(?i)unlock your (full )?potential`),
	regexp.MustCompile(`(?i)game[- ]changer`),
	regexp.MustCompile(`(?i)don't miss out`),
	regexp.MustCompile(`(?i)jangan sampai ketinggalan`),
	regexp.MustCompile(`(?i)like and subscribe`),
	regexp.MustCompile(`(?i)follow for more`),
	regexp.MustCompile(`(?i)komen di bawah`),
	regexp.MustCompile(`(?i)what do you think\??\s*$`),
	regexp.MustCompile(`(?i)siap untuk .{0,30}\?`),
	regexp.MustCompile(`(?i)are you ready to`),
}

var ctaPatterns = []*regexp.Regexp{
	regexp.MustCompile(`(?i)\b(subscribe|follow|like|share|comment)\b.{0,20}(now|today|below)`),
	regexp.MustCompile(`(?i)klik (link|tombol)`),
	regexp.MustCompile(`(?i)tonton sampai habis`),
	regexp.MustCompile(`(?i)watch (until|till) the end`),
}

func fold(s string) string {
	return strings.ToLower(strings.TrimSpace(s))
}

func vagueField(label, value string) string {
	v := strings.TrimSpace(value)
	if v == "" {
		return label + " is empty"
	}
	if utf8.RuneCountInString(v) < 12 {
		return fmt.Sprintf("%s is too short (%d < 12)", label, utf8.RuneCountInString(v))
	}
	if _, ok := vagueAvoided[fold(v)]; ok {
		return label + " is vague/cliche: " + v
	}
	return ""
}

func ruleOfThreePadding(text string) bool {
	// Three short comma-separated praise adjectives is a common slop tell.
	re := regexp.MustCompile(`(?i)\b([a-zA-Z]{4,}),\s+([a-zA-Z]{4,}),\s+(and|dan)\s+([a-zA-Z]{4,})\b`)
	matches := re.FindAllString(text, -1)
	return len(matches) >= 2
}

func hypeClosingQuestion(text string) bool {
	trim := strings.TrimSpace(text)
	if !strings.HasSuffix(trim, "?") {
		return false
	}
	last := trim
	if i := strings.LastIndexAny(trim, ".!\n"); i >= 0 && i+1 < len(trim) {
		last = strings.TrimSpace(trim[i+1:])
	}
	low := fold(last)
	return strings.Contains(low, "siap") || strings.Contains(low, "ready") ||
		strings.Contains(low, "what do you think") || strings.Contains(low, "bagaimana menurut")
}

// CheckDefaultAvoided enforces BRAIN-01 on the named default pick.
func CheckDefaultAvoided(value string) CheckResult {
	if issue := vagueField("default_avoided", value); issue != "" {
		return CheckResult{OK: false, Gate: GateBRAIN01, Issues: []string{issue}}
	}
	return CheckResult{OK: true}
}

// CheckMoveSummary enforces BRAIN-01 on the recorded move.
func CheckMoveSummary(value string) CheckResult {
	if issue := vagueField("move_summary", value); issue != "" {
		return CheckResult{OK: false, Gate: GateBRAIN01, Issues: []string{issue}}
	}
	return CheckText(value)
}

// CheckText flags AI-slop tells in Indonesian and English.
func CheckText(text string) CheckResult {
	var issues []string
	trim := strings.TrimSpace(text)
	if trim == "" {
		return CheckResult{OK: false, Gate: GateBRAIN01, Issues: []string{"text is empty"}}
	}
	for _, re := range slopPatterns {
		if re.MatchString(trim) {
			issues = append(issues, "AI-slop tell: "+re.String())
		}
	}
	for _, re := range ctaPatterns {
		if re.MatchString(trim) {
			issues = append(issues, "generic CTA: "+re.String())
		}
	}
	if ruleOfThreePadding(trim) {
		issues = append(issues, "excessive rule-of-three padding")
	}
	if hypeClosingQuestion(trim) {
		issues = append(issues, "hype closing question")
	}
	if len(issues) > 0 {
		return CheckResult{OK: false, Gate: GateBRAIN01, Issues: issues}
	}
	return CheckResult{OK: true}
}

func similarMove(a, b string) bool {
	aa, bb := fold(a), fold(b)
	if aa == "" || bb == "" {
		return false
	}
	if aa == bb {
		return true
	}
	if strings.Contains(aa, bb) || strings.Contains(bb, aa) {
		return true
	}
	return false
}

// CheckRepetition enforces BRAIN-02 against the last 5 recorded moves.
func CheckRepetition(store *ledger.Store, opening, move string) CheckResult {
	return CheckRepetitionExcept(store, opening, move, "")
}

// CheckRepetitionExcept skips the current run so critic/verify can re-check.
func CheckRepetitionExcept(store *ledger.Store, opening, move, runID string) CheckResult {
	if store == nil {
		return CheckResult{OK: true}
	}
	recent, err := store.RecentCreativeMoves(8)
	if err != nil {
		return CheckResult{OK: false, Gate: GateBRAIN02, Issues: []string{err.Error()}}
	}
	var issues []string
	seen := 0
	for _, m := range recent {
		if runID != "" && m.RunID == runID {
			continue
		}
		seen++
		if seen > 5 {
			break
		}
		if similarMove(opening, m.OpeningHook) {
			issues = append(issues, "opening duplicates a recent creative_move")
		}
		if similarMove(move, m.MoveSummary) {
			issues = append(issues, "angle/move duplicates a recent creative_move")
		}
	}
	if len(issues) > 0 {
		return CheckResult{OK: false, Gate: GateBRAIN02, Issues: issues}
	}
	return CheckResult{OK: true}
}

// ValidateCreativeMove runs BRAIN-01 and BRAIN-02 together.
func ValidateCreativeMove(store *ledger.Store, defaultAvoided, moveSummary, opening, body string) CheckResult {
	var issues []string
	gate := ""
	for _, part := range []CheckResult{
		CheckDefaultAvoided(defaultAvoided),
		CheckMoveSummary(moveSummary),
		CheckText(opening + "\n" + body),
		CheckRepetition(store, opening, moveSummary),
	} {
		if !part.OK {
			issues = append(issues, part.Issues...)
			if gate == "" {
				gate = part.Gate
			}
		}
	}
	if len(issues) > 0 {
		return CheckResult{OK: false, Gate: gate, Issues: issues}
	}
	return CheckResult{OK: true}
}
