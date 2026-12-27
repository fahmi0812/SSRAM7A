package trend

import (
	"database/sql"
	"encoding/json"
	"fmt"
	"strings"
	"time"

	"github.com/fahmi0812/SSRAM7A/internal/ledger"
)

// Store persists trend rows on the shared SQLite WAL ledger.
type Store struct {
	db *sql.DB
}

func NewStore(led *ledger.Store) *Store {
	return &Store{db: led.SQL()}
}

func (s *Store) UpsertItems(items []Item) error {
	tx, err := s.db.Begin()
	if err != nil {
		return err
	}
	defer func() { _ = tx.Rollback() }()
	// Prune pre-local-first cache rows: legacy IDs look like
	// "live-<index>-<slug>", current IDs embed the observed date
	// ("live-2026-12-25-..."). Without this, old and new copies of
	// the same row both surface in ListItems.
	if _, err := tx.Exec(`DELETE FROM trend_fts WHERE item_id IN (
		SELECT id FROM trend_items
		WHERE id LIKE 'live-%' AND substr(id, 6, 4) NOT GLOB '[0-9][0-9][0-9][0-9]')`); err != nil {
		return err
	}
	if _, err := tx.Exec(`DELETE FROM trend_items
		WHERE id LIKE 'live-%' AND substr(id, 6, 4) NOT GLOB '[0-9][0-9][0-9][0-9]'`); err != nil {
		return err
	}
	for _, it := range items {
		payload, _ := json.Marshal(it)
		if _, err := tx.Exec(`INSERT INTO trend_items(id, source, niche, title, topic, country, platform, rank, score, url, observed_on, payload)
			VALUES(?,?,?,?,?,?,?,?,?,?,?,?)
			ON CONFLICT(id) DO UPDATE SET
				source=excluded.source, niche=excluded.niche, title=excluded.title, topic=excluded.topic,
				country=excluded.country, platform=excluded.platform, rank=excluded.rank, score=excluded.score,
				url=excluded.url, observed_on=excluded.observed_on, payload=excluded.payload`,
			it.ID, it.Source, it.Niche, it.Title, it.Topic, it.Country, it.Platform, it.Rank, it.Score, it.URL, it.ObservedOn, string(payload)); err != nil {
			return err
		}
		_, _ = tx.Exec(`DELETE FROM trend_fts WHERE item_id=?`, it.ID)
		if _, err := tx.Exec(`INSERT INTO trend_fts(item_id, title, topic, niche) VALUES(?,?,?,?)`, it.ID, it.Title, it.Topic, it.Niche); err != nil {
			return err
		}
	}
	return tx.Commit()
}

func (s *Store) ListItems(niche string, limit int) ([]Item, error) {
	if limit <= 0 {
		limit = 20
	}
	q := `SELECT id, source, niche, title, topic, country, platform, rank, score, url, observed_on FROM trend_items`
	args := []any{}
	if strings.TrimSpace(niche) != "" {
		q += ` WHERE lower(niche) LIKE ? OR lower(title) LIKE ? OR lower(topic) LIKE ?`
		like := "%" + strings.ToLower(niche) + "%"
		args = append(args, like, like, like)
	}
	// Freshest first: norm scores are only comparable inside one
	// platform/country/day slice, so a stale high score must not
	// outrank today's rows. Seed rows always sort last.
	q += ` ORDER BY (source = 'seed') ASC, observed_on DESC, score DESC, rank ASC LIMIT ?`
	args = append(args, limit)
	rows, err := s.db.Query(q, args...)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	return scanItems(rows)
}

func (s *Store) SearchItems(query string, limit int) ([]Item, error) {
	if limit <= 0 {
		limit = 10
	}
	fts := ftsQuery(query)
	if fts == "" {
		return s.ListItems("", limit)
	}
	rows, err := s.db.Query(`SELECT i.id, i.source, i.niche, i.title, i.topic, i.country, i.platform, i.rank, i.score, i.url, i.observed_on
		FROM trend_fts f JOIN trend_items i ON i.id = f.item_id
		WHERE trend_fts MATCH ? LIMIT ?`, fts, limit)
	if err != nil {
		return s.ListItems(query, limit)
	}
	defer rows.Close()
	items, err := scanItems(rows)
	if err != nil {
		return nil, err
	}
	if len(items) == 0 {
		return s.ListItems(query, limit)
	}
	return items, nil
}

