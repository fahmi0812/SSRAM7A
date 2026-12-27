package brain

import (
	"strings"
	"unicode"

	"github.com/fahmi0812/SSRAM7A/internal/ledger"
)

var atomStop = map[string]struct{}{
	"yang": {}, "dan": {}, "dari": {}, "untuk": {}, "dengan": {}, "this": {}, "that": {},
	"with": {}, "from": {}, "into": {}, "the": {}, "and": {}, "for": {}, "video": {},
	"viral": {}, "hari": {}, "ini": {}, "tren": {}, "trend": {}, "cara": {}, "tips": {},
}

// TrendLike is the subset of a trend row the brain needs.
type TrendLike struct {
	Title    string
	Topic    string
	Niche    string
	Platform string
	Country  string
}

func tokens(s string) []string {
	var b strings.Builder
	for _, r := range strings.ToLower(s) {
		if unicode.IsLetter(r) || unicode.IsDigit(r) {
			b.WriteRune(r)
		} else {
			b.WriteByte(' ')
		}
	}
	var out []string
	for _, tok := range strings.Fields(b.String()) {
		if len(tok) < 4 {
			continue
		}
		if _, skip := atomStop[tok]; skip {
			continue
		}
		out = append(out, tok)
	}
	return out
}

func classifyAtom(tok string) string {
	switch {
	case strings.Contains(tok, "warung") || strings.Contains(tok, "pasar") || strings.Contains(tok, "stasiun") ||
		strings.Contains(tok, "halte") || strings.Contains(tok, "kos") || strings.Contains(tok, "gang"):
		return "setting"
	case strings.HasSuffix(tok, "nya") || strings.Contains(tok, "banget") || strings.Contains(tok, "dong"):
		return "idiom"
	default:
		return "noun"
	}
}

// IngestTrends extracts fresh nouns, settings, idioms, and angles from live trends.
func IngestTrends(store *ledger.Store, items []TrendLike, source string) (int, error) {
	if store == nil {
		return 0, nil
	}
	if source == "" {
		source = "trend"
	}
	n := 0
	for _, it := range items {
		blob := strings.TrimSpace(it.Title + " " + it.Topic + " " + it.Niche)
		if blob == "" {
			continue
		}
		if err := store.UpsertFreshAtom("angle", strings.TrimSpace(it.Title), source); err != nil {
			return n, err
		}
		n++
		if it.Niche != "" {
			_ = store.UpsertFreshAtom("setting", it.Niche+" street-level detail", source)
			n++
		}
		for _, tok := range tokens(blob) {
			if err := store.UpsertFreshAtom(classifyAtom(tok), tok, source); err != nil {
				return n, err
			}
			n++
		}
		if it.Platform != "" {
			_ = store.UpsertFreshAtom("idiom", it.Platform+" native pacing", source)
			n++
		}
	}
	return n, nil
}

// Refresh prunes expired atoms and re-ingests from the latest trend titles.
func Refresh(store *ledger.Store, items []TrendLike) (map[string]any, error) {
	pruned, err := store.PruneExpiredAtoms()
	if err != nil {
		return nil, err
	}
	added, err := IngestTrends(store, items, "brain-refresh")
	if err != nil {
		return nil, err
	}
	live, err := store.CountFreshAtoms()
	if err != nil {
		return nil, err
	}
	return map[string]any{
		"ok": true, "pruned": pruned, "ingested": added, "live_atoms": live, "ttl_days": 14,
	}, nil
}
