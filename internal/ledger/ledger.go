package ledger

import (
	"database/sql"
	"fmt"
	"os"
	"path/filepath"
	"time"

	_ "modernc.org/sqlite"
)

// Store is the SQLite WAL + FTS5 persistence layer.
type Store struct {
	db   *sql.DB
	path string
}

// Prefs are the persisted setup and improve-preset choices.
type Prefs struct {
	SetupMode          string
	ImproveMode        string
	CinematicIntensity string
	TransitionStyle    string
	PacingStyle        string
	AudioMode          string
	RemakeAudio        string
	VisualLayer        string
	CameraStyle        string
	VisualStyle        string
}

func DefaultPrefs() Prefs {
	return Prefs{
		SetupMode:          "text",
		ImproveMode:        "auto",
		CinematicIntensity: "brutal",
		TransitionStyle:    "panel_halus",
		PacingStyle:        "adem",
		AudioMode:          "3layer",
		RemakeAudio:        "original_3layer",
		VisualLayer:        "standard",
		CameraStyle:        "standard",
		VisualStyle:        "clean_vector",
	}
}

// Open opens or creates the ledger database.
func Open(path string) (*Store, error) {
	if err := os.MkdirAll(filepath.Dir(path), 0o755); err != nil {
		return nil, err
	}
	db, err := sql.Open("sqlite", path+"?_pragma=busy_timeout(5000)&_pragma=journal_mode(WAL)&_pragma=foreign_keys(ON)")
	if err != nil {
		return nil, err
	}
	s := &Store{db: db, path: path}
	if err := s.migrate(); err != nil {
		_ = db.Close()
		return nil, err
	}
	return s, nil
}

func (s *Store) Close() error {
	if s == nil || s.db == nil {
		return nil
	}
	return s.db.Close()
}

