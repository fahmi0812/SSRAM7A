package studio

import (
	"bytes"
	"encoding/json"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"strconv"

	"github.com/fahmi0812/SSRAM7A/internal/paths"
)

// RenderAudio carries optional real-audio inputs for ssram render.
type RenderAudio struct {
	Audio                 string
	Ambience              string
	BGM                   string
	Subtitles             string
	AllowPlaceholderAudio bool
	WordTimings           string
	TightenVoice          bool
	ProceduralBGM         string
	BGMBPM                int
	ReferenceAudio        string
	AudioMode             string
	SourceURL             string
	AudioTitle            string
	AudioRights           string
	Engine                string
	Style                 string
}

// RenderProject runs the official engines/studio storyboard renderer.
func RenderProject(mode, project, output string, audio RenderAudio) (map[string]any, error) {
	if !Available() {
		return nil, fmt.Errorf("studio engine missing")
	}
	script := filepath.Join(Home(), "studio", "ssram_render.py")
	if _, err := os.Stat(script); err != nil {
		return nil, fmt.Errorf("ssram_render.py missing: %w", err)
	}
	args := []string{script, "--mode", mode, "--project", project, "--output", output, "--json"}
	if audio.Audio != "" {
		args = append(args, "--audio", audio.Audio)
	}
	if audio.Ambience != "" {
		args = append(args, "--ambience", audio.Ambience)
	}
	if audio.BGM != "" {
		args = append(args, "--bgm", audio.BGM)
	}
	if audio.Subtitles != "" {
		args = append(args, "--subtitles", audio.Subtitles)
	}
	if audio.AllowPlaceholderAudio {
		args = append(args, "--allow-placeholder-audio")
	}
	if audio.WordTimings != "" {
		args = append(args, "--word-timings", audio.WordTimings)
	}
	if audio.TightenVoice {
		args = append(args, "--tighten-voice")
	}
	if audio.ProceduralBGM != "" {
		args = append(args, "--procedural-bgm", audio.ProceduralBGM)
	}
	if audio.BGMBPM > 0 {
		args = append(args, "--bgm-bpm", strconv.Itoa(audio.BGMBPM))
	}
	if audio.ReferenceAudio != "" {
		args = append(args, "--reference-audio", audio.ReferenceAudio)
	}
	if audio.AudioMode != "" {
		args = append(args, "--audio-mode", audio.AudioMode)
	}
	if audio.SourceURL != "" {
		args = append(args, "--source-url", audio.SourceURL)
	}
	if audio.AudioTitle != "" {
		args = append(args, "--audio-title", audio.AudioTitle)
	}
	if audio.AudioRights != "" {
		args = append(args, "--audio-rights", audio.AudioRights)
	}
	cmd := exec.Command(paths.PythonBin(), args...)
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

// AssembleProject runs the multi-clip ai-video assembler.
func AssembleProject(project, output string, audio RenderAudio) (map[string]any, error) {
	if !Available() {
		return nil, fmt.Errorf("studio engine missing")
	}
	script := filepath.Join(Home(), "studio", "assemble.py")
	if _, err := os.Stat(script); err != nil {
		return nil, fmt.Errorf("assemble.py missing: %w", err)
	}
	args := []string{script, "--project", project, "--output", output, "--json"}
	if audio.Audio != "" {
		args = append(args, "--audio", audio.Audio)
	}
	if audio.Ambience != "" {
		args = append(args, "--ambience", audio.Ambience)
	}
	if audio.BGM != "" {
		args = append(args, "--bgm", audio.BGM)
	}
	if audio.Subtitles != "" {
		args = append(args, "--subtitles", audio.Subtitles)
	}
	if audio.AllowPlaceholderAudio {
		args = append(args, "--allow-placeholder-audio")
	}
	if audio.TightenVoice {
		args = append(args, "--tighten-voice")
	}
	cmd := exec.Command(paths.PythonBin(), args...)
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
				return nil, fmt.Errorf("assemble json: %w (%s)", jerr, buf.String())
			}
		}
	}
	if err != nil && len(payload) == 0 {
		return nil, fmt.Errorf("assemble: %v (%s)", err, buf.String())
	}
	if payload == nil {
		payload = map[string]any{}
	}
	return payload, nil
}

// QAVideo runs video_qa + visual anti-rewind on an existing MP4.
func QAVideo(output string) (map[string]any, error) {
	script := filepath.Join(Home(), "studio", "ssram_render.py")
	cmd := exec.Command(paths.PythonBin(), script, "--mode", "komik", "--project", filepath.Dir(output), "--output", output, "--qa-only", "--json")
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
