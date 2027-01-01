package harness

import (
	"encoding/json"
	"io"
	"os"
	"path/filepath"
	"regexp"

	"github.com/fahmi0812/SSRAM7A/internal/paths"
)

// Installed is one harness tree that ssram update should re-sync.
type Installed struct {
	Target string `json:"target"`
	Pack   string `json:"pack"`
	Dir    string `json:"dir"`
}

type installLedger struct {
	Installs []Installed `json:"installs"`
}

var packFlag = regexp.MustCompile(`--pack\s+([a-z0-9]+)`)

func ledgerPath() string {
	return filepath.Join(paths.DataDir(), "harness-installs.json")
}

func installReceiptPath(dir string) string {
	return filepath.Join(dir, "install.json")
}

// RecordInstall remembers a successful harness install for later updates.
func RecordInstall(target, pack, dir string) error {
	if dir == "" {
		dir = defaultDir(target)
	}
	rec := Installed{Target: target, Pack: pack, Dir: dir}
	raw, err := json.MarshalIndent(rec, "", "  ")
	if err != nil {
		return err
	}
	if err := os.MkdirAll(dir, 0o755); err != nil {
		return err
	}
	if err := os.WriteFile(installReceiptPath(dir), append(raw, '\n'), 0o644); err != nil {
		return err
	}
	led := loadLedger()
	replaced := false
	for i, cur := range led.Installs {
		if cur.Target == target && filepath.Clean(cur.Dir) == filepath.Clean(dir) {
			led.Installs[i] = rec
			replaced = true
			break
		}
	}
	if !replaced {
		led.Installs = append(led.Installs, rec)
	}
	return saveLedger(led)
}

// DetectInstalled returns harnesses already present on disk.
// It prefers recorded install receipts, then default install dirs.
func DetectInstalled() []Installed {
	seen := map[string]bool{}
	var out []Installed
	add := func(rec Installed) {
		if rec.Target == "" || rec.Dir == "" {
			return
		}
		if !ValidTarget(rec.Target) || rec.Target == "all" {
			return
		}
		if rec.Pack == "" || !ValidPack(rec.Pack) {
			rec.Pack = "creator"
		}
		key := rec.Target + "\x00" + filepath.Clean(rec.Dir)
		if seen[key] {
			return
		}
		if !looksInstalled(rec.Target, rec.Dir) {
			return
		}
		seen[key] = true
		out = append(out, rec)
	}
	for _, rec := range loadLedger().Installs {
		add(rec)
	}
	for _, target := range Targets {
		dir := defaultDir(target)
		if rec, ok := readReceipt(dir); ok {
			add(rec)
			continue
		}
		if looksInstalled(target, dir) {
			add(Installed{Target: target, Pack: inferPack(target, dir), Dir: dir})
		}
	}
	return out
}

// ResyncInstalled reinstalls every detected harness with its recorded pack.
// No installed harness is a successful no-op.
func ResyncInstalled(root string, stdout io.Writer) ([]Installed, error) {
	found := DetectInstalled()
	for _, rec := range found {
		if err := Install(Options{
			Root:   root,
			Target: rec.Target,
			Pack:   rec.Pack,
			Dir:    rec.Dir,
			Stdout: stdout,
		}); err != nil {
			return found, err
		}
	}
	return found, nil
}

func loadLedger() installLedger {
	var led installLedger
	raw, err := os.ReadFile(ledgerPath())
	if err != nil {
		return led
	}
	_ = json.Unmarshal(raw, &led)
	return led
}

func saveLedger(led installLedger) error {
	if err := os.MkdirAll(paths.DataDir(), 0o755); err != nil {
		return err
	}
	raw, err := json.MarshalIndent(led, "", "  ")
	if err != nil {
		return err
	}
	return os.WriteFile(ledgerPath(), append(raw, '\n'), 0o644)
}

func readReceipt(dir string) (Installed, bool) {
	var rec Installed
	raw, err := os.ReadFile(installReceiptPath(dir))
	if err != nil {
		return rec, false
	}
	if json.Unmarshal(raw, &rec) != nil {
		return rec, false
	}
	if rec.Dir == "" {
		rec.Dir = dir
	}
	return rec, rec.Target != ""
}

func looksInstalled(target, dir string) bool {
	marker := "AGENTS.md"
	switch target {
	case "grokbot":
		marker = "grokbot.json"
	case "antigravity":
		marker = "plugin.json"
	case "muse":
		marker = "IDENTITY.md"
	case "upcomputer":
		marker = "upcomputer.json"
	}
	_, err := os.Stat(filepath.Join(dir, marker))
	return err == nil
}

func inferPack(target, dir string) string {
	if rec, ok := readReceipt(dir); ok && ValidPack(rec.Pack) {
		return rec.Pack
	}
	for _, name := range []string{"grokbot.json", "plugin.json", "upcomputer.json"} {
		raw, err := os.ReadFile(filepath.Join(dir, name))
		if err != nil {
			continue
		}
		var payload map[string]any
		if json.Unmarshal(raw, &payload) != nil {
			continue
		}
		if pack, _ := payload["pack"].(string); ValidPack(pack) {
			return pack
		}
	}
	raw, err := os.ReadFile(filepath.Join(dir, "AGENTS.md"))
	if err == nil {
		if m := packFlag.FindStringSubmatch(string(raw)); len(m) == 2 && ValidPack(m[1]) {
			return m[1]
		}
	}
	_ = target
	return "creator"
}

// DefaultDir is the install path used when --dir is omitted.
func DefaultDir(target string) string {
	return defaultDir(target)
}

// LocalBin is the README install path for the ssram binary.
func LocalBin() string {
	home, err := os.UserHomeDir()
	if err != nil || home == "" {
		return ""
	}
	return filepath.Join(home, ".local", "bin", "ssram")
}
