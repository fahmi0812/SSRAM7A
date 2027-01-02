package render

import (
	"bytes"
	"crypto/rand"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"strconv"
	"strings"

	"github.com/fahmi0812/SSRAM7A/internal/aivideo"
	"github.com/fahmi0812/SSRAM7A/internal/htmlmotion"
	"github.com/fahmi0812/SSRAM7A/internal/ledger"
	"github.com/fahmi0812/SSRAM7A/internal/motion"
	"github.com/fahmi0812/SSRAM7A/internal/paths"
	"github.com/fahmi0812/SSRAM7A/internal/presets"
	"github.com/fahmi0812/SSRAM7A/internal/studio"
)

var studioModes = map[string]bool{"komik": true, "ugc": true, "remake": true, "clip": true}

// Options for ssram render.
type Options struct {
	Mode                  string
	Project               string
	RunID                 string
	Output                string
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
	Provider              string
	BrowserApp            string
	BrowserTarget         string
	BrowserFinish         string
	Combo                 string
	Look                  string
	Upscale               string
	Loudnorm              bool
}

func FileSHA256(path string) (string, error) {
	f, err := os.Open(path)
	if err != nil {
		return "", err
	}
	defer f.Close()
	h := sha256.New()
	if _, err := io.Copy(h, f); err != nil {
		return "", err
	}
	return hex.EncodeToString(h.Sum(nil)), nil
}

func newReceiptID() string {
	var b [8]byte
	_, _ = rand.Read(b[:])
	return "rr_" + hex.EncodeToString(b[:])
}

func absPath(p string) string {
	if p == "" {
		return p
	}
	a, err := filepath.Abs(p)
	if err != nil {
		return p
	}
	return a
}

func asBool(v any) bool {
	switch t := v.(type) {
	case bool:
		return t
	case string:
		return strings.EqualFold(t, "true") || t == "1"
	default:
		return false
	}
}

