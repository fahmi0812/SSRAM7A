package paths

import (
	"fmt"
	"os"
	"path/filepath"
	"runtime"
	"strings"
)

// DataDir returns the writable SSRAM data directory.
// Never defaults to /tmp so Muse installs stay within the zero-/tmp budget.
func DataDir() string {
	if v := os.Getenv("SSRAM_DATA_DIR"); v != "" {
		return v
	}
	home, err := os.UserHomeDir()
	if err != nil || home == "" {
		return filepath.Join(".", ".ssram")
	}
	return filepath.Join(home, ".ssram")
}

// RootFilePath returns the persisted SSRAM repo pointer path inside DataDir.
func RootFilePath() string {
	return filepath.Join(DataDir(), "root")
}

// SaveRoot persists the canonical SSRAM monorepo root to $SSRAM_DATA_DIR/root
// so ssram commands work from any project directory without SSRAM_ROOT.
func SaveRoot(root string) error {
	trimmed := strings.TrimSpace(root)
	if trimmed == "" {
		return fmt.Errorf("empty ssram root")
	}
	abs, err := filepath.Abs(trimmed)
	if err != nil {
		return err
	}
	abs = filepath.Clean(abs)
	if resolved, err := filepath.EvalSymlinks(abs); err == nil {
		abs = resolved
	}
	if !looksLikeRoot(abs) {
		return fmt.Errorf("not a valid SSRAM7A root: %s", abs)
	}
	dir := DataDir()
	if err := os.MkdirAll(dir, 0o755); err != nil {
		return err
	}
	tmp, err := os.CreateTemp(dir, "root-*.tmp")
	if err != nil {
		return err
	}
	tmpName := tmp.Name()
	if _, err := tmp.WriteString(abs + "\n"); err != nil {
		_ = tmp.Close()
		_ = os.Remove(tmpName)
		return err
	}
	if err := tmp.Close(); err != nil {
		_ = os.Remove(tmpName)
		return err
	}
	if err := os.Chmod(tmpName, 0o644); err != nil {
		_ = os.Remove(tmpName)
		return err
	}
	if err := os.Rename(tmpName, RootFilePath()); err != nil {
		_ = os.Remove(tmpName)
		return err
	}
	return nil
}

func readSavedRoot() string {
	raw, err := os.ReadFile(RootFilePath())
	if err != nil {
		return ""
	}
	dir := strings.TrimSpace(string(raw))
	if dir == "" {
		return ""
	}
	if looksLikeRoot(dir) {
		return dir
	}
	return ""
}

// Root finds the SSRAM monorepo root.
func Root() string {
	if v := strings.TrimSpace(os.Getenv("SSRAM_ROOT")); v != "" {
		return v
	}
	if wd, err := os.Getwd(); err == nil {
		if r := walkRoot(wd); r != "" {
			return r
		}
	}
	if exe, err := os.Executable(); err == nil {
		if resolved, rerr := filepath.EvalSymlinks(exe); rerr == nil {
			exe = resolved
		}
		if r := walkRoot(filepath.Dir(exe)); r != "" {
			return r
		}
	}
	if r := readSavedRoot(); r != "" {
		return r
	}
	_, file, _, ok := runtime.Caller(0)
	if ok {
		if r := walkRoot(filepath.Dir(file)); r != "" {
			return r
		}
	}
	wd, _ := os.Getwd()
	return wd
}

func walkRoot(start string) string {
	dir := start
	for i := 0; i < 8; i++ {
		if looksLikeRoot(dir) {
			return dir
		}
		parent := filepath.Dir(dir)
		if parent == dir {
			break
		}
		dir = parent
	}
	return ""
}

func looksLikeRoot(dir string) bool {
	if _, err := os.Stat(filepath.Join(dir, "go.mod")); err != nil {
		return false
	}
	if _, err := os.Stat(filepath.Join(dir, "engines", "studio")); err != nil {
		return false
	}
	return true
}

// StudioHome is the wrapped Muse7 engine directory.
func StudioHome() string {
	if v := os.Getenv("SSRAM_STUDIO_HOME"); v != "" {
		return v
	}
	return filepath.Join(Root(), "engines", "studio")
}

// PythonBin resolves the preferred Python interpreter for studio and worker scripts.
// Order: $SSRAM_PYTHON -> <Root>/.venv -> <DataDir>/.venv -> "python3".
func PythonBin() string {
	if v := strings.TrimSpace(os.Getenv("SSRAM_PYTHON")); v != "" {
		return v
	}
	rel := filepath.Join("bin", "python")
	if runtime.GOOS == "windows" {
		rel = filepath.Join("Scripts", "python.exe")
	}
	for _, base := range []string{Root(), DataDir()} {
		if strings.TrimSpace(base) == "" {
			continue
		}
		cand := filepath.Join(base, ".venv", rel)
		if info, err := os.Stat(cand); err == nil && !info.IsDir() {
			return cand
		}
	}
	return "python3"
}

// EnsureData creates data, tmp, and preview cache directories.
func EnsureData() (string, error) {
	dir := DataDir()
	for _, sub := range []string{"", "tmp", filepath.Join("cache", "previews"), "studio"} {
		if err := os.MkdirAll(filepath.Join(dir, sub), 0o755); err != nil {
			return "", err
		}
	}
	return dir, nil
}
