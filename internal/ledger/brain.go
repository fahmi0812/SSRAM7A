package ledger

import (
	"database/sql"
	"encoding/json"
	"fmt"
	"strings"
	"time"
)

const (
	creativeSeedWindow = 300
	freshAtomTTL       = 14 * 24 * time.Hour
)

// CreativeSeed is one rolled multi-axis brain seed.
type CreativeSeed struct {
	ID        int64             `json:"id"`
	Kind      string            `json:"kind"`
	Axes      map[string]string `json:"axes"`
	AxesJSON  string            `json:"-"`
	Anchor    string            `json:"anchor"`
	Setting   string            `json:"setting"`
	Region    string            `json:"region"`
	RunID     string            `json:"run_id"`
	CreatedAt string            `json:"created_at"`
}

// CreativeMove is one recorded off-default creative move.
type CreativeMove struct {
	ID             int64  `json:"id"`
	Mode           string `json:"mode"`
	DefaultAvoided string `json:"default_avoided"`
	MoveSummary    string `json:"move_summary"`
	OpeningHook    string `json:"opening_hook"`
	Reason         string `json:"reason"`
	RunID          string `json:"run_id"`
	CreatedAt      string `json:"created_at"`
}

// FreshAtom is a live trend noun/setting/idiom/angle with a 14-day TTL.
type FreshAtom struct {
	ID        int64  `json:"id"`
	Category  string `json:"category"`
	Value     string `json:"value"`
	Source    string `json:"source"`
	CreatedAt string `json:"created_at"`
	ExpiresAt string `json:"expires_at"`
}

func nowUTC() string {
	return time.Now().UTC().Format(time.RFC3339)
}

// SaveCreativeSeed inserts a seed and trims the rolling window to 300 rows.
func (s *Store) SaveCreativeSeed(seed CreativeSeed) (int64, error) {
	if seed.CreatedAt == "" {
		seed.CreatedAt = nowUTC()
	}
	if seed.AxesJSON == "" {
		raw, err := json.Marshal(seed.Axes)
		if err != nil {
			return 0, err
		}
		seed.AxesJSON = string(raw)
	}
	res, err := s.db.Exec(`INSERT INTO creative_seeds(kind, axes_json, anchor, setting, region, run_id, created_at)
		VALUES(?,?,?,?,?,?,?)`,
		seed.Kind, seed.AxesJSON, seed.Anchor, seed.Setting, seed.Region, seed.RunID, seed.CreatedAt)
	if err != nil {
		return 0, err
	}
	id, _ := res.LastInsertId()
	_, _ = s.db.Exec(`DELETE FROM creative_seeds WHERE id NOT IN (
		SELECT id FROM creative_seeds ORDER BY id DESC LIMIT ?
	)`, creativeSeedWindow)
	return id, nil
}

func scanSeed(scanner interface{ Scan(dest ...any) error }) (CreativeSeed, error) {
	var seed CreativeSeed
	err := scanner.Scan(&seed.ID, &seed.Kind, &seed.AxesJSON, &seed.Anchor, &seed.Setting, &seed.Region, &seed.RunID, &seed.CreatedAt)
	if err != nil {
		return seed, err
	}
	seed.Axes = map[string]string{}
	_ = json.Unmarshal([]byte(seed.AxesJSON), &seed.Axes)
	return seed, nil
}

// RecentCreativeSeeds returns the newest n seeds, newest first.
func (s *Store) RecentCreativeSeeds(n int) ([]CreativeSeed, error) {
	if n <= 0 {
		n = 12
	}
	rows, err := s.db.Query(`SELECT id, kind, axes_json, anchor, setting, region, run_id, created_at
		FROM creative_seeds ORDER BY id DESC LIMIT ?`, n)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	var out []CreativeSeed
	for rows.Next() {
		seed, err := scanSeed(rows)
		if err != nil {
			return nil, err
		}
		out = append(out, seed)
	}
	return out, rows.Err()
}

// RecentAxisValues returns the last n used values for one seed axis, newest first.
func (s *Store) RecentAxisValues(axis string, n int) ([]string, error) {
	seeds, err := s.RecentCreativeSeeds(n)
	if err != nil {
		return nil, err
	}
	seen := map[string]struct{}{}
	var out []string
	for _, seed := range seeds {
		v := seed.Axes[axis]
		if v == "" {
			switch axis {
			case "anchor":
				v = seed.Anchor
			case "setting":
				v = seed.Setting
			case "region":
				v = seed.Region
			}
		}
		if v == "" {
			continue
		}
		if _, ok := seen[v]; ok {
			continue
		}
		seen[v] = struct{}{}
		out = append(out, v)
	}
	return out, nil
}

// SaveCreativeMove inserts a recorded creative move.
func (s *Store) SaveCreativeMove(m CreativeMove) (int64, error) {
	if m.CreatedAt == "" {
		m.CreatedAt = nowUTC()
	}
	res, err := s.db.Exec(`INSERT INTO creative_moves(mode, default_avoided, move_summary, opening_hook, reason, run_id, created_at)
		VALUES(?,?,?,?,?,?,?)`,
		m.Mode, m.DefaultAvoided, m.MoveSummary, m.OpeningHook, m.Reason, m.RunID, m.CreatedAt)
	if err != nil {
		return 0, err
	}
	return res.LastInsertId()
}

