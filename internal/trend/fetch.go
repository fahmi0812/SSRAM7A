package trend

import (
	"context"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"strings"
	"time"
)

const defaultLiveURL = "https://trend-radar-8cc6.apps.grok.bot/data/samples.json"

// Fetcher loads trend rows. Tests inject a mock.
type Fetcher interface {
	Fetch(ctx context.Context, niche string, limit int) ([]Item, error)
}

// SeedFetcher always returns the offline board.
type SeedFetcher struct{}

func (SeedFetcher) Fetch(_ context.Context, niche string, limit int) ([]Item, error) {
	return filterItems(SeedItems(), niche, limit), nil
}

// HTTPFetcher pulls the public read-only TrendRadar samples board.
type HTTPFetcher struct {
	URL    string
	Client *http.Client
}

func (f HTTPFetcher) Fetch(ctx context.Context, niche string, limit int) ([]Item, error) {
	url := f.URL
	if url == "" {
		url = defaultLiveURL
	}
	client := f.Client
	if client == nil {
		client = &http.Client{Timeout: 4 * time.Second}
	}
	req, err := http.NewRequestWithContext(ctx, http.MethodGet, url, nil)
	if err != nil {
		return nil, err
	}
	req.Header.Set("User-Agent", "SSRAM7A-trend/1.0")
	resp, err := client.Do(req)
	if err != nil {
		return nil, err
	}
	defer resp.Body.Close()
	if resp.StatusCode != http.StatusOK {
		return nil, fmt.Errorf("live trends HTTP %d", resp.StatusCode)
	}
	body, err := io.ReadAll(io.LimitReader(resp.Body, 2<<20))
	if err != nil {
		return nil, err
	}
	items, err := parseLiveSamples(body)
	if err != nil {
		return nil, err
	}
	return filterItems(items, niche, limit), nil
}

// FallbackFetcher tries live, then seed.
type FallbackFetcher struct {
	Live Fetcher
	Seed Fetcher
}

func (f FallbackFetcher) Fetch(ctx context.Context, niche string, limit int) ([]Item, error) {
	live := f.Live
	if live == nil {
		live = HTTPFetcher{}
	}
	seed := f.Seed
	if seed == nil {
		seed = SeedFetcher{}
	}
	items, err := live.Fetch(ctx, niche, limit)
	if err == nil && len(items) > 0 {
		return items, nil
	}
	return seed.Fetch(ctx, niche, limit)
}

func parseLiveSamples(body []byte) ([]Item, error) {
	var rows []map[string]any
	if err := json.Unmarshal(body, &rows); err != nil {
		var wrap struct {
			Samples []map[string]any `json:"samples"`
			Items   []map[string]any `json:"items"`
		}
		if err2 := json.Unmarshal(body, &wrap); err2 != nil {
			return nil, err
		}
		if len(wrap.Samples) > 0 {
			rows = wrap.Samples
		} else {
			rows = wrap.Items
		}
	}
	out := make([]Item, 0, len(rows))
	for i, row := range rows {
		title := strField(row, "topic", "title", "hook")
		if title == "" {
			continue
		}
		out = append(out, Item{
			ID:         fmt.Sprintf("live-%d-%s", i+1, slug(title)),
			Source:     "live",
			Niche:      nicheFrom(title, strField(row, "format", "platform")),
			Title:      title,
			Topic:      title,
			Country:    strField(row, "country"),
			Platform:   strField(row, "platform"),
			Rank:       intField(row, "rank", i+1),
			Score:      floatField(row, "norm_score", "score"),
			URL:        strField(row, "source_url", "url"),
			ObservedOn: strField(row, "observed_on"),
		})
	}
	return out, nil
}

func filterItems(items []Item, niche string, limit int) []Item {
	niche = strings.ToLower(strings.TrimSpace(niche))
	var out []Item
	for _, it := range items {
		if niche != "" && !strings.Contains(strings.ToLower(it.Niche+" "+it.Title+" "+it.Topic), niche) {
			continue
		}
		out = append(out, it)
		if limit > 0 && len(out) >= limit {
			break
		}
	}
	if len(out) == 0 && niche != "" {
		return filterItems(items, "", limit)
	}
	return out
}

func strField(row map[string]any, keys ...string) string {
	for _, k := range keys {
		if v, ok := row[k]; ok && v != nil {
			s := strings.TrimSpace(fmt.Sprint(v))
			if s != "" && s != "<nil>" {
				return s
			}
		}
	}
	return ""
}

func intField(row map[string]any, key string, fallback int) int {
	v, ok := row[key]
	if !ok || v == nil {
		return fallback
	}
	switch n := v.(type) {
	case float64:
		return int(n)
	case int:
		return n
	default:
		return fallback
	}
}

func floatField(row map[string]any, keys ...string) float64 {
	for _, k := range keys {
		v, ok := row[k]
		if !ok || v == nil {
			continue
		}
		if n, ok := v.(float64); ok {
			return n
		}
	}
	return 0
}

func slug(s string) string {
	s = strings.ToLower(s)
	var b strings.Builder
	for _, r := range s {
		if (r >= 'a' && r <= 'z') || (r >= '0' && r <= '9') {
			b.WriteRune(r)
		} else if b.Len() > 0 && b.String()[b.Len()-1] != '-' {
			b.WriteByte('-')
		}
		if b.Len() >= 24 {
			break
		}
	}
	return strings.Trim(b.String(), "-")
}

func nicheFrom(title, hint string) string {
	q := strings.ToLower(title + " " + hint)
	switch {
	case strings.Contains(q, "komik") || strings.Contains(q, "manhwa") || strings.Contains(q, "anime"):
		return "komik"
	case strings.Contains(q, "kopi") || strings.Contains(q, "masak") || strings.Contains(q, "food"):
		return "food"
	case strings.Contains(q, "ai") || strings.Contains(q, "hp") || strings.Contains(q, "edit"):
		return "tech"
	default:
		return "global"
	}
}
