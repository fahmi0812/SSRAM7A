package trend

import (
	"context"
	"crypto/rand"
	"encoding/hex"
	"fmt"
	"os"
	"strings"
	"time"

	"github.com/fahmi0812/SSRAM7A/internal/brain"
	"github.com/fahmi0812/SSRAM7A/internal/ledger"
	"github.com/fahmi0812/SSRAM7A/internal/paths"
)

// Engine is the Go TrendRadar core.
type Engine struct {
	Root    string
	Library *Library
	Ledger  *ledger.Store
	Store   *Store
	Fetcher Fetcher
}

// Open loads formulas and the shared ledger.
func Open(root string, led *ledger.Store) (*Engine, error) {
	if root == "" {
		root = paths.Root()
	}
	lib, err := LoadFormulas(DefaultFormulasPath(root))
	if err != nil {
		return nil, err
	}
	offline := os.Getenv("SSRAM_TREND_OFFLINE") == "1"
	var fetcher Fetcher = FallbackFetcher{}
	if offline {
		fetcher = SeedFetcher{}
	}
	return &Engine{
		Root:    root,
		Library: lib,
		Ledger:  led,
		Store:   NewStore(led),
		Fetcher: fetcher,
	}, nil
}

// Today ingests live/cached/seed trends.
func (e *Engine) Today(niche string, limit int) ([]Item, string, error) {
	if limit <= 0 {
		limit = 10
	}
	ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
	defer cancel()
	items, err := e.Fetcher.Fetch(ctx, niche, limit)
	source := sourceLabel(items)
	if err != nil || len(items) == 0 {
		items, err = SeedFetcher{}.Fetch(ctx, niche, limit)
		source = "seed"
		if err != nil {
			return nil, "", err
		}
	}
	if err := e.Store.UpsertItems(items); err != nil {
		return nil, "", err
	}
	_, _ = brain.IngestTrends(e.Ledger, trendLikes(items), source)
	cached, err := e.Store.ListItems(niche, limit)
	if err != nil {
		return items, source, nil
	}
	if len(cached) > 0 {
		return cached, source, nil
	}
	return items, source, nil
}

// sourceLabel names where fetched rows came from: local TrendRadar,
// the hosted board, both merged, or the offline seed.
func sourceLabel(items []Item) string {
	local, live, seed := false, false, false
	for _, it := range items {
		switch it.Source {
		case "local":
			local = true
		case "seed":
			seed = true
		default:
			live = true
		}
	}
	switch {
	case local && live:
		return "local+live"
	case local:
		return "local"
	case live:
		return "live"
	case seed:
		return "seed"
	default:
		return "live"
	}
}

// Bedah runs the deterministic matcher and optional deep ML.
func (e *Engine) Bedah(input string, deepML bool) (BedahResult, error) {
	input = strings.TrimSpace(input)
	if input == "" {
		return BedahResult{}, fmt.Errorf("usage: ssram trend bedah <url|file|text>")
	}
	res := AnalyzeBedah(e.Library, input)
	res.ID = "bd_" + randID()
	if deepML {
		res.DeepML = InvokeDeepML(e.Root, input)
	}
	if err := e.Store.SaveBedah(res); err != nil {
		return res, err
	}
	return res, nil
}

// Ide generates ideas and optional handoffs.
func (e *Engine) Ide(niche, formula, mode string, handoff bool) ([]Idea, []Handoff, error) {
	trends, _, _ := e.Today(niche, 5)
	ideas := GenerateIdeas(e.Library, niche, formula, mode, trends)
	var hands []Handoff
	for i := range ideas {
		seed, _ := brain.Roll(e.Ledger, brain.SeedOptions{Kind: "idea", RunID: "trend-ide"})
		avoided := "the first generic " + ideas[i].FormulaID + " hook about " + ideas[i].Niche
		ideas[i].Title = ideas[i].Title + " · " + seed.Anchor
		ideas[i].Hook = ideas[i].Hook + " | angle: " + seed.Setting + " / " + seed.Region
		ideas[i].Brief = ideas[i].Brief + " Default avoided: " + avoided + ". Fresh seed: " + seed.AngleLine() + "."
		ideas[i].ShotBrief = ideas[i].ShotBrief + " | setting " + seed.Setting + " | anchor " + seed.Anchor
		ideas[i].ID = "idea_" + randID()
		if err := e.Store.SaveIdea(ideas[i]); err != nil {
			return nil, nil, err
		}
		if handoff {
			h := HandoffFromIdea(ideas[i])
			h.ID = "th_" + randID()
			h.CreatedAt = time.Now().UTC().Format(time.RFC3339)
			if err := e.Store.SaveHandoff(h); err != nil {
				return nil, nil, err
			}
			hands = append(hands, h)
		}
	}
	return ideas, hands, nil
}

// LoadHandoff returns a saved brief for make --from-trend.
func (e *Engine) LoadHandoff(id string) (Handoff, error) {
	return e.Store.GetHandoff(id)
}

func trendLikes(items []Item) []brain.TrendLike {
	out := make([]brain.TrendLike, 0, len(items))
	for _, it := range items {
		out = append(out, brain.TrendLike{
			Title: it.Title, Topic: it.Topic, Niche: it.Niche, Platform: it.Platform, Country: it.Country,
		})
	}
	return out
}

// RefreshBrain re-ingests live trend atoms and prunes expired rows.
func (e *Engine) RefreshBrain() (map[string]any, error) {
	items, _, err := e.Today("", 20)
	if err != nil {
		return nil, err
	}
	return brain.Refresh(e.Ledger, trendLikes(items))
}

func randID() string {
	var b [6]byte
	if _, err := rand.Read(b[:]); err != nil {
		return fmt.Sprintf("%d", time.Now().UnixNano())
	}
	return hex.EncodeToString(b[:])
}
