package trend

import (
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"time"

	"github.com/fahmi0812/SSRAM7A/internal/paths"
)

const mlInstallHint = "opt-in ML worker is not installed. Create a venv and install workers/bedah-ml/requirements.txt (see workers/bedah-ml/README.md). Deterministic Go bedah does not need this worker."

// WorkerPath is workers/bedah-ml/worker.py.
func WorkerPath(root string) string {
	return filepath.Join(root, "workers", "bedah-ml", "worker.py")
}

func workerPython() string {
	if v := os.Getenv("SSRAM_BEDAH_PYTHON"); v != "" {
		return v
	}
	return paths.PythonBin()
}

// ProbeWorker runs worker.py --probe. Missing ML libs still return ok.
func ProbeWorker(root string) (map[string]any, error) {
	script := WorkerPath(root)
	if _, err := os.Stat(script); err != nil {
		return nil, fmt.Errorf("bedah-ml worker missing at %s", script)
	}
	ctx, cancel := context.WithTimeout(context.Background(), 8*time.Second)
	defer cancel()
	cmd := exec.CommandContext(ctx, workerPython(), script, "--probe")
	cmd.Dir = filepath.Dir(script)
	var stdout, stderr bytes.Buffer
	cmd.Stdout = &stdout
	cmd.Stderr = &stderr
	if err := cmd.Run(); err != nil {
		return nil, fmt.Errorf("worker probe: %v (%s)", err, stderr.String())
	}
	var out map[string]any
	if err := json.Unmarshal(stdout.Bytes(), &out); err != nil {
		return nil, fmt.Errorf("worker probe json: %w", err)
	}
	return out, nil
}

// InvokeDeepML calls the isolated worker. Failures stay graceful.
func InvokeDeepML(root, input string) map[string]any {
	script := WorkerPath(root)
	if _, err := os.Stat(script); err != nil {
		return map[string]any{"ok": false, "error": "worker missing", "hint": mlInstallHint}
	}
	probe, err := ProbeWorker(root)
	if err != nil {
		return map[string]any{"ok": false, "error": err.Error(), "hint": mlInstallHint}
	}
	ready, _ := probe["ml_ready"].(bool)
	kind := ClassifyInput(input)
	if kind != "text" && !ready {
		return map[string]any{
			"ok":       false,
			"error":    "ML packages missing",
			"hint":     mlInstallHint,
			"packages": probe["packages"],
			"probe":    probe,
		}
	}
	req, _ := json.Marshal(map[string]any{"action": "bedah", "input": input})
	ctx, cancel := context.WithTimeout(context.Background(), 45*time.Second)
	defer cancel()
	cmd := exec.CommandContext(ctx, workerPython(), script)
	cmd.Dir = filepath.Dir(script)
	cmd.Stdin = bytes.NewReader(req)
	var stdout, stderr bytes.Buffer
	cmd.Stdout = &stdout
	cmd.Stderr = &stderr
	runErr := cmd.Run()
	var out map[string]any
	if err := json.Unmarshal(stdout.Bytes(), &out); err != nil {
		return map[string]any{"ok": false, "error": "worker returned invalid json", "hint": mlInstallHint, "stderr": stderr.String()}
	}
	if runErr != nil && out["ok"] != true {
		if _, ok := out["hint"]; !ok {
			out["hint"] = mlInstallHint
		}
	}
	return out
}
