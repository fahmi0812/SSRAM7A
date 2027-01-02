package htmlmotion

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

func WorkerDir(root string) string {
	return filepath.Join(root, "workers", "html-motion")
}

func envWithTmp() []string {
	data := paths.DataDir()
	tmp := filepath.Join(data, "tmp")
	_ = os.MkdirAll(tmp, 0o755)
	out := os.Environ()
	out = append(out,
		"TMPDIR="+tmp,
		"TMP="+tmp,
		"TEMP="+tmp,
		"SSRAM_DATA_DIR="+data,
	)
	return out
}

func runPython(timeout time.Duration, args ...string) (map[string]any, error) {
	root := paths.Root()
	dir := WorkerDir(root)
	script := filepath.Join(dir, "render_html_motion.py")
	if _, err := os.Stat(script); err != nil {
		return nil, fmt.Errorf("html-motion worker missing at %s", dir)
	}
	ctx, cancel := context.WithTimeout(context.Background(), timeout)
	defer cancel()
	cmd := exec.CommandContext(ctx, paths.PythonBin(), append([]string{script}, args...)...)
	cmd.Dir = dir
	cmd.Env = envWithTmp()
	var buf bytes.Buffer
	cmd.Stdout = &buf
	cmd.Stderr = &buf
	err := cmd.Run()
	payload := map[string]any{}
	raw := bytes.TrimSpace(buf.Bytes())
	if len(raw) > 0 {
		if jerr := json.Unmarshal(raw, &payload); jerr != nil {
			if idx := bytes.LastIndex(raw, []byte("{")); idx >= 0 {
				_ = json.Unmarshal(raw[idx:], &payload)
			}
			if len(payload) == 0 {
				return nil, fmt.Errorf("html-motion json: %w (%s)", jerr, buf.String())
			}
		}
	}
	if err != nil && len(payload) == 0 {
		return nil, fmt.Errorf("html-motion: %v (%s)", err, buf.String())
	}
	if payload == nil {
		payload = map[string]any{}
	}
	return payload, nil
}

// Preflight reports Playwright/Chromium honestly.
func Preflight() (map[string]any, error) {
	return runPython(30*time.Second, "--preflight")
}

// Render writes frames and a visual MP4 into outDir.
func Render(style, prompt, outDir, audio string, allowPlaceholder bool) (map[string]any, error) {
	args := []string{"--style", style, "--prompt", prompt, "--out", outDir, "--json"}
	if audio != "" {
		args = append(args, "--audio", audio)
	}
	if allowPlaceholder {
		args = append(args, "--allow-placeholder-audio")
	}
	return runPython(90*time.Second, args...)
}

// CheckHealth is used by ssram check. Missing Playwright is not a failure.
func CheckHealth(root string) map[string]any {
	rep := map[string]any{"ok": true, "worker": "workers/html-motion"}
	if _, err := os.Stat(filepath.Join(WorkerDir(root), "render_html_motion.py")); err != nil {
		rep["ok"] = false
		rep["error"] = err.Error()
		return rep
	}
	payload, err := Preflight()
	if err != nil {
		rep["ok"] = false
		rep["error"] = err.Error()
		return rep
	}
	rep["preflight"] = payload
	if ok, _ := payload["ok"].(bool); !ok {
		rep["ok"] = false
	}
	return rep
}