func (s *Store) migrate() error {
	stmts := []string{
		`PRAGMA journal_mode=WAL;`,
		`CREATE TABLE IF NOT EXISTS prefs (
			key TEXT PRIMARY KEY,
			value TEXT NOT NULL
		);`,
		`CREATE TABLE IF NOT EXISTS runs (
			id INTEGER PRIMARY KEY AUTOINCREMENT,
			created_at TEXT NOT NULL,
			command TEXT NOT NULL,
			menu_code TEXT,
			payload TEXT
		);`,
		`CREATE TABLE IF NOT EXISTS pstack_checkpoints (
			run_id TEXT PRIMARY KEY,
			harness TEXT NOT NULL,
			phase TEXT NOT NULL,
			status TEXT NOT NULL,
			evidence TEXT,
			updated_at TEXT NOT NULL
		);`,
		`CREATE VIRTUAL TABLE IF NOT EXISTS skill_fts USING fts5(
			skill_id,
			pack,
			title,
			body,
			tokenize = 'porter'
		);`,
		`CREATE TABLE IF NOT EXISTS trend_items (
			id TEXT PRIMARY KEY,
			source TEXT NOT NULL,
			niche TEXT NOT NULL DEFAULT '',
			title TEXT NOT NULL,
			topic TEXT NOT NULL DEFAULT '',
			country TEXT NOT NULL DEFAULT '',
			platform TEXT NOT NULL DEFAULT '',
			rank INTEGER NOT NULL DEFAULT 0,
			score REAL NOT NULL DEFAULT 0,
			url TEXT NOT NULL DEFAULT '',
			observed_on TEXT NOT NULL DEFAULT '',
			payload TEXT NOT NULL DEFAULT '{}'
		);`,
		`CREATE VIRTUAL TABLE IF NOT EXISTS trend_fts USING fts5(
			item_id,
			title,
			topic,
			niche,
			tokenize = 'porter'
		);`,
		`CREATE TABLE IF NOT EXISTS trend_bedah (
			id TEXT PRIMARY KEY,
			created_at TEXT NOT NULL,
			input TEXT NOT NULL,
			input_kind TEXT NOT NULL,
			formula_id TEXT NOT NULL,
			finding_ids TEXT NOT NULL DEFAULT '[]',
			hook TEXT NOT NULL DEFAULT '',
			pacing TEXT NOT NULL DEFAULT '',
			cta TEXT NOT NULL DEFAULT '',
			result_json TEXT NOT NULL
		);`,
		`CREATE TABLE IF NOT EXISTS trend_ideas (
			id TEXT PRIMARY KEY,
			created_at TEXT NOT NULL,
			niche TEXT NOT NULL DEFAULT '',
			formula_id TEXT NOT NULL DEFAULT '',
			mode TEXT NOT NULL DEFAULT '',
			title TEXT NOT NULL,
			brief TEXT NOT NULL,
			payload TEXT NOT NULL DEFAULT '{}'
		);`,
		`CREATE TABLE IF NOT EXISTS trend_handoffs (
			id TEXT PRIMARY KEY,
			created_at TEXT NOT NULL,
			idea_id TEXT NOT NULL DEFAULT '',
			mode TEXT NOT NULL,
			menu_code TEXT NOT NULL DEFAULT '',
			topic TEXT NOT NULL,
			hook_formula TEXT NOT NULL DEFAULT '',
			preset TEXT NOT NULL DEFAULT '',
			shot_brief TEXT NOT NULL DEFAULT '',
			payload TEXT NOT NULL DEFAULT '{}',
			consumed_at TEXT NOT NULL DEFAULT ''
		);`,
		`CREATE TABLE IF NOT EXISTS render_receipts (
			receipt_id TEXT PRIMARY KEY,
			run_id TEXT NOT NULL DEFAULT '',
			mode TEXT NOT NULL,
			engine TEXT NOT NULL,
			output_path TEXT NOT NULL,
			sha256 TEXT NOT NULL,
			video_qa_ok INTEGER NOT NULL DEFAULT 0,
			anti_rewind_ok INTEGER NOT NULL DEFAULT 0,
			audio_mode TEXT NOT NULL DEFAULT '',
			created_at TEXT NOT NULL
		);`,
		`CREATE INDEX IF NOT EXISTS idx_render_receipts_run ON render_receipts(run_id);`,
		`CREATE INDEX IF NOT EXISTS idx_render_receipts_path ON render_receipts(output_path);`,
		`CREATE TABLE IF NOT EXISTS render_runs (
			run_id TEXT PRIMARY KEY,
			mode TEXT NOT NULL,
			created_at TEXT NOT NULL
		);`,
		`CREATE TABLE IF NOT EXISTS creative_seeds (
			id INTEGER PRIMARY KEY AUTOINCREMENT,
			kind TEXT NOT NULL,
			axes_json TEXT NOT NULL,
			anchor TEXT NOT NULL DEFAULT '',
			setting TEXT NOT NULL DEFAULT '',
			region TEXT NOT NULL DEFAULT '',
			run_id TEXT NOT NULL DEFAULT '',
			created_at TEXT NOT NULL
		);`,
		`CREATE INDEX IF NOT EXISTS idx_creative_seeds_created ON creative_seeds(created_at);`,
		`CREATE TABLE IF NOT EXISTS creative_moves (
			id INTEGER PRIMARY KEY AUTOINCREMENT,
			mode TEXT NOT NULL DEFAULT '',
			default_avoided TEXT NOT NULL DEFAULT '',
			move_summary TEXT NOT NULL DEFAULT '',
			opening_hook TEXT NOT NULL DEFAULT '',
			reason TEXT NOT NULL DEFAULT '',
			run_id TEXT NOT NULL DEFAULT '',
			created_at TEXT NOT NULL
		);`,
		`CREATE INDEX IF NOT EXISTS idx_creative_moves_created ON creative_moves(created_at);`,
		`CREATE TABLE IF NOT EXISTS brain_fresh_atoms (
			id INTEGER PRIMARY KEY AUTOINCREMENT,
			category TEXT NOT NULL,
			value TEXT NOT NULL,
			source TEXT NOT NULL DEFAULT '',
			created_at TEXT NOT NULL,
			expires_at TEXT NOT NULL
		);`,
		`CREATE UNIQUE INDEX IF NOT EXISTS idx_brain_fresh_atoms_cat_val ON brain_fresh_atoms(category, value);`,
		`CREATE TABLE IF NOT EXISTS creative_runs (
			run_id TEXT PRIMARY KEY,
			mode TEXT NOT NULL DEFAULT '',
			created_at TEXT NOT NULL
		);`,
	}
	for _, q := range stmts {
		if _, err := s.db.Exec(q); err != nil {
			return fmt.Errorf("migrate: %w", err)
		}
	}
	if err := s.ensureColumn("render_receipts", "audio_mode", "TEXT NOT NULL DEFAULT ''"); err != nil {
		return err
	}
	if err := s.ensureColumn("render_receipts", "engine", "TEXT NOT NULL DEFAULT ''"); err != nil {
		return err
	}
	return nil
}

