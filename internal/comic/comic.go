package comic

import (
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"time"

	"github.com/fahmi0812/SSRAM7A/internal/paths"
)

func WorkerDir(root string) string {
	return filepath.Join(root, "workers", "comic")
}

func pythonBin() string {
	if v := os.Getenv("SSRAM_COMIC_PYTHON"); v != "" {
		return v
	}
	return paths.PythonBin()
}

// Run invokes workers/comic/comic.py and parses JSON stdout.
func Run(timeout time.Duration, args ...string) (map[string]any, string, error) {
	root := paths.Root()
	dir := WorkerDir(root)
	script := filepath.Join(dir, "comic.py")
	if _, err := os.Stat(script); err != nil {
		return nil, "", fmt.Errorf("comic worker missing at %s", script)
	}
	ctx, cancel := context.WithTimeout(context.Background(), timeout)
	defer cancel()
	cmdArgs := append([]string{script}, args...)
	cmd := exec.CommandContext(ctx, pythonBin(), cmdArgs...)
	cmd.Dir = root
	cmd.Env = os.Environ()
	var stdout, stderr bytes.Buffer
	cmd.Stdout = &stdout
	cmd.Stderr = &stderr
	err := cmd.Run()
	raw := strings.TrimSpace(stdout.String())
	var payload map[string]any
	if raw != "" {
		if jerr := json.Unmarshal([]byte(raw), &payload); jerr != nil {
			return nil, stderr.String(), fmt.Errorf("comic json: %w (%s)", jerr, raw)
		}
	}
	if err != nil {
		if payload != nil {
			return payload, stderr.String(), nil
		}
		return nil, stderr.String(), fmt.Errorf("comic: %v (%s)", err, stderr.String())
	}
	return payload, stderr.String(), nil
}
