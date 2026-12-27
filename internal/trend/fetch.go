package trend

import (
	"context"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"os"
	"path/filepath"
	"sort"
	"strings"
	"sync"
	"time"
)

const defaultLiveURL = "https://trend-radar-8cc6.apps.grok.bot/data/samples.json"
const defaultLocalURL = "http://127.0.0.1:8000/data/samples.json"

// localSamplesFile is the exported board of a local TrendRadar install.
// TREND_RADAR_HOME overrides the default ~/TrendRadar location.
func localSamplesFile() string {
	if v := strings.TrimSpace(os.Getenv("TREND_RADAR_HOME")); v != "" {
		return filepath.Join(v, "public", "data", "samples.json")
	}
	home, err := os.UserHomeDir()
	if err != nil || home == "" {
		return ""
	}
	return filepath.Join(home, "TrendRadar", "public", "data", "samples.json")
}

// DefaultFetcher resolves trend sources local-first.
//
// SSRAM_TREND_URL, when set, is the only source (explicit override).
// Otherwise the local TrendRadar export (file, then local HTTP) is merged
// with the hosted public board: local rows are fresher, hosted rows cover
// platforms a keyless local install misses (YouTube, X, TikTok). Rows are
// deduped and ordered newest first. Seed stays the offline fallback in
// FallbackFetcher.
func DefaultFetcher() Fetcher {
	if v := strings.TrimSpace(os.Getenv("SSRAM_TREND_URL")); v != "" {
		if strings.HasPrefix(v, "file://") {
			return FileFetcher{Path: strings.TrimPrefix(v, "file://")}
		}
		return HTTPFetcher{URL: v, Source: "live"}
	}
	return MergedFetcher{Sources: []Fetcher{
		FileFetcher{},
		HTTPFetcher{URL: defaultLocalURL, Source: "local", Client: &http.Client{Timeout: 800 * time.Millisecond}},
		HTTPFetcher{URL: defaultLiveURL, Source: "live"},
	}}
}

// Fetcher loads trend rows. Tests inject a mock.
type Fetcher interface {
	Fetch(ctx context.Context, niche string, limit int) ([]Item, error)
}

// SeedFetcher always returns the offline board.
type SeedFetcher struct{}

func (SeedFetcher) Fetch(_ context.Context, niche string, limit int) ([]Item, error) {
	return filterItems(SeedItems(), niche, limit), nil
}

// HTTPFetcher pulls a read-only TrendRadar samples board.
type HTTPFetcher struct {
	URL    string
	Source string // item source label; defaults to "live"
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
	source := f.Source
	if source == "" {
		source = "live"
	}
	items, err := parseSamples(body, source)
	if err != nil {
		return nil, err
	}
	return filterItems(items, niche, limit), nil
}

// FileFetcher reads a local TrendRadar export (public/data/samples.json).
type FileFetcher struct {
	Path string // defaults to localSamplesFile()
}

func (f FileFetcher) Fetch(_ context.Context, niche string, limit int) ([]Item, error) {
	path := f.Path
	if path == "" {
		path = localSamplesFile()
	}
	if path == "" {
		return nil, fmt.Errorf("no local TrendRadar samples file")
	}
	body, err := os.ReadFile(path)
	if err != nil {
		return nil, err
	}
	if len(body) > 8<<20 {
		return nil, fmt.Errorf("local samples file too large: %d bytes", len(body))
	}
	items, err := parseSamples(body, "local")
	if err != nil {
		return nil, err
	}
	return filterItems(items, niche, limit), nil
}

// MergedFetcher queries every source in parallel and merges the rows.
// Earlier sources win ties, so local rows beat hosted duplicates.
// A source that errors or returns nothing is skipped; the fetch only
// fails when every source fails.
type MergedFetcher struct {
	Sources []Fetcher
}

func (f MergedFetcher) Fetch(ctx context.Context, niche string, limit int) ([]Item, error) {
	type result struct {
		idx   int
		items []Item
		err   error
	}
	results := make(chan result, len(f.Sources))
	var wg sync.WaitGroup
	for i, src := range f.Sources {
		wg.Add(1)
		go func(idx int, src Fetcher) {
			defer wg.Done()
			items, err := src.Fetch(ctx, "", 0)
			results <- result{idx: idx, items: items, err: err}
		}(i, src)
	}
	wg.Wait()
	close(results)

	bySource := make([][]Item, len(f.Sources))
	var lastErr error
	ok := 0
	for r := range results {
		if r.err != nil || len(r.items) == 0 {
			if r.err != nil {
				lastErr = r.err
			}
			continue
		}
		bySource[r.idx] = r.items
		ok++
	}
	if ok == 0 {
		if lastErr != nil {
			return nil, lastErr
		}
		return nil, fmt.Errorf("no trend source returned rows")
	}

	seen := map[string]int{} // dedupe key -> index in merged
	var merged []Item
	for _, items := range bySource {
		for _, it := range items {
			key := strings.ToLower(it.Platform + "|" + it.Country + "|" + it.ObservedOn + "|" + it.Title)
			if prev, dup := seen[key]; dup {
				if it.Score > merged[prev].Score {
					merged[prev] = it
				}
				continue
			}
			seen[key] = len(merged)
			merged = append(merged, it)
		}
	}
	sort.SliceStable(merged, func(i, j int) bool {
		if merged[i].ObservedOn != merged[j].ObservedOn {
			return merged[i].ObservedOn > merged[j].ObservedOn
		}
		if merged[i].Score != merged[j].Score {
			return merged[i].Score > merged[j].Score
		}
		return merged[i].Rank < merged[j].Rank
	})
	return filterItems(merged, niche, limit), nil
}

// FallbackFetcher tries live, then seed.
type FallbackFetcher struct {
	Live Fetcher
	Seed Fetcher
}

func (f FallbackFetcher) Fetch(ctx context.Context, niche string, limit int) ([]Item, error) {
	live := f.Live
	if live == nil {
		live = DefaultFetcher()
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
	return parseSamples(body, "live")
}

func parseSamples(body []byte, source string) ([]Item, error) {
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
		country := strField(row, "country")
		platform := strField(row, "platform")
		observed := strField(row, "observed_on")
		out = append(out, Item{
			ID:         fmt.Sprintf("%s-%s-%s-%s-%s", source, observed, slug(platform), slug(country), slug(title)),
			Source:     source,
			Niche:      nicheFrom(title, strField(row, "format", "platform")),
			Title:      title,
			Topic:      title,
			Country:    country,
			Platform:   platform,
			Rank:       intField(row, "rank", i+1),
			Score:      floatField(row, "norm_score", "score"),
			URL:        strField(row, "source_url", "url"),
			ObservedOn: observed,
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
