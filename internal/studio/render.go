package studio

import (
	"bytes"
	"encoding/json"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
)

// RenderProject runs the official engines/studio storyboard renderer.
func RenderProject(mode, project, output string) (map[string]any, error) {
	if !Available() {
		return nil, fmt.Errorf("studio engine missing")
	}
	script := filepath.Join(Home(), "studio", "ssram_render.py")
	if _, err := os.Stat(script); err != nil {
		return nil, fmt.Errorf("ssram_render.py missing: %w", err)
	}
	cmd := exec.Command("python3", script, "--mode", mode, "--project", project, "--output", output, "--json")
	cmd.Dir = Home()
	cmd.Env = append(env(), "PYTHONPATH="+Home())
	var buf bytes.Buffer
	cmd.Stdout = &buf
	cmd.Stderr = &buf
	err := cmd.Run()
	payload := map[string]any{}
	raw := bytes.TrimSpace(buf.Bytes())
	if len(raw) > 0 {
		if jerr := json.Unmarshal(raw, &payload); jerr != nil {
			// JSON may be preceded by logs; take the last object.
			if idx := bytes.LastIndex(raw, []byte("{")); idx >= 0 {
				_ = json.Unmarshal(raw[idx:], &payload)
			}
			if len(payload) == 0 {
				return nil, fmt.Errorf("studio render json: %w (%s)", jerr, buf.String())
			}
		}
	}
	if err != nil && len(payload) == 0 {
		return nil, fmt.Errorf("studio render: %v (%s)", err, buf.String())
	}
	if payload == nil {
		payload = map[string]any{}
	}
	return payload, nil
}

// QAVideo runs video_qa + visual anti-rewind on an existing MP4.
func QAVideo(output string) (map[string]any, error) {
	script := filepath.Join(Home(), "studio", "ssram_render.py")
	cmd := exec.Command("python3", script, "--mode", "komik", "--project", filepath.Dir(output), "--output", output, "--qa-only", "--json")
	cmd.Dir = Home()
	cmd.Env = append(env(), "PYTHONPATH="+Home())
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
				return nil, fmt.Errorf("video_qa json: %w (%s)", jerr, buf.String())
			}
		}
	}
	if err != nil && len(payload) == 0 {
		return nil, fmt.Errorf("video_qa: %v (%s)", err, buf.String())
	}
	return payload, nil
}
