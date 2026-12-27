package pstack

import (
	"path/filepath"
	"testing"

	"github.com/fahmi0812/SSRAM7A/internal/ledger"
)

func engine(t *testing.T) *Engine {
	t.Helper()
	store, err := ledger.Open(filepath.Join(t.TempDir(), "t.db"))
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { _ = store.Close() })
	return &Engine{Store: store}
}

func TestMuseFailClosed(t *testing.T) {
	e := engine(t)
	c, err := e.Start("r1", "muse")
	if err != nil {
		t.Fatal(err)
	}
	if err := CanStop(c); err == nil {
		t.Fatal("TODO stop must fail closed")
	}
	if _, err := e.AdvanceTo("r1", "critic", "skip"); err == nil {
		t.Fatal("skipped phase must fail")
	}
	if _, err := e.Verify("r1", "too early"); err == nil {
		t.Fatal("verify before phases must fail")
	}
	for _, ev := range []string{"plan notes", "build notes", "critic notes"} {
		if _, err := e.Advance("r1", ev); err != nil {
			t.Fatal(err)
		}
	}
	if _, err := e.Verify("r1", ""); err == nil {
		t.Fatal("DONE without evidence must fail")
	}
	done, err := e.Verify("r1", "tests passed: go test ./...")
	if err != nil {
		t.Fatal(err)
	}
	if err := CanStop(done); err != nil {
		t.Fatal(err)
	}

	if _, err := e.Start("r2", "muse"); err != nil {
		t.Fatal(err)
	}
	if _, err := e.Block("r2", ""); err == nil {
		t.Fatal("BLOCKED without evidence must fail")
	}
	blocked, err := e.Block("r2", "ffmpeg missing on PATH")
	if err != nil {
		t.Fatal(err)
	}
	if err := CanStop(blocked); err != nil {
		t.Fatal(err)
	}
}

func TestMultiModelRoles(t *testing.T) {
	roles := MultiModelRoles("cursor")
	if len(roles) != 4 {
		t.Fatalf("want 4 roles, got %d", len(roles))
	}
	want := map[string]bool{"planner": true, "builder": true, "critic": true, "verifier": true}
	for _, r := range roles {
		if !want[r.Role] {
			t.Fatalf("unexpected role %s", r.Role)
		}
		if r.Reasoning == "" || r.Model == "" {
			t.Fatal("role missing model or reasoning")
		}
	}
	if !IsSingleModel("muse") {
		t.Fatal("muse should be single-model tier")
	}
}