func (s *Store) ensureColumn(table, column, decl string) error {
	rows, err := s.db.Query(`PRAGMA table_info(` + table + `)`)
	if err != nil {
		return fmt.Errorf("migrate: %w", err)
	}
	defer rows.Close()
	for rows.Next() {
		var cid int
		var name, ctype string
		var notnull, pk int
		var dflt any
		if err := rows.Scan(&cid, &name, &ctype, &notnull, &dflt, &pk); err != nil {
			return fmt.Errorf("migrate: %w", err)
		}
		if name == column {
			return nil
		}
	}
	if err := rows.Err(); err != nil {
		return fmt.Errorf("migrate: %w", err)
	}
	if _, err := s.db.Exec(`ALTER TABLE ` + table + ` ADD COLUMN ` + column + ` ` + decl); err != nil {
		return fmt.Errorf("migrate: %w", err)
	}
	return nil
}

func (s *Store) SetPref(key, value string) error {
	_, err := s.db.Exec(`INSERT INTO prefs(key, value) VALUES(?, ?)
		ON CONFLICT(key) DO UPDATE SET value=excluded.value`, key, value)
	return err
}

func (s *Store) GetPref(key string) (string, error) {
	var v string
	err := s.db.QueryRow(`SELECT value FROM prefs WHERE key=?`, key).Scan(&v)
	if err == sql.ErrNoRows {
		return "", nil
	}
	return v, err
}

func (s *Store) SavePrefs(p Prefs) error {
	pairs := map[string]string{
		"setup_mode":          p.SetupMode,
		"improve_mode":        p.ImproveMode,
		"cinematic_intensity": p.CinematicIntensity,
		"transition_style":    p.TransitionStyle,
		"pacing_style":        p.PacingStyle,
		"audio_mode":          p.AudioMode,
		"remake_audio":        p.RemakeAudio,
		"visual_layer":        p.VisualLayer,
		"camera_style":        p.CameraStyle,
		"visual_style":        p.VisualStyle,
	}
	for k, v := range pairs {
		if err := s.SetPref(k, v); err != nil {
			return err
		}
	}
	return nil
}

func (s *Store) LoadPrefs() (Prefs, error) {
	p := DefaultPrefs()
	rows, err := s.db.Query(`SELECT key, value FROM prefs`)
	if err != nil {
		return p, err
	}
	defer rows.Close()
	for rows.Next() {
		var k, v string
		if err := rows.Scan(&k, &v); err != nil {
			return p, err
		}
		switch k {
		case "setup_mode":
			p.SetupMode = v
		case "improve_mode":
			p.ImproveMode = v
		case "cinematic_intensity":
			p.CinematicIntensity = v
		case "transition_style":
			p.TransitionStyle = v
		case "pacing_style":
			p.PacingStyle = v
		case "audio_mode":
			p.AudioMode = v
		case "remake_audio":
			p.RemakeAudio = v
		case "visual_layer":
			p.VisualLayer = v
		case "camera_style":
			p.CameraStyle = v
		case "visual_style":
			p.VisualStyle = v
		}
	}
	return p, rows.Err()
}

func (s *Store) RecordRun(command, menu, payload string) error {
	_, err := s.db.Exec(`INSERT INTO runs(created_at, command, menu_code, payload) VALUES(?,?,?,?)`,
		time.Now().UTC().Format(time.RFC3339), command, menu, payload)
	return err
}

// Checkpoint is a Persistence Ultrathink row.
type Checkpoint struct {
	RunID     string
	Harness   string
	Phase     string
	Status    string
	Evidence  string
	UpdatedAt string
}

func (s *Store) SaveCheckpoint(c Checkpoint) error {
	if c.UpdatedAt == "" {
		c.UpdatedAt = time.Now().UTC().Format(time.RFC3339)
	}
	_, err := s.db.Exec(`INSERT INTO pstack_checkpoints(run_id, harness, phase, status, evidence, updated_at)
		VALUES(?,?,?,?,?,?)
		ON CONFLICT(run_id) DO UPDATE SET
			harness=excluded.harness,
			phase=excluded.phase,
			status=excluded.status,
			evidence=excluded.evidence,
			updated_at=excluded.updated_at`,
		c.RunID, c.Harness, c.Phase, c.Status, c.Evidence, c.UpdatedAt)
	return err
}

func (s *Store) LoadCheckpoint(runID string) (Checkpoint, error) {
	var c Checkpoint
	err := s.db.QueryRow(`SELECT run_id, harness, phase, status, evidence, updated_at
		FROM pstack_checkpoints WHERE run_id=?`, runID).
		Scan(&c.RunID, &c.Harness, &c.Phase, &c.Status, &c.Evidence, &c.UpdatedAt)
	return c, err
}

func (s *Store) IndexSkill(id, pack, title, body string) error {
	_, _ = s.db.Exec(`DELETE FROM skill_fts WHERE skill_id=?`, id)
	_, err := s.db.Exec(`INSERT INTO skill_fts(skill_id, pack, title, body) VALUES(?,?,?,?)`, id, pack, title, body)
	return err
}