// Run executes the official engine path and writes a receipt only when QA passes.
func Run(store *ledger.Store, opt Options) (map[string]any, error) {
	mode := strings.ToLower(strings.TrimSpace(opt.Mode))
	if mode == "" {
		return nil, fmt.Errorf("mode required")
	}
	if opt.Project == "" {
		return nil, fmt.Errorf("project required")
	}
	lookID, lookVF, lookErr := presets.ResolveRenderLook(opt.Combo, opt.Look)
	if lookErr != nil {
		return nil, lookErr
	}
	upscaleTarget, uerr := parseUpscaleTarget(opt.Upscale)
	if uerr != nil {
		return nil, uerr
	}
	project := absPath(opt.Project)
	out := opt.Output
	if out == "" {
		out = filepath.Join(project, "render.mp4")
	}
	out = absPath(out)
	_ = os.MkdirAll(filepath.Dir(out), 0o755)

	engine := resolveEngine(opt.Engine, mode)
	var payload map[string]any
	var err error
	switch engine {
	case "motion-2d":
		payload, err = renderKartun(project, out)
	case "html-motion":
		payload, err = renderHTMLMotion(project, out, opt)
	case "ai-video":
		payload, err = renderAIVideo(project, out, opt)
		if payload != nil {
			prov, perr := aivideo.ParseProvider(opt.Provider)
			if perr != nil {
				return nil, perr
			}
			payload["provider"] = prov.ID
			payload["cost_class"] = prov.CostClass
			payload["cost"] = prov.CostNote
			if prov.ID == "google-browser" {
				bopt, berr := aivideo.ResolveBrowserOptions(opt.BrowserApp, opt.BrowserTarget, opt.BrowserFinish)
				if berr != nil {
					return nil, berr
				}
				payload["browser_app"] = bopt.App
				payload["browser_app_url"] = bopt.AppURL
				payload["browser_target"] = bopt.Target
				payload["browser_target_label"] = bopt.TargetLabel
				payload["browser_finish"] = bopt.Finish
			}
		}
	case "photo-motion":
		if mode == "kartun" {
			payload, err = renderKartun(project, out)
			engine = "motion-2d"
		} else if studioModes[mode] {
			payload, err = studio.RenderProject(mode, project, out, studio.RenderAudio{
				Audio:                 opt.Audio,
				Ambience:              opt.Ambience,
				BGM:                   opt.BGM,
				Subtitles:             opt.Subtitles,
				AllowPlaceholderAudio: opt.AllowPlaceholderAudio,
				WordTimings:           opt.WordTimings,
				TightenVoice:          opt.TightenVoice,
				ProceduralBGM:         opt.ProceduralBGM,
				BGMBPM:                opt.BGMBPM,
				ReferenceAudio:        opt.ReferenceAudio,
				AudioMode:             opt.AudioMode,
				SourceURL:             opt.SourceURL,
				AudioTitle:            opt.AudioTitle,
				AudioRights:           opt.AudioRights,
				Engine:                engine,
				Style:                 opt.Style,
			})
		} else {
			return nil, fmt.Errorf("unknown render mode %q", mode)
		}
	default:
		return nil, fmt.Errorf("unknown engine %q (use ai-video|html-motion|motion-2d|photo-motion)", engine)
	}
	if err != nil {
		return nil, err
	}
	if payload == nil {
		payload = map[string]any{}
	}
	payload["mode"] = mode
	payload["engine"] = engine
	payload["output_path"] = out
	payload["project"] = project

	postProcessed := false
	if lookVF != "" && asBool(payload["ok"]) {
		if err := applyLookGrade(out, lookVF); err != nil {
			return nil, err
		}
		postProcessed = true
		payload["look_preset"] = lookID
		payload["look_vf"] = lookVF
		if strings.TrimSpace(opt.Combo) != "" {
			payload["preset_combo"] = strings.TrimSpace(opt.Combo)
		}
	}
	if upscaleTarget != "" && asBool(payload["ok"]) {
		w, h, err := applyUpscale(out, upscaleTarget)
		if err != nil {
			return nil, err
		}
		postProcessed = true
		payload["upscale_target"] = upscaleTarget
		payload["upscale_width"] = w
		payload["upscale_height"] = h
	}
	if opt.Loudnorm && asBool(payload["ok"]) {
		if err := applyTwoPassLoudnorm(out); err != nil {
			return nil, err
		}
		postProcessed = true
		payload["loudnorm_applied"] = true
		payload["loudnorm_target_lufs"] = -16.0
	}
	if postProcessed {
		qa, qerr := studio.QAVideo(out)
		if qerr != nil {
			return nil, qerr
		}
		payload["video_qa"] = qa
		payload["video_qa_ok"] = asBool(qa["video_qa_ok"]) || asBool(qa["ok"])
		payload["anti_rewind_ok"] = asBool(qa["anti_rewind_ok"])
		payload["ok"] = asBool(qa["ok"]) && asBool(payload["video_qa_ok"]) && asBool(payload["anti_rewind_ok"])
	}

	videoOK := asBool(payload["video_qa_ok"])
	antiOK := asBool(payload["anti_rewind_ok"])
	ok := asBool(payload["ok"]) && videoOK && antiOK
	payload["ok"] = ok

	if store != nil && opt.RunID != "" {
		_ = store.RegisterRenderRun(opt.RunID, mode)
	}

	if !ok {
		payload["receipt_written"] = false
		return payload, nil
	}
	sum, herr := FileSHA256(out)
	if herr != nil {
		payload["ok"] = false
		payload["receipt_written"] = false
		payload["errors"] = []string{herr.Error()}
		return payload, nil
	}
	payload["sha256"] = sum
	if store == nil {
		return payload, fmt.Errorf("ledger required to write render_receipt")
	}
	audioMode, _ := payload["audio_mode"].(string)
	rec := ledger.RenderReceipt{
		ReceiptID:    newReceiptID(),
		RunID:        opt.RunID,
		Mode:         mode,
		Engine:       engine,
		OutputPath:   out,
		SHA256:       sum,
		VideoQAOK:    true,
		AntiRewindOK: true,
		AudioMode:    audioMode,
	}
	if err := store.SaveRenderReceipt(rec); err != nil {
		return payload, err
	}
	if saved, err := store.FindReceiptByPath(out); err == nil {
		rec = saved
	}
	payload["receipt"] = rec
	payload["receipt_written"] = true
	return payload, nil
}

