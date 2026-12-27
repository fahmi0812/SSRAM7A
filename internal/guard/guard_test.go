package guard

import (
	"os"
	"path/filepath"
	"runtime"
	"testing"
)

func root(t *testing.T) string {
	t.Helper()
	_, file, _, _ := runtime.Caller(0)
	return filepath.Clean(filepath.Join(filepath.Dir(file), "..", ".."))
}

func TestCatalogIntegrityAndBudgets(t *testing.T) {
	rep := CheckCatalog(root(t))
	if !rep.OK {
		t.Fatalf("catalog issues: %v", rep.Issues)
	}
	if rep.SkillCount < 95 {
		t.Fatalf("skill count %d", rep.SkillCount)
	}
	for _, pack := range []string{"creator", "dev", "3d", "trend"} {
		if rep.PackCounts[pack] == 0 {
			t.Fatalf("pack %s empty", pack)
		}
	}
}

func TestNoBinariesCommitted(t *testing.T) {
	if err := CheckNoBinaries(root(t)); err != nil {
		t.Fatal(err)
	}
}

func TestFormulasRegistry(t *testing.T) {
	rep := CheckFormulas(root(t))
	if !rep.OK {
		t.Fatalf("formulas issues: %v", rep.Issues)
	}
	if rep.Formulas != 12 || rep.Findings != 5 {
		t.Fatalf("formulas=%d findings=%d", rep.Formulas, rep.Findings)
	}
}

func TestNoBinariesDetectsELF(t *testing.T) {
	dir := t.TempDir()
	p := filepath.Join(dir, "codebase-memory-mcp")
	if err := os.WriteFile(p, []byte{0x7f, 'E', 'L', 'F', 0, 0, 0, 0}, 0o755); err != nil {
		t.Fatal(err)
	}
	hits, err := FindCommittedBinaries(dir)
	if err != nil {
		t.Fatal(err)
	}
	if len(hits) == 0 {
		t.Fatal("expected ELF detection")
	}
}