func (s *Store) SearchSkills(query string, limit int) ([]string, error) {
	if limit <= 0 {
		limit = 5
	}
	rows, err := s.db.Query(`SELECT skill_id FROM skill_fts WHERE skill_fts MATCH ? LIMIT ?`, query, limit)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	var out []string
	for rows.Next() {
		var id string
		if err := rows.Scan(&id); err != nil {
			return nil, err
		}
		out = append(out, id)
	}
	return out, rows.Err()
}

func (s *Store) JournalMode() (string, error) {
	var mode string
	err := s.db.QueryRow(`PRAGMA journal_mode;`).Scan(&mode)
	return mode, err
}

// SQL exposes the underlying database for trend ledger tables.
func (s *Store) SQL() *sql.DB {
	if s == nil {
		return nil
	}
	return s.db
}

// RenderReceipt is a verified official-engine render record.
type RenderReceipt struct {
	ReceiptID    string `json:"receipt_id"`
	RunID        string `json:"run_id"`
	Mode         string `json:"mode"`
	Engine       string `json:"engine"`
	OutputPath   string `json:"output_path"`
	SHA256       string `json:"sha256"`
	VideoQAOK    bool   `json:"video_qa_ok"`
	AntiRewindOK bool   `json:"anti_rewind_ok"`
	AudioMode    string `json:"audio_mode"`
	CreatedAt    string `json:"created_at"`
}

func boolToInt(v bool) int {
	if v {
		return 1
	}
	return 0
}

// SaveRenderReceipt inserts a receipt only after official QA gates pass.
func (s *Store) SaveRenderReceipt(r RenderReceipt) error {
	if r.ReceiptID == "" {
		return fmt.Errorf("receipt_id required")
	}
	if r.CreatedAt == "" {
		r.CreatedAt = time.Now().UTC().Format(time.RFC3339)
	}
	_, err := s.db.Exec(`INSERT INTO render_receipts(
		receipt_id, run_id, mode, engine, output_path, sha256, video_qa_ok, anti_rewind_ok, audio_mode, created_at
	) VALUES(?,?,?,?,?,?,?,?,?,?)`,
		r.ReceiptID, r.RunID, r.Mode, r.Engine, r.OutputPath, r.SHA256,
		boolToInt(r.VideoQAOK), boolToInt(r.AntiRewindOK), r.AudioMode, r.CreatedAt)
	return err
}

func scanReceipt(scanner interface{ Scan(dest ...any) error }) (RenderReceipt, error) {
	var r RenderReceipt
	var vqa, ar int
	err := scanner.Scan(&r.ReceiptID, &r.RunID, &r.Mode, &r.Engine, &r.OutputPath, &r.SHA256, &vqa, &ar, &r.AudioMode, &r.CreatedAt)
	r.VideoQAOK = vqa == 1
	r.AntiRewindOK = ar == 1
	return r, err
}

// FindReceiptByPath returns the newest receipt for an output path.
func (s *Store) FindReceiptByPath(outputPath string) (RenderReceipt, error) {
	row := s.db.QueryRow(`SELECT receipt_id, run_id, mode, engine, output_path, sha256, video_qa_ok, anti_rewind_ok, audio_mode, created_at
		FROM render_receipts WHERE output_path=? ORDER BY created_at DESC LIMIT 1`, outputPath)
	return scanReceipt(row)
}

// FindReceiptByRun returns the newest receipt for a run id.
func (s *Store) FindReceiptByRun(runID string) (RenderReceipt, error) {
	row := s.db.QueryRow(`SELECT receipt_id, run_id, mode, engine, output_path, sha256, video_qa_ok, anti_rewind_ok, audio_mode, created_at
		FROM render_receipts WHERE run_id=? ORDER BY created_at DESC LIMIT 1`, runID)
	return scanReceipt(row)
}

// RegisterRenderRun marks a run as a creator/video mode that requires a receipt.
func (s *Store) RegisterRenderRun(runID, mode string) error {
	if runID == "" {
		return nil
	}
	_, err := s.db.Exec(`INSERT INTO render_runs(run_id, mode, created_at) VALUES(?,?,?)
		ON CONFLICT(run_id) DO UPDATE SET mode=excluded.mode`,
		runID, mode, time.Now().UTC().Format(time.RFC3339))
	return err
}

// RenderRunMode returns the registered creator/video mode for a run, if any.
func (s *Store) RenderRunMode(runID string) (string, error) {
	var mode string
	err := s.db.QueryRow(`SELECT mode FROM render_runs WHERE run_id=?`, runID).Scan(&mode)
	if err == sql.ErrNoRows {
		return "", nil
	}
	return mode, err
}