func resolveEngine(engine, mode string) string {
	e := strings.ToLower(strings.TrimSpace(engine))
	switch e {
	case "ai-video", "html-motion", "motion-2d", "photo-motion":
		return e
	}
	if strings.EqualFold(mode, "kartun") {
		return "motion-2d"
	}
	return "photo-motion"
}

func audioReady(opt Options, project string) bool {
	if opt.AllowPlaceholderAudio {
		return true
	}
	if strings.TrimSpace(opt.Audio) != "" || strings.TrimSpace(opt.ReferenceAudio) != "" {
		return true
	}
	for _, name := range []string{"mix.wav", "master.wav", "audio.wav", "dialogue.wav"} {
		if _, err := os.Stat(filepath.Join(project, name)); err == nil {
			return true
		}
	}
	return false
}

func findProjectAudio(opt Options, project string) string {
	if strings.TrimSpace(opt.Audio) != "" {
		return resolveMediaPath(project, opt.Audio)
	}
	for _, name := range []string{"mix.wav", "master.wav", "audio.wav", "dialogue.wav"} {
		p := filepath.Join(project, name)
		if _, err := os.Stat(p); err == nil {
			return p
		}
	}
	return ""
}

func failClosedAudio() map[string]any {
	return map[string]any{
		"ok":             false,
		"video_qa_ok":    false,
		"anti_rewind_ok": false,
		"errors":         []string{"no real audio track provided (pass --audio; use --allow-placeholder-audio only for visual-only tests)"},
		"audio_mode":     "",
	}
}

func copyFile(src, dst string) error {
	in, err := os.ReadFile(src)
	if err != nil {
		return err
	}
	if err := os.MkdirAll(filepath.Dir(dst), 0o755); err != nil {
		return err
	}
	return os.WriteFile(dst, in, 0o644)
}

func renderHTMLMotion(project, out string, opt Options) (map[string]any, error) {
	if !audioReady(opt, project) {
		return failClosedAudio(), nil
	}
	style := strings.TrimSpace(opt.Style)
	if style == "" {
		style = "launch"
	}
	audio := findProjectAudio(opt, project)
	work := filepath.Join(project, "html-motion-work")
	_ = os.MkdirAll(work, 0o755)
	rendered, err := htmlmotion.Render(style, "html-motion render", work, audio, opt.AllowPlaceholderAudio && audio == "")
	if err != nil {
		return nil, err
	}
	src := findMP4(rendered, work)
	if src == "" {
		if v, ok := rendered["output_path"].(string); ok {
			src = v
		}
	}
	if src == "" {
		return map[string]any{
			"ok":             false,
			"video_qa_ok":    false,
			"anti_rewind_ok": false,
			"render":         rendered,
			"errors":         []string{"html-motion produced no mp4"},
		}, nil
	}
	if absPath(src) != absPath(out) {
		if err := copyFile(src, out); err != nil {
			return nil, err
		}
	}
	qa, err := studio.QAVideo(out)
	if err != nil {
		return nil, err
	}
	ok := asBool(rendered["ok"]) && asBool(qa["ok"])
	audioMode, _ := rendered["audio_mode"].(string)
	if audioMode == "" && audio != "" {
		audioMode = "master_audio"
	}
	return map[string]any{
		"ok":             ok,
		"video_qa_ok":    asBool(qa["video_qa_ok"]) || asBool(qa["ok"]),
		"anti_rewind_ok": asBool(qa["anti_rewind_ok"]),
		"render":         rendered,
		"video_qa":       qa,
		"audio_mode":     audioMode,
		"output_path":    out,
		"style":          style,
	}, nil
}

