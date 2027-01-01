package paths

import (
	"os"
	"path/filepath"
	"testing"
)

func TestSaveRootAndResolveFromUnrelatedDir(t *testing.T) {
	validRoot := t.TempDir()
	if err := os.WriteFile(filepath.Join(validRoot, "go.mod"), []byte("module test\n"), 0o644); err != nil {
		t.Fatal(err)
	}
	if err := os.MkdirAll(filepath.Join(validRoot, "engines", "studio"), 0o755); err != nil {
		t.Fatal(err)
	}
	if resolved, err := filepath.EvalSymlinks(validRoot); err == nil {
		validRoot = resolved
	}

	dataDir := t.TempDir()
	t.Setenv("SSRAM_DATA_DIR", dataDir)
	t.Setenv("SSRAM_ROOT", "")

	// Invalid dir must fail SaveRoot
	if err := SaveRoot(t.TempDir()); err == nil {
		t.Fatalf("expected SaveRoot to reject invalid dir")
	}

	if err := SaveRoot(validRoot); err != nil {
		t.Fatalf("SaveRoot: %v", err)
	}

	unrelated := t.TempDir()
	origWD, err := os.Getwd()
	if err != nil {
		t.Fatal(err)
	}
	if err := os.Chdir(unrelated); err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { _ = os.Chdir(origWD) })

	if got := Root(); got != validRoot {
		t.Fatalf("Root() = %q, want %q", got, validRoot)
	}

	// Removing validRoot causes readSavedRoot() to safely return ""
	if err := os.RemoveAll(validRoot); err != nil {
		t.Fatal(err)
	}
	if got := readSavedRoot(); got != "" {
		t.Fatalf("expected stale saved root to return empty, got %q", got)
	}
}