// RecentCreativeMoves returns the newest n moves, newest first.
func (s *Store) RecentCreativeMoves(n int) ([]CreativeMove, error) {
	if n <= 0 {
		n = 12
	}
	rows, err := s.db.Query(`SELECT id, mode, default_avoided, move_summary, opening_hook, reason, run_id, created_at
		FROM creative_moves ORDER BY id DESC LIMIT ?`, n)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	var out []CreativeMove
	for rows.Next() {
		var m CreativeMove
		if err := rows.Scan(&m.ID, &m.Mode, &m.DefaultAvoided, &m.MoveSummary, &m.OpeningHook, &m.Reason, &m.RunID, &m.CreatedAt); err != nil {
			return nil, err
		}
		out = append(out, m)
	}
	return out, rows.Err()
}

// LatestCreativeMoveForRun returns the newest move for a run id.
func (s *Store) LatestCreativeMoveForRun(runID string) (CreativeMove, error) {
	var m CreativeMove
	err := s.db.QueryRow(`SELECT id, mode, default_avoided, move_summary, opening_hook, reason, run_id, created_at
		FROM creative_moves WHERE run_id=? ORDER BY id DESC LIMIT 1`, runID).
		Scan(&m.ID, &m.Mode, &m.DefaultAvoided, &m.MoveSummary, &m.OpeningHook, &m.Reason, &m.RunID, &m.CreatedAt)
	return m, err
}

// UpsertFreshAtom inserts or refreshes a live atom with a 14-day TTL.
func (s *Store) UpsertFreshAtom(category, value, source string) error {
	value = strings.TrimSpace(value)
	category = strings.TrimSpace(category)
	if value == "" || category == "" {
		return nil
	}
	now := time.Now().UTC()
	_, err := s.db.Exec(`INSERT INTO brain_fresh_atoms(category, value, source, created_at, expires_at)
		VALUES(?,?,?,?,?)
		ON CONFLICT(category, value) DO UPDATE SET
			source=excluded.source,
			created_at=excluded.created_at,
			expires_at=excluded.expires_at`,
		category, value, source, now.Format(time.RFC3339), now.Add(freshAtomTTL).Format(time.RFC3339))
	return err
}

// LiveFreshAtoms returns unexpired atoms, optionally filtered by category.
func (s *Store) LiveFreshAtoms(category string) ([]FreshAtom, error) {
	now := nowUTC()
	var rows *sql.Rows
	var err error
	if category == "" {
		rows, err = s.db.Query(`SELECT id, category, value, source, created_at, expires_at
			FROM brain_fresh_atoms WHERE expires_at > ? ORDER BY id DESC`, now)
	} else {
		rows, err = s.db.Query(`SELECT id, category, value, source, created_at, expires_at
			FROM brain_fresh_atoms WHERE expires_at > ? AND category=? ORDER BY id DESC`, now, category)
	}
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	var out []FreshAtom
	for rows.Next() {
		var a FreshAtom
		if err := rows.Scan(&a.ID, &a.Category, &a.Value, &a.Source, &a.CreatedAt, &a.ExpiresAt); err != nil {
			return nil, err
		}
		out = append(out, a)
	}
	return out, rows.Err()
}

// PruneExpiredAtoms deletes atoms past their TTL and returns the deleted count.
func (s *Store) PruneExpiredAtoms() (int64, error) {
	res, err := s.db.Exec(`DELETE FROM brain_fresh_atoms WHERE expires_at <= ?`, nowUTC())
	if err != nil {
		return 0, err
	}
	n, _ := res.RowsAffected()
	return n, nil
}

// CountFreshAtoms returns the live atom count.
func (s *Store) CountFreshAtoms() (int, error) {
	var n int
	err := s.db.QueryRow(`SELECT COUNT(*) FROM brain_fresh_atoms WHERE expires_at > ?`, nowUTC()).Scan(&n)
	return n, err
}

// RegisterCreativeRun marks a run as creative so pstack can enforce BRAIN gates.
func (s *Store) RegisterCreativeRun(runID, mode string) error {
	if strings.TrimSpace(runID) == "" {
		return nil
	}
	_, err := s.db.Exec(`INSERT INTO creative_runs(run_id, mode, created_at) VALUES(?,?,?)
		ON CONFLICT(run_id) DO UPDATE SET mode=excluded.mode`,
		runID, mode, nowUTC())
	return err
}

// CreativeRunMode returns the registered creative mode for a run, if any.
func (s *Store) CreativeRunMode(runID string) (string, error) {
	var mode string
	err := s.db.QueryRow(`SELECT mode FROM creative_runs WHERE run_id=?`, runID).Scan(&mode)
	if err == sql.ErrNoRows {
		return "", nil
	}
	return mode, err
}

// CountCreativeSeeds returns the rolling seed count.
func (s *Store) CountCreativeSeeds() (int, error) {
	var n int
	err := s.db.QueryRow(`SELECT COUNT(*) FROM creative_seeds`).Scan(&n)
	return n, err
}

// MustBrainTables is a migrate helper used by tests.
func (s *Store) MustBrainTables() error {
	for _, table := range []string{"creative_seeds", "creative_moves", "brain_fresh_atoms"} {
		var name string
		err := s.db.QueryRow(`SELECT name FROM sqlite_master WHERE type='table' AND name=?`, table).Scan(&name)
		if err != nil {
			return fmt.Errorf("missing table %s: %w", table, err)
		}
	}
	return nil
}