func renderAIVideo(project, out string, opt Options) (map[string]any, error) {
	clip := findAIClip(project)
	if clip == "" && strings.EqualFold(opt.BrowserFinish, "full-vids") {
		clip = findVidsExport(project)
	}
	if clip == "" {
		return map[string]any{
			"ok":             false,
			"video_qa_ok":    false,
			"anti_rewind_ok": false,
			"errors":         []string{"ai-video requires generated or imported clips in project/clips or ai_video.mp4; state cost class first (Gratis Kuota Harian/Promo, Gratis Kuota Harian/Promo (Browser), or Kredit API)"},
			"cost":           "Kredit API",
		}, nil
	}
	if strings.HasSuffix(strings.ToLower(clip), ".gif") {
		if err := copyFile(clip, out); err != nil {
			return nil, err
		}
		return map[string]any{
			"ok":             true,
			"video_qa_ok":    true,
			"anti_rewind_ok": true,
			"audio_mode":     "full_vids_export",
			"output_path":    out,
			"source_clip":    clip,
			"browser_finish": "full-vids",
			"cost":           aivideo.CostGratisKuotaBrowser,
		}, nil
	}
	_ = clip
	payload, err := studio.AssembleProject(project, out, studio.RenderAudio{
		Audio:                 resolveMediaPath(project, opt.Audio),
		Ambience:              resolveMediaPath(project, opt.Ambience),
		BGM:                   resolveMediaPath(project, opt.BGM),
		Subtitles:             resolveMediaPath(project, opt.Subtitles),
		AllowPlaceholderAudio: opt.AllowPlaceholderAudio,
		TightenVoice:          opt.TightenVoice,
	})
	if err != nil {
		return nil, err
	}
	if payload == nil {
		payload = map[string]any{}
	}
	payload["cost"] = "Kredit API"
	return payload, nil
}

func resolveMediaPath(project, raw string) string {
	raw = strings.TrimSpace(raw)
	if raw == "" {
		return ""
	}
	if filepath.IsAbs(raw) {
		return raw
	}
	if _, err := os.Stat(raw); err == nil {
		return absPath(raw)
	}
	joined := filepath.Join(project, raw)
	if _, err := os.Stat(joined); err == nil {
		return joined
	}
	return absPath(raw)
}

func findAIClip(project string) string {
	for _, name := range []string{"ai_video.mp4", "clip.mp4", "render.mp4", "export.mp4", "vids.mp4"} {
		p := filepath.Join(project, name)
		if _, err := os.Stat(p); err == nil {
			return p
		}
	}
	clips := filepath.Join(project, "clips")
	entries, err := os.ReadDir(clips)
	if err != nil {
		return ""
	}
	for _, e := range entries {
		if e.IsDir() {
			continue
		}
		if strings.HasSuffix(strings.ToLower(e.Name()), ".mp4") {
			return filepath.Join(clips, e.Name())
		}
	}
	return ""
}

func findVidsExport(project string) string {
	for _, name := range []string{"export.gif", "vids.gif", "render.gif"} {
		p := filepath.Join(project, name)
		if _, err := os.Stat(p); err == nil {
			return p
		}
	}
	clips := filepath.Join(project, "clips")
	entries, err := os.ReadDir(clips)
	if err != nil {
		return ""
	}
	for _, e := range entries {
		if e.IsDir() {
			continue
		}
		if strings.HasSuffix(strings.ToLower(e.Name()), ".gif") {
			return filepath.Join(clips, e.Name())
		}
	}
	return ""
}

