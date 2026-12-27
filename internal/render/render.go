package render

import (
	"crypto/rand"
	"crypto/sha256"
	"encoding/hex"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"strings"

	"github.com/fahmi0812/SSRAM7A/internal/ledger"
	"github.com/fahmi0812/SSRAM7A/internal/motion"
	"github.com/fahmi0812/SSRAM7A/internal/paths"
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
	project := absPath(opt.Project)
	out := opt.Output
	if out == "" {
		out = filepath.Join(project, "render.mp4")
	}
	out = absPath(out)
	_ = os.MkdirAll(filepath.Dir(out), 0o755)

	engine := "engines/studio"
	var payload map[string]any
	var err error
	if mode == "kartun" {
		engine = "workers/motion-2d"
		payload, err = renderKartun(project, out)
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
		})
	} else {
		return nil, fmt.Errorf("unknown render mode %q", mode)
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
	case "komik", "ugc", "remake", "clip", "kartun":
		return true
	}
	return false
}
