package paths

import (
	"os"
	"path/filepath"
	"runtime"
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

// Root finds the SSRAM monorepo root.
func Root() string {
	if v := os.Getenv("SSRAM_ROOT"); v != "" {
		return v
	}
	if wd, err := os.Getwd(); err == nil {
		if r := walkRoot(wd); r != "" {
			return r
		}
	}
	if exe, err := os.Executable(); err == nil {
		if r := walkRoot(filepath.Dir(exe)); r != "" {
			return r
		}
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