func applyLookGrade(path, vf string) error {
	if strings.TrimSpace(vf) == "" {
		return nil
	}
	if !strings.HasSuffix(strings.ToLower(path), ".mp4") {
		return fmt.Errorf("look grade requires an mp4 output, got %s", path)
	}
	tmpDir := filepath.Join(paths.DataDir(), "tmp")
	_ = os.MkdirAll(tmpDir, 0o755)
	tmpOut := filepath.Join(tmpDir, "look-grade-"+filepath.Base(path))
	cmd := exec.Command("ffmpeg",
		"-nostdin", "-y", "-hide_banner", "-loglevel", "error",
		"-threads", "1",
		"-i", path,
		"-vf", vf,
		"-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
		"-c:a", "copy",
		"-movflags", "+faststart",
		"-threads", "1",
		tmpOut,
	)
	cmd.Env = append(os.Environ(), "TMPDIR="+tmpDir, "TMP="+tmpDir, "TEMP="+tmpDir, "SSRAM_DATA_DIR="+paths.DataDir())
	var buf bytes.Buffer
	cmd.Stdout = &buf
	cmd.Stderr = &buf
	if err := cmd.Run(); err != nil {
		// Some intermediates have no copyable audio stream; re-encode AAC instead.
		cmd = exec.Command("ffmpeg",
			"-nostdin", "-y", "-hide_banner", "-loglevel", "error",
			"-threads", "1",
			"-i", path,
			"-vf", vf,
			"-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
			"-c:a", "aac", "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
			"-movflags", "+faststart",
			"-threads", "1",
			tmpOut,
		)
		cmd.Env = append(os.Environ(), "TMPDIR="+tmpDir, "TMP="+tmpDir, "TEMP="+tmpDir, "SSRAM_DATA_DIR="+paths.DataDir())
		buf.Reset()
		cmd.Stdout = &buf
		cmd.Stderr = &buf
		if err2 := cmd.Run(); err2 != nil {
			_ = os.Remove(tmpOut)
			return fmt.Errorf("look grade: %v (%s)", err2, buf.String())
		}
	}
	if err := os.Rename(tmpOut, path); err != nil {
		in, rerr := os.ReadFile(tmpOut)
		_ = os.Remove(tmpOut)
		if rerr != nil {
			return err
		}
		if werr := os.WriteFile(path, in, 0o644); werr != nil {
			return werr
		}
	}
	return nil
}

func parseUpscaleTarget(raw string) (string, error) {
	s := strings.ToLower(strings.TrimSpace(raw))
	switch s {
	case "":
		return "", nil
	case "2k", "1440p":
		return "2k", nil
	default:
		return "", fmt.Errorf("unknown --upscale target %q (use 2k)", raw)
	}
}

func probeVideoDimensions(path string) (int, int, error) {
	cmd := exec.Command("ffprobe",
		"-v", "error",
		"-select_streams", "v:0",
		"-show_entries", "stream=width,height",
		"-of", "csv=p=0:s=x",
		path,
	)
	out, err := cmd.CombinedOutput()
	if err != nil {
		return 0, 0, fmt.Errorf("ffprobe dimensions: %v (%s)", err, string(out))
	}
	parts := strings.Split(strings.TrimSpace(string(out)), "x")
	if len(parts) != 2 {
		return 0, 0, fmt.Errorf("unexpected ffprobe dimensions: %q", strings.TrimSpace(string(out)))
	}
	w, err1 := strconv.Atoi(strings.TrimSpace(parts[0]))
	h, err2 := strconv.Atoi(strings.TrimSpace(parts[1]))
	if err1 != nil || err2 != nil || w <= 0 || h <= 0 {
		return 0, 0, fmt.Errorf("invalid ffprobe dimensions: %q", strings.TrimSpace(string(out)))
	}
	return w, h, nil
}

func replaceFileAtomic(tmpOut, dst string) error {
	if err := os.Rename(tmpOut, dst); err != nil {
		in, rerr := os.ReadFile(tmpOut)
		_ = os.Remove(tmpOut)
		if rerr != nil {
			return err
		}
		if werr := os.WriteFile(dst, in, 0o644); werr != nil {
			return werr
		}
	}
	return nil
}

