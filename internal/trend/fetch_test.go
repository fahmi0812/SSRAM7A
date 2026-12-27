package trend

import (
	"context"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"testing"
)

func samplesServer(t *testing.T, body string) *httptest.Server {
	t.Helper()
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "application/json")
		_, _ = w.Write([]byte(body))
	}))
	t.Cleanup(srv.Close)
	return srv
}

func TestMergedFetcherLocalFirstDedupeFreshOrder(t *testing.T) {
	local := samplesServer(t, `[
		{"topic":"Fresh Local","platform":"google","country":"ID","observed_on":"2026-12-27","rank":1,"norm_score":2.0},
		{"topic":"Shared Topic","platform":"x","country":"ID","observed_on":"2026-12-25","rank":1,"norm_score":7.0}
	]`)
	hosted := samplesServer(t, `[
		{"topic":"Shared Topic","platform":"x","country":"ID","observed_on":"2026-12-25","rank":1,"norm_score":9.0},
		{"topic":"Hosted Only","platform":"youtube","country":"ID","observed_on":"2026-12-25","rank":2,"norm_score":8.0}
	]`)
	f := MergedFetcher{Sources: []Fetcher{
		HTTPFetcher{URL: local.URL, Source: "local"},
		HTTPFetcher{URL: hosted.URL, Source: "live"},
	}}
	items, err := f.Fetch(context.Background(), "", 10)
	if err != nil {
		t.Fatal(err)
	}
	if len(items) != 3 {
		t.Fatalf("merged=%d items=%+v", len(items), items)
	}
	if items[0].Title != "Fresh Local" || items[0].Source != "local" {
		t.Fatalf("freshest local row must lead: %+v", items[0])
	}
	// Duplicate keeps the higher score.
	found := false
	for _, it := range items {
		if it.Title == "Shared Topic" {
			found = true
			if it.Score != 9.0 {
				t.Fatalf("dedupe kept score=%v, want 9.0", it.Score)
			}
		}
	}
	if !found {
		t.Fatal("shared topic missing after merge")
	}
	if got := sourceLabel(items); got != "local+live" {
		t.Fatalf("sourceLabel=%s", got)
	}
}

func TestMergedFetcherSkipsDeadSource(t *testing.T) {
	hosted := samplesServer(t, `[
		{"topic":"Hosted Only","platform":"youtube","country":"ID","observed_on":"2026-12-25","rank":1,"norm_score":8.0}
	]`)
	f := MergedFetcher{Sources: []Fetcher{
		FileFetcher{Path: filepath.Join(t.TempDir(), "missing.json")},
		HTTPFetcher{URL: hosted.URL, Source: "live"},
	}}
	items, err := f.Fetch(context.Background(), "", 10)
	if err != nil {
		t.Fatal(err)
	}
	if len(items) != 1 || items[0].Source != "live" {
		t.Fatalf("items=%+v", items)
	}
}

func TestFileFetcherAndEnvOverride(t *testing.T) {
	path := filepath.Join(t.TempDir(), "samples.json")
	body := `[{"topic":"From File","platform":"google","country":"ID","observed_on":"2026-12-27","rank":1,"norm_score":2.5}]`
	if err := os.WriteFile(path, []byte(body), 0o644); err != nil {
		t.Fatal(err)
	}
	items, err := FileFetcher{Path: path}.Fetch(context.Background(), "", 10)
	if err != nil {
		t.Fatal(err)
	}
	if len(items) != 1 || items[0].Source != "local" {
		t.Fatalf("items=%+v", items)
	}

	t.Setenv("SSRAM_TREND_URL", "file://"+path)
	items, err = DefaultFetcher().Fetch(context.Background(), "", 10)
	if err != nil {
		t.Fatal(err)
	}
	if len(items) != 1 || items[0].Title != "From File" {
		t.Fatalf("env override items=%+v", items)
	}
}

func TestUpsertPrunesLegacyLiveIDs(t *testing.T) {
	eng := testEngine(t)
	legacy := Item{ID: "live-2-feliz-navidad", Source: "live", Niche: "global", Title: "Feliz Navidad", Topic: "Feliz Navidad", Country: "US", Platform: "x", Rank: 1, Score: 8, ObservedOn: "2026-12-25"}
	current := legacy
	current.ID = "live-2026-12-25-x-us-feliz-navidad"
	if err := eng.Store.UpsertItems([]Item{legacy}); err != nil {
		t.Fatal(err)
	}
	if err := eng.Store.UpsertItems([]Item{current}); err != nil {
		t.Fatal(err)
	}
	items, err := eng.Store.ListItems("", 10)
	if err != nil {
		t.Fatal(err)
	}
	if len(items) != 1 || items[0].ID != current.ID {
		t.Fatalf("items=%+v", items)
	}
}

func TestListItemsFreshBeforeStaleHighScore(t *testing.T) {
	eng := testEngine(t)
	err := eng.Store.UpsertItems([]Item{
		{ID: "old", Source: "live", Niche: "global", Title: "Stale Christmas", Topic: "Stale Christmas", Country: "ID", Platform: "x", Rank: 1, Score: 10, ObservedOn: "2026-12-25"},
		{ID: "new", Source: "local", Niche: "global", Title: "Fresh Today", Topic: "Fresh Today", Country: "ID", Platform: "google", Rank: 1, Score: 2, ObservedOn: "2026-12-27"},
		{ID: "seed", Source: "seed", Niche: "global", Title: "Seed Row", Topic: "Seed Row", Country: "ID", Platform: "tiktok", Rank: 1, Score: 98, ObservedOn: "2026-12-27"},
	})
	if err != nil {
		t.Fatal(err)
	}
	items, err := eng.Store.ListItems("", 10)
	if err != nil {
		t.Fatal(err)
	}
	if len(items) != 3 || items[0].ID != "new" || items[2].ID != "seed" {
		t.Fatalf("order=%+v", items)
	}
}
