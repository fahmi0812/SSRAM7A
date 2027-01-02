package motion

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

// HealthReport is workers/motion-2d health.
type HealthReport struct {
	OK     bool           `json:"ok"`
	Worker string         `json:"worker"`
	Props  int            `json:"props"`
	Linter bool           `json:"linter"`
	Modes  []string       `json:"modes"`
	FK     map[string]any `json:"fk_self_test"`
	Issues []string       `json:"issues,omitempty"`
	Raw    map[string]any `json:"-"`
}

// Options for kartun preview/render.
type Options struct {
	Submode     string
	Prompt      string
	Improve     string
	Intensity   string
	Transition  string
	Pacing      string
	Audio       string
	VisualLayer string
	CameraStyle string
	VisualStyle string
	Preview     bool
	Render      bool
	OutDir      string
	FromTrend   string
	Timeline    string
}

func WorkerDir(root string) string {
	return filepath.Join(root, "workers", "motion-2d")
}

func pythonBin() string {
	if v := os.Getenv("SSRAM_MOTION_PYTHON"); v != "" {
		return v
	}
	return paths.PythonBin()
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

func runPython(timeout time.Duration, args ...string) (map[string]any, string, error) {
	root := paths.Root()
	dir := WorkerDir(root)
	if _, err := os.Stat(filepath.Join(dir, "harness.py")); err != nil {
		return nil, "", fmt.Errorf("motion-2d worker missing at %s", dir)
	}
	ctx, cancel := context.WithTimeout(context.Background(), timeout)
	defer cancel()
	cmd := exec.CommandContext(ctx, pythonBin(), args...)
	cmd.Dir = dir
	cmd.Env = envWithTmp()
	var stdout, stderr bytes.Buffer
	cmd.Stdout = &stdout
	cmd.Stderr = &stderr
	err := cmd.Run()
	raw := strings.TrimSpace(stdout.String())
	var payload map[string]any
	if raw != "" {
		if jerr := json.Unmarshal([]byte(raw), &payload); jerr != nil {
			return nil, stderr.String(), fmt.Errorf("motion-2d json: %w (%s)", jerr, raw)
		}
	}
	if err != nil {
		if payload != nil {
			return payload, stderr.String(), nil
		}
		return nil, stderr.String(), fmt.Errorf("motion-2d: %v (%s)", err, stderr.String())
	}
	return payload, stderr.String(), nil
}

// CheckHealth verifies props >= 30, FK self-test, and linter availability.
func CheckHealth(root string) HealthReport {
	rep := HealthReport{Worker: "motion-2d"}
	dir := WorkerDir(root)
	for _, name := range []string{"harness.py", "rig.py", "rig.js", "lint.py", "props.json", "timeline_schema.json"} {
		if _, err := os.Stat(filepath.Join(dir, name)); err != nil {
			rep.Issues = append(rep.Issues, "missing "+name)
		}
	}
	if len(rep.Issues) > 0 {
		return rep
	}
	payload, stderr, err := runPython(12*time.Second, "harness.py", "--health")
	if err != nil {
		rep.Issues = append(rep.Issues, err.Error())
		if stderr != "" {
			rep.Issues = append(rep.Issues, stderr)
		}
		return rep
	}
	rep.Raw = payload
	rep.OK, _ = payload["ok"].(bool)
	if n, ok := payload["props"].(float64); ok {
		rep.Props = int(n)
	}
	rep.Linter, _ = payload["linter"].(bool)
	if modes, ok := payload["modes"].([]any); ok {
		for _, m := range modes {
			if s, ok := m.(string); ok {
				rep.Modes = append(rep.Modes, s)
			}
		}
	}
	if fk, ok := payload["fk_self_test"].(map[string]any); ok {
		rep.FK = fk
		if okFK, _ := fk["ok"].(bool); !okFK {
			rep.OK = false
			rep.Issues = append(rep.Issues, "FK self-test failed")
		}
	}
	if rep.Props < 30 {
		rep.OK = false
		rep.Issues = append(rep.Issues, fmt.Sprintf("props count %d < 30", rep.Props))
	}
	if !rep.Linter {
		rep.OK = false
		rep.Issues = append(rep.Issues, "linter unavailable")
	}
	return rep
}

func normalizeSubmode(s string) string {
	s = strings.ToUpper(strings.TrimSpace(s))
	switch s {
	case "3A", "3B", "3C", "3D":
		return s
	case "A", "STICKMAN", "EXPLAINER":
		return "3A"
	case "B", "STORY", "STORYTIME", "SKETSA":
		return "3B"
	case "C", "INFOGRAPHIC":
		return "3C"
	case "D", "2.5D", "SHOWCASE":
		return "3D"
	default:
		if s == "" {
			return "3A"
		}
		return s
	}
}

func improveArgs(opt Options) []string {
	return []string{
		"--improve", first(opt.Improve, "Auto"),
		"--intensity", first(opt.Intensity, "Brutal"),
		"--transition", first(opt.Transition, "Panel Halus"),
		"--pacing", first(opt.Pacing, "Adem & Kebaca (2.0-3.5s)"),
		"--audio", first(opt.Audio, "3-Layer Lengkap"),
		"--visual-layer", first(opt.VisualLayer, "Standard"),
		"--visual-style", first(opt.VisualStyle, "Clean Vector"),
		"--camera-style", first(opt.CameraStyle, "Standard"),
	}
}

func first(v, fallback string) string {
	if strings.TrimSpace(v) == "" {
		return fallback
	}
	return v
}

// Preview builds the 1-step pre-render script + shotlist.
func Preview(opt Options) (map[string]any, error) {
	args := []string{"harness.py", "--preview", "--mode", normalizeSubmode(opt.Submode), "--prompt", opt.Prompt}
	args = append(args, improveArgs(opt)...)
	payload, _, err := runPython(15*time.Second, args...)
	if err != nil {
		return nil, err
	}
	if opt.FromTrend != "" {
		payload["from_trend"] = opt.FromTrend
	}
	payload["preview_only"] = true
	return payload, nil
}

// Render runs the 5-gate harness.
func Render(opt Options) (map[string]any, error) {
	out := opt.OutDir
	if out == "" {
		out = filepath.Join(paths.DataDir(), "tmp", "motion-render")
	}
	_ = os.MkdirAll(out, 0o755)
	args := []string{"harness.py", "--mode", normalizeSubmode(opt.Submode), "--prompt", opt.Prompt, "--out", out}
	if strings.TrimSpace(opt.Timeline) != "" {
		args = append(args, "--timeline", opt.Timeline)
	} else {
		args = append(args, "--demo")
	}
	args = append(args, improveArgs(opt)...)
	payload, stderr, err := runPython(90*time.Second, args...)
	if err != nil {
		return nil, err
	}
	if payload == nil {
		return nil, fmt.Errorf("empty render payload: %s", stderr)
	}
	if opt.FromTrend != "" {
		payload["from_trend"] = opt.FromTrend
	}
	return payload, nil
}

// Lint runs the pre-render linter.
func Lint(timelinePath string) (map[string]any, error) {
	if timelinePath == "" {
		return nil, fmt.Errorf("timeline path required")
	}
	payload, _, err := runPython(12*time.Second, "lint.py", timelinePath)
	return payload, err
}

// Props lists the reusable prop library.
func Props() (map[string]any, error) {
	root := paths.Root()
	raw, err := os.ReadFile(filepath.Join(WorkerDir(root), "props.json"))
	if err != nil {
		return nil, err
	}
	var lib map[string]any
	if err := json.Unmarshal(raw, &lib); err != nil {
		return nil, err
	}
	count := 0
	switch props := lib["props"].(type) {
	case []any:
		count = len(props)
	case map[string]any:
		count = len(props)
	}
	return map[string]any{"ok": count >= 30, "count": count, "library": lib}, nil
}

// Kartun is the /buat kartun entry.
func Kartun(opt Options) (map[string]any, int, error) {
	opt.Submode = normalizeSubmode(opt.Submode)
	if opt.Render && !opt.Preview {
		payload, err := Render(opt)
		if err != nil {
			return nil, 1, err
		}
		ok, _ := payload["ok"].(bool)
		if !ok {
			return payload, 1, nil
		}
		return payload, 0, nil
	}
	payload, err := Preview(opt)
	if err != nil {
		return nil, 1, err
	}
	ok, _ := payload["ok"].(bool)
	if !ok {
		return payload, 1, nil
	}
	return payload, 0, nil
}
