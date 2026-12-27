package studio

import (
	"bytes"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"strings"

	"github.com/fahmi0812/SSRAM7A/internal/paths"
)

// Home is the wrapped Muse7 engine root.
func Home() string {
	return paths.StudioHome()
}

func ctlPath() string {
	return filepath.Join(Home(), "cli", "muse7_ctl.py")
}

func env() []string {
	data := filepath.Join(paths.DataDir(), "studio")
	tmp := filepath.Join(paths.DataDir(), "tmp")
	_ = os.MkdirAll(data, 0o755)
	_ = os.MkdirAll(tmp, 0o755)
	out := os.Environ()
	out = append(out,
		"MUSE7_HOME="+Home(),
		"MUSE7_DATA_DIR="+data,
		"TMPDIR="+tmp,
		"TMP="+tmp,
		"TEMP="+tmp,
	)
	return out
}

// Available reports whether the wrapped engine is present.
func Available() bool {
	_, err := os.Stat(ctlPath())
	return err == nil
}

// Run invokes muse7_ctl.py with args and returns combined output.
func Run(args ...string) (string, int, error) {
	if !Available() {
		return "", 1, fmt.Errorf("studio engine missing at %s", ctlPath())
	}
	cmd := exec.Command("python3", append([]string{ctlPath()}, args...)...)
	cmd.Dir = Home()
	cmd.Env = env()
	var buf bytes.Buffer
	cmd.Stdout = &buf
	cmd.Stderr = &buf
	err := cmd.Run()
	code := 0
	if err != nil {
		if ee, ok := err.(*exec.ExitError); ok {
			code = ee.ExitCode()
		} else {
			return buf.String(), 1, err
		}
	}
	return buf.String(), code, nil
}

// Doctor runs the wrapped Muse doctor.
func Doctor() (string, int, error) {
	return Run("doctor", "--json")
}

// Make delegates a creator mode to the wrapped engine.
func Make(mode, prompt string, extra []string) (string, int, error) {
	mode = strings.ToLower(strings.TrimSpace(mode))
	switch mode {
	case "ugc":
		out, code, err := Run(append([]string{"ugc", "menu", "--json"}, extra...)...)
		if prompt != "" && err == nil && code == 0 {
			out = `{"delegated":"ugc","prompt":` + jsonString(prompt) + `,"studio":` + strings.TrimSpace(out) + "}\n"
		}
		return out, code, err
	case "komik":
		args := []string{"komik", "setup", "--json"}
		if prompt != "" {
			args = []string{"komik", "new", "--title", prompt, "--json"}
		}
		return Run(append(args, extra...)...)
	case "kartun":
		payload := `{"status":"SCAFFOLD","phase":5,"mode":"kartun","hook":"2D/2.5D studio lands in Phase 5","prompt":` + jsonString(prompt) + `}`
		return payload, 0, nil
	case "remake":
		args := []string{"remake", "menu", "--json"}
		if prompt != "" {
			args = []string{"remake", "search", "--query", prompt, "--json"}
		}
		return Run(append(args, extra...)...)
	case "clip":
		args := []string{"clip", "--json"}
		if prompt != "" {
			args = []string{"clip", "--source", prompt, "--json"}
		}
		return Run(append(args, extra...)...)
	case "sosmed":
		args := []string{"sosmed", "menu", "--json"}
		if prompt != "" {
			args = []string{"sosmed", "brief", "--text", prompt, "--json"}
		}
		return Run(append(args, extra...)...)
	default:
		return "", 2, fmt.Errorf("unknown make mode %q", mode)
	}
}

// Ship wraps capsule export.
func Ship() (string, int, error) {
	return Run("capsule", "export", "--json")
}

func jsonString(s string) string {
	b := strings.ReplaceAll(s, `\`, `\\`)
	b = strings.ReplaceAll(b, `"`, `\"`)
	return `"` + b + `"`
}