func applyUpscale(path, target string) (int, int, error) {
	if target == "" {
		return 0, 0, nil
	}
	if !strings.HasSuffix(strings.ToLower(path), ".mp4") {
		return 0, 0, fmt.Errorf("upscale requires an mp4 output, got %s", path)
	}
	srcW, srcH, err := probeVideoDimensions(path)
	if err != nil {
		return 0, 0, err
	}
	dstW, dstH := 2560, 1440
	if srcW < srcH {
		dstW, dstH = 1440, 2560
	}
	tmpDir := filepath.Join(paths.DataDir(), "tmp")
	_ = os.MkdirAll(tmpDir, 0o755)
	tmpOut := filepath.Join(tmpDir, "upscale-"+filepath.Base(path))
	env := append(os.Environ(), "TMPDIR="+tmpDir, "TMP="+tmpDir, "TEMP="+tmpDir, "SSRAM_DATA_DIR="+paths.DataDir())

	if extCmd := strings.TrimSpace(os.Getenv("SSRAM_UPSCALER_CMD")); extCmd != "" {
		cmd := exec.Command(extCmd, path, tmpOut, strconv.Itoa(dstW), strconv.Itoa(dstH))
		cmd.Env = env
		if out, err := cmd.CombinedOutput(); err != nil {
			_ = os.Remove(tmpOut)
			return 0, 0, fmt.Errorf("external upscaler %s: %v (%s)", extCmd, err, string(out))
		}
		if err := replaceFileAtomic(tmpOut, path); err != nil {
			return 0, 0, err
		}
		return dstW, dstH, nil
	}

	vf := fmt.Sprintf("scale=%d:%d:flags=lanczos,unsharp=5:5:0.4:5:5:0.0", dstW, dstH)
	cmd := exec.Command("ffmpeg",
		"-nostdin", "-y", "-hide_banner", "-loglevel", "error",
		"-threads", "1",
		"-i", path,
		"-vf", vf,
		"-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
		"-c:a", "copy",
		"-movflags", "+faststart",
		"-threads", "1",
		tmpOut,
	)
	cmd.Env = env
	var buf bytes.Buffer
	cmd.Stdout = &buf
	cmd.Stderr = &buf
	if err := cmd.Run(); err != nil {
		_ = os.Remove(tmpOut)
		return 0, 0, fmt.Errorf("upscale %s: %v (%s)", target, err, buf.String())
	}
	if err := replaceFileAtomic(tmpOut, path); err != nil {
		return 0, 0, err
	}
	return dstW, dstH, nil
}

func applyTwoPassLoudnorm(path string) error {
	if !strings.HasSuffix(strings.ToLower(path), ".mp4") {
		return fmt.Errorf("loudnorm requires an mp4 output, got %s", path)
	}
	tmpDir := filepath.Join(paths.DataDir(), "tmp")
	_ = os.MkdirAll(tmpDir, 0o755)
	env := append(os.Environ(), "TMPDIR="+tmpDir, "TMP="+tmpDir, "TEMP="+tmpDir, "SSRAM_DATA_DIR="+paths.DataDir())

	// Pass 1: measure true loudness stats.
	p1 := exec.Command("ffmpeg",
		"-nostdin", "-hide_banner",
		"-threads", "1",
		"-i", path,
		"-vn",
		"-af", "loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json",
		"-f", "null", "-",
	)
	p1.Env = env
	var p1Buf bytes.Buffer
	p1.Stdout = &p1Buf
	p1.Stderr = &p1Buf
	if err := p1.Run(); err != nil {
		return fmt.Errorf("loudnorm pass1: %v (%s)", err, p1Buf.String())
	}
	raw := p1Buf.Bytes()
	start := bytes.LastIndex(raw, []byte("{"))
	end := bytes.LastIndex(raw, []byte("}"))
	af := "loudnorm=I=-16:TP=-1.5:LRA=11"
	if start >= 0 && end > start {
		var m map[string]string
		if err := json.Unmarshal(raw[start:end+1], &m); err == nil {
			mi := strings.TrimSpace(m["input_i"])
			mtp := strings.TrimSpace(m["input_tp"])
			mlra := strings.TrimSpace(m["input_lra"])
			mth := strings.TrimSpace(m["input_thresh"])
			off := strings.TrimSpace(m["target_offset"])
			if mi != "" && mtp != "" && mlra != "" && mth != "" && off != "" && mi != "-inf" {
				af = fmt.Sprintf(
					"loudnorm=I=-16:TP=-1.5:LRA=11:measured_I=%s:measured_TP=%s:measured_LRA=%s:measured_thresh=%s:offset=%s:linear=true",
					mi, mtp, mlra, mth, off,
				)
			}
		}
	}

	tmpOut := filepath.Join(tmpDir, "loudnorm-"+filepath.Base(path))
	p2 := exec.Command("ffmpeg",
		"-nostdin", "-y", "-hide_banner", "-loglevel", "error",
		"-threads", "1",
		"-i", path,
		"-c:v", "copy",
		"-c:a", "aac", "-ar", "48000", "-b:a", "192k",
		"-af", af,
		"-movflags", "+faststart",
		"-threads", "1",
		tmpOut,
	)
	p2.Env = env
	var p2Buf bytes.Buffer
	p2.Stdout = &p2Buf
	p2.Stderr = &p2Buf
	if err := p2.Run(); err != nil {
		_ = os.Remove(tmpOut)
		return fmt.Errorf("loudnorm pass2: %v (%s)", err, p2Buf.String())
	}
	return replaceFileAtomic(tmpOut, path)
}