func scanItems(rows *sql.Rows) ([]Item, error) {
	var out []Item
	for rows.Next() {
		var it Item
		if err := rows.Scan(&it.ID, &it.Source, &it.Niche, &it.Title, &it.Topic, &it.Country, &it.Platform, &it.Rank, &it.Score, &it.URL, &it.ObservedOn); err != nil {
			return nil, err
		}
		out = append(out, it)
	}
	return out, rows.Err()
}

func (s *Store) SaveBedah(res BedahResult) error {
	findings, _ := json.Marshal(res.Findings)
	raw, _ := json.Marshal(res)
	_, err := s.db.Exec(`INSERT INTO trend_bedah(id, created_at, input, input_kind, formula_id, finding_ids, hook, pacing, cta, result_json)
		VALUES(?,?,?,?,?,?,?,?,?,?)`,
		res.ID, time.Now().UTC().Format(time.RFC3339), res.Input, res.InputKind, res.Formula.ID, string(findings), res.Hook, res.Pacing, res.CTA, string(raw))
	return err
}

func (s *Store) SaveIdea(idea Idea) error {
	raw, _ := json.Marshal(idea)
	_, err := s.db.Exec(`INSERT INTO trend_ideas(id, created_at, niche, formula_id, mode, title, brief, payload)
		VALUES(?,?,?,?,?,?,?,?)`,
		idea.ID, time.Now().UTC().Format(time.RFC3339), idea.Niche, idea.FormulaID, idea.Mode, idea.Title, idea.Brief, string(raw))
	return err
}

func (s *Store) SaveHandoff(h Handoff) error {
	raw, _ := json.Marshal(h)
	_, err := s.db.Exec(`INSERT INTO trend_handoffs(id, created_at, idea_id, mode, menu_code, topic, hook_formula, preset, shot_brief, payload, consumed_at)
		VALUES(?,?,?,?,?,?,?,?,?,?,?)`,
		h.ID, h.CreatedAt, h.IdeaID, h.Mode, h.MenuCode, h.Topic, h.HookFormula, h.Preset, h.ShotBrief, string(raw), h.ConsumedAt)
	return err
}

func (s *Store) GetHandoff(id string) (Handoff, error) {
	var h Handoff
	err := s.db.QueryRow(`SELECT id, idea_id, mode, menu_code, topic, hook_formula, preset, shot_brief, created_at, consumed_at
		FROM trend_handoffs WHERE id=?`, id).
		Scan(&h.ID, &h.IdeaID, &h.Mode, &h.MenuCode, &h.Topic, &h.HookFormula, &h.Preset, &h.ShotBrief, &h.CreatedAt, &h.ConsumedAt)
	if err == sql.ErrNoRows {
		return h, fmt.Errorf("handoff %s not found", id)
	}
	return h, err
}

func (s *Store) ListHandoffs(limit int) ([]Handoff, error) {
	if limit <= 0 {
		limit = 20
	}
	rows, err := s.db.Query(`SELECT id, idea_id, mode, menu_code, topic, hook_formula, preset, shot_brief, created_at, consumed_at
		FROM trend_handoffs ORDER BY created_at DESC LIMIT ?`, limit)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	var out []Handoff
	for rows.Next() {
		var h Handoff
		if err := rows.Scan(&h.ID, &h.IdeaID, &h.Mode, &h.MenuCode, &h.Topic, &h.HookFormula, &h.Preset, &h.ShotBrief, &h.CreatedAt, &h.ConsumedAt); err != nil {
			return nil, err
		}
		out = append(out, h)
	}
	return out, rows.Err()
}

func (s *Store) MarkHandoffConsumed(id string) error {
	_, err := s.db.Exec(`UPDATE trend_handoffs SET consumed_at=? WHERE id=?`, time.Now().UTC().Format(time.RFC3339), id)
	return err
}

func ftsQuery(q string) string {
	toks := wordRe.FindAllString(strings.ToLower(q), -1)
	if len(toks) == 0 {
		return ""
	}
	for i, t := range toks {
		toks[i] = t + "*"
	}
	return strings.Join(toks, " ")
}
