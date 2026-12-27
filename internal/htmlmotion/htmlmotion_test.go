package htmlmotion

import (
	"path/filepath"
	"runtime"
	"testing"
)

func TestPreflightAndWorkerPresent(t *testing.T) {
	_, file, _, _ := runtime.Caller(0)
	root := filepath.Clean(filepath.Join(filepath.Dir(file), "..", ".."))
	t.Setenv("SSRAM_ROOT", root)
	data := t.TempDir()
	t.Setenv("SSRAM_DATA_DIR", data)
	rep := CheckHealth(root)
	if ok, _ := rep["ok"].(bool); !ok {
		t.Fatalf("html-motion health: %+v", rep)
	}
	payload, err := Preflight()
	if err != nil {
		t.Fatal(err)
	}
	if ok, _ := payload["ok"].(bool); !ok {
		t.Fatalf("preflight: %+v", payload)
	}
	if honest, _ := payload["honest"].(bool); !honest {
		t.Fatal("preflight must be honest")
	}
}