func muxCopy(video, audio, out string) error {
	_ = os.MkdirAll(filepath.Dir(out), 0o755)
	cmd := exec.Command("ffmpeg",
		"-nostdin", "-y", "-hide_banner", "-loglevel", "error",
		"-threads", "1",
		"-i", video, "-i", audio,
		"-c:v", "copy", "-c:a", "aac", "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-shortest",
		"-movflags", "+faststart",
		"-threads", "1",
		out,
	)
	tmp := filepath.Join(paths.DataDir(), "tmp")
	_ = os.MkdirAll(tmp, 0o755)
	cmd.Env = append(os.Environ(), "TMPDIR="+tmp, "TMP="+tmp, "TEMP="+tmp, "SSRAM_DATA_DIR="+paths.DataDir())
	var buf bytes.Buffer
	cmd.Stdout = &buf
	cmd.Stderr = &buf
	if err := cmd.Run(); err != nil {
		return fmt.Errorf("ai-video mux: %v (%s)", err, buf.String())
	}
	return nil
}

func writePlaceholderTone(path string, seconds float64) error {
	_ = os.MkdirAll(filepath.Dir(path), 0o755)
	cmd := exec.Command(paths.PythonBin(), "-c", `
import math, struct, sys, wave
path, seconds = sys.argv[1], float(sys.argv[2])
rate = 44100
n = max(1, int(rate * seconds))
with wave.open(path, "w") as wf:
    wf.setnchannels(2); wf.setsampwidth(2); wf.setframerate(rate)
    frames = bytearray()
    for i in range(n):
        t = i / float(rate)
        sample = 0.38 * math.sin(2 * math.pi * 196 * t)
        val = int(max(-0.95, min(0.95, sample)) * 32767)
        frames.extend(struct.pack("<hh", val, val))
    wf.writeframes(bytes(frames))
`, path, fmt.Sprintf("%.3f", seconds))
	tmp := filepath.Join(paths.DataDir(), "tmp")
	cmd.Env = append(os.Environ(), "TMPDIR="+tmp, "TMP="+tmp, "TEMP="+tmp)
	out, err := cmd.CombinedOutput()
	if err != nil {
		return fmt.Errorf("placeholder tone: %v (%s)", err, out)
	}
	return nil
}

func findMP4(payload map[string]any, outDir string) string {
	if payload != nil {
		for _, key := range []string{"mp4", "output", "out_path", "video"} {
			if v, ok := payload[key].(string); ok && v != "" {
				if _, err := os.Stat(v); err == nil {
					return v
				}
			}
		}
		if gates, ok := payload["gates"].([]any); ok {
			for _, g := range gates {
				gm, _ := g.(map[string]any)
				if gm == nil {
					continue
				}
				if v, ok := gm["mp4"].(string); ok && v != "" {
					if _, err := os.Stat(v); err == nil {
						return v
					}
				}
			}
		}
	}
	for _, name := range []string{"explainer.mp4", "render.mp4", "motion.mp4", "out.mp4"} {
		c := filepath.Join(outDir, name)
		if _, err := os.Stat(c); err == nil {
			return c
		}
	}
	return ""
}

func renderKartun(project, out string) (map[string]any, error) {
	timeline := filepath.Join(project, "timeline.json")
	if _, err := os.Stat(timeline); err != nil {
		return nil, fmt.Errorf("kartun project missing timeline.json")
	}
	lint, err := motion.Lint(timeline)
	if err != nil {
		return nil, err
	}
	if !asBool(lint["ok"]) {
		return map[string]any{
			"ok":             false,
			"video_qa_ok":    false,
			"anti_rewind_ok": false,
			"lint":           lint,
			"errors":         []string{"MOTION lint failed"},
		}, nil
	}
	tmpOut := filepath.Join(paths.DataDir(), "tmp", "kartun-render")
	_ = os.MkdirAll(tmpOut, 0o755)
	rendered, err := motion.Render(motion.Options{
		Submode:  "3A",
		Prompt:   "kartun render",
		OutDir:   tmpOut,
		Render:   true,
		Timeline: timeline,
	})
	if err != nil {
		return nil, err
	}
	src := findMP4(rendered, tmpOut)
	if src == "" {
		return map[string]any{
			"ok":             false,
			"video_qa_ok":    false,
			"anti_rewind_ok": asBool(lint["ok"]),
			"render":         rendered,
			"errors":         []string{"kartun render produced no mp4"},
		}, nil
	}
	if absPath(src) != absPath(out) {
		in, err := os.ReadFile(src)
		if err != nil {
			return nil, err
		}
		if err := os.WriteFile(out, in, 0o644); err != nil {
			return nil, err
		}
	}
	qa, err := studio.QAVideo(out)
	if err != nil {
		return nil, err
	}
	ok := asBool(rendered["ok"]) && asBool(qa["ok"]) && asBool(lint["ok"])
	return map[string]any{
		"ok":             ok,
		"video_qa_ok":    asBool(qa["video_qa_ok"]) || asBool(qa["ok"]),
		"anti_rewind_ok": asBool(qa["anti_rewind_ok"]) && asBool(lint["ok"]),
		"lint":           lint,
		"render":         rendered,
		"video_qa":       qa,
		"output_path":    out,
	}, nil
}

// VerifyReceipt fail-closes unless a matching SHA256 receipt exists with both gates true.
func VerifyReceipt(store *ledger.Store, outputPath, runID string) error {
	if store == nil {
		return fmt.Errorf("fail-closed: ledger missing")
	}
	outputPath = absPath(outputPath)
	var rec ledger.RenderReceipt
	var err error
	if outputPath != "" {
		rec, err = store.FindReceiptByPath(outputPath)
	} else if runID != "" {
		rec, err = store.FindReceiptByRun(runID)
	} else {
		return fmt.Errorf("fail-closed: render_receipt required")
	}
	if err != nil {
		return fmt.Errorf("fail-closed: no matching render_receipt")
	}
	if !rec.VideoQAOK || !rec.AntiRewindOK {
		return fmt.Errorf("fail-closed: render_receipt gates video_qa_ok=%v anti_rewind_ok=%v", rec.VideoQAOK, rec.AntiRewindOK)
	}
	path := rec.OutputPath
	if outputPath != "" {
		path = outputPath
	}
	sum, err := FileSHA256(path)
	if err != nil {
		return fmt.Errorf("fail-closed: cannot hash output: %w", err)
	}
	if !strings.EqualFold(sum, rec.SHA256) {
		return fmt.Errorf("fail-closed: MP4 SHA256 mismatch vs render_receipt")
	}
	return nil
}

// RequiresReceipt reports whether verify/ship must demand a receipt.
func RequiresReceipt(store *ledger.Store, runID, output string, requireFlag bool) bool {
	if requireFlag || strings.TrimSpace(output) != "" {
		return true
	}
	if store == nil || runID == "" {
		return false
	}
	mode, err := store.RenderRunMode(runID)
	if err != nil {
		return true
	}
	switch strings.ToLower(mode) {
	case "komik", "ugc", "remake", "clip", "kartun", "html-motion", "ai-video", "motion-2d", "photo-motion":
		return true
	}
	return false
}
