package aivideo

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

// Cost class labels surfaced before any paid generation.
const (
	CostGratisLokal        = "Gratis Lokal"
	CostGratisKuota        = "Gratis Kuota Harian/Promo"
	CostGratisKuotaBrowser = "Gratis Kuota Harian/Promo (Browser)"
	CostKreditAPI          = "Kredit API"
)

// Browser option tokens for --provider google-browser.
const (
	BrowserAppFlow         = "google-flow"
	BrowserAppVids         = "google-vids"
	BrowserTargetExtension = "extension"
	BrowserTargetVM        = "vm"
	BrowserFinishHybrid    = "hybrid"
	BrowserFinishFullVids  = "full-vids"
	BrowserFlowURL         = "https://labs.google/fx/tools/flow"
	BrowserVidsURL         = "https://vids.new"
	BrowserVidsDocsURL     = "https://docs.google.com/videos/"
)

// Provider is one ai-video backend.
type Provider struct {
	ID        string  `json:"id"`
	CostClass string  `json:"cost_class"`
	CostNote  string  `json:"cost_note"`
	Model     string  `json:"model,omitempty"`
	USDPerSec float64 `json:"usd_per_sec,omitempty"`
}

// Providers is the canonical --provider list for --engine ai-video.
var Providers = []Provider{
	{
		ID: "elevenlabs", CostClass: CostKreditAPI,
		CostNote: "Pakai Kredit ElevenLabs / Video Gen — Creative Flows, Templates, GenerateVideo",
	},
	{
		ID: "google-omni", CostClass: CostKreditAPI, Model: "gemini-omni-1.2-flash", USDPerSec: 0.07,
		CostNote: "Gemini API gemini-omni-1.2-flash, $0.07/s 720p via GEMINI_API_KEY",
	},
	{
		ID: "google-veo", CostClass: CostKreditAPI, Model: "veo-3.1-generate-001", USDPerSec: 0.40,
		CostNote: "Vertex AI veo-3.1-generate-001 / veo-3.1-lite, $0.05–$0.40/s or GCP $300 Free Trial",
	},
	{
		ID: "google-flow-free", CostClass: CostGratisKuota,
		CostNote: "Google Flow 50 credits/day + Google Vids promo (~500s). Vids Buat gambar is text-only (no model picker, no reference-image upload). Vids Klip video AI -> Bahan (Omni) accepts up to 6 reference images, 9:16, 720p/1080p, 10s. Import MP4s from clips/",
	},
	{
		ID: "google-browser", CostClass: CostGratisKuotaBrowser,
		CostNote: "Synced Muse+Grok Bot browser path: Flow 50 credits/day (5x Veo 3.1 Lite) or Vids ~500s promo. Vids split: Buat gambar = text-only stills; Klip video AI -> Bahan (Omni) = up to 6 refs, 9:16, 720p/1080p, 10s. Extension or VM",
	},
}

// VidsSplit documents the verified Google Vids capability split (2026-12-28).
type VidsSplit struct {
	BuatGambar          string   `json:"buat_gambar"`
	BuatGambarTextOnly  bool     `json:"buat_gambar_text_only"`
	BuatGambarModelPick bool     `json:"buat_gambar_model_picker"`
	BuatGambarRefUpload bool     `json:"buat_gambar_reference_upload"`
	OmniBahan           string   `json:"omni_bahan"`
	OmniMaxRefImages    int      `json:"omni_max_ref_images"`
	OmniAspectRatio     string   `json:"omni_aspect_ratio"`
	OmniResolutions     []string `json:"omni_resolutions"`
	OmniClipSeconds     int      `json:"omni_clip_seconds"`
	OmniPromoQuotaSec   int      `json:"omni_promo_quota_sec"`
}

// GoogleVidsSplit is the canonical google-vids metadata.
func GoogleVidsSplit() VidsSplit {
	return VidsSplit{
		BuatGambar:          "Buat gambar is text-to-image only: no model picker (no Nano Banana 3) and no reference-image upload. Generate face-locked character stills externally.",
		BuatGambarTextOnly:  true,
		BuatGambarModelPick: false,
		BuatGambarRefUpload: false,
		OmniBahan:           "Klip video AI -> Bahan (Omni) supports up to 6 reference images.",
		OmniMaxRefImages:    6,
		OmniAspectRatio:     "9:16",
		OmniResolutions:     []string{"720p", "1080p"},
		OmniClipSeconds:     10,
		OmniPromoQuotaSec:   500,
	}
}

// BrowserOptions is the structured google-browser run config.
type BrowserOptions struct {
	App         string `json:"browser_app"`
	AppURL      string `json:"browser_app_url"`
	Target      string `json:"browser_target"`
	TargetLabel string `json:"browser_target_label"`
	Finish      string `json:"browser_finish"`
}

// ProviderIDs returns canonical provider ids.
func ProviderIDs() []string {
	out := make([]string, 0, len(Providers))
	for _, p := range Providers {
		out = append(out, p.ID)
	}
	return out
}

// CostClasses returns the three transparent cost labels.
func CostClasses() []string {
	return []string{CostGratisLokal, CostGratisKuota, CostGratisKuotaBrowser, CostKreditAPI}
}

// ParseProvider maps user input onto a canonical provider id.
// Empty input defaults to elevenlabs so existing ai-video renders keep working.
func ParseProvider(raw string) (Provider, error) {
	s := strings.ToLower(strings.TrimSpace(raw))
	s = strings.ReplaceAll(s, "_", "-")
	if s == "" {
		return Providers[0], nil
	}
	switch s {
	case "elevenlabs", "eleven", "eleven-labs", "creative":
		return Providers[0], nil
	case "google-omni", "omni", "gemini-omni", "gemini-omni-1.2-flash", "omni-flash":
		return Providers[1], nil
	case "google-veo", "veo", "veo-3.1", "vertex", "vertex-ai", "veo-3.1-generate-001", "veo-3.1-lite":
		return Providers[2], nil
	case "google-browser", "browser", "google-browser-video", "synced-browser":
		return Providers[4], nil
	case "google-flow-free", "google-flow", "flow", "flow-free", "vids", "google-vids":
		return Providers[3], nil
	}
	return Provider{}, fmt.Errorf("unknown ai-video provider %q (use %s)", raw, strings.Join(ProviderIDs(), "|"))
}

// ParseBrowserApp maps --browser-app onto google-flow|google-vids.
func ParseBrowserApp(raw string) (string, string, error) {
	s := strings.ToLower(strings.TrimSpace(raw))
	s = strings.ReplaceAll(s, "_", "-")
	if s == "" {
		return BrowserAppFlow, BrowserFlowURL, nil
	}
	switch s {
	case "google-flow", "flow", "labs.google/fx/tools/flow", "https://labs.google/fx/tools/flow":
		return BrowserAppFlow, BrowserFlowURL, nil
	case "google-vids", "vids", "vids.new", "https://vids.new", "docs.google.com/videos", "https://docs.google.com/videos/", "https://docs.google.com/videos":
		return BrowserAppVids, BrowserVidsURL, nil
	}
	return "", "", fmt.Errorf("unknown --browser-app %q (use google-flow|google-vids)", raw)
}

// ParseBrowserTarget maps --browser-target onto extension|vm.
func ParseBrowserTarget(raw string) (string, string, error) {
	s := strings.ToLower(strings.TrimSpace(raw))
	s = strings.ReplaceAll(s, "_", "-")
	switch s {
	case "", "extension", "1", "laptop", "browser-laptop", "browser laptop", "browser laptop (extension)", "1. browser laptop (extension)":
		return BrowserTargetExtension, "1. Browser Laptop (Extension)", nil
	case "vm", "2", "browser-vm", "browser vm", "2. browser vm":
		return BrowserTargetVM, "2. Browser VM", nil
	}
	return "", "", fmt.Errorf("unknown --browser-target %q (use extension|vm)", raw)
}

// ParseBrowserFinish maps --browser-finish onto hybrid|full-vids. Empty defaults to hybrid.
func ParseBrowserFinish(raw string) (string, error) {
	s := strings.ToLower(strings.TrimSpace(raw))
	s = strings.ReplaceAll(s, "_", "-")
	switch s {
	case "", "hybrid", "ssram-render", "clips":
		return BrowserFinishHybrid, nil
	case "full-vids", "full", "vids-full", "full vids":
		return BrowserFinishFullVids, nil
	}
	return "", fmt.Errorf("unknown --browser-finish %q (use hybrid|full-vids)", raw)
}

// ResolveBrowserOptions validates and fills defaults for google-browser runs.
func ResolveBrowserOptions(app, target, finish string) (BrowserOptions, error) {
	parsedApp, url, err := ParseBrowserApp(app)
	if err != nil {
		return BrowserOptions{}, err
	}
	parsedTarget, label, err := ParseBrowserTarget(target)
	if err != nil {
		return BrowserOptions{}, err
	}
	parsedFinish, err := ParseBrowserFinish(finish)
	if err != nil {
		return BrowserOptions{}, err
	}
	if parsedFinish == BrowserFinishFullVids && parsedApp != BrowserAppVids {
		return BrowserOptions{}, fmt.Errorf("--browser-finish full-vids requires --browser-app google-vids")
	}
	return BrowserOptions{
		App: parsedApp, AppURL: url,
		Target: parsedTarget, TargetLabel: label,
		Finish: parsedFinish,
	}, nil
}

// FlowPeakHour reports Google Flow free-account throttling (21:00–00:00 WIB / 14:00–17:00 UTC).
func FlowPeakHour(t time.Time) bool {
	h := t.UTC().Hour()
	return h >= 14 && h < 17
}

// BrowserBanner is printed when google-browser is selected.
func BrowserBanner(opt BrowserOptions) string {
	var b strings.Builder
	b.WriteString("google-browser (synced Muse + Grok Bot)\n")
	b.WriteString("  App: google-flow (https://labs.google/fx/tools/flow, 50 credits/day = 5x Veo 3.1 Lite 8s 720p) | google-vids (https://vids.new, ~500s promo quota)\n")
	split := GoogleVidsSplit()
	b.WriteString("  Vids Buat gambar: text-only; no model picker; no reference-image upload. Generate face-locked stills externally.\n")
	b.WriteString(fmt.Sprintf("  Vids Klip video AI -> Bahan (Omni): max %d reference images, %s, %s, %ds clips, ~%ds promo quota.\n", split.OmniMaxRefImages, split.OmniAspectRatio, strings.Join(split.OmniResolutions, "/"), split.OmniClipSeconds, split.OmniPromoQuotaSec))
	b.WriteString("  Target: 1. Browser Laptop (Extension) — recommended when personal @gmail.com is signed in | 2. Browser VM — background execution\n")
	b.WriteString("  Finish: hybrid (default: hero MP4s -> clips/ then ssram render) | full-vids (export from Google Vids only when requested)\n")
	if opt.App != "" {
		b.WriteString(fmt.Sprintf("  Selected: app=%s target=%s finish=%s\n", opt.App, opt.TargetLabel, opt.Finish))
	}
	return b.String()
}

// ClassifyCost returns the cost class for a provider id.
func ClassifyCost(providerID string) (string, error) {
	p, err := ParseProvider(providerID)
	if err != nil {
		return "", err
	}
	return p.CostClass, nil
}

// CostBanner is printed by menu/CLI before paid API generation.
func CostBanner() string {
	var b strings.Builder
	b.WriteString("Cost classes (state before any paid API generation)\n")
	b.WriteString("  Gratis Lokal                 html-motion, motion-2d, photo-motion, local FFmpeg\n")
	b.WriteString("  Gratis Kuota Harian/Promo    google-flow-free — Flow 50 credits/day + Vids ~500s promo (Bahan Omni max 6 refs)\n")
	b.WriteString("  Gratis Kuota Harian/Promo (Browser)  google-browser — synced Flow/Vids in Extension or VM\n")
	b.WriteString("  Kredit API                   elevenlabs | google-omni ($0.07/s 720p) | google-veo ($0.05–$0.40/s)\n")
	b.WriteString("Providers (--engine ai-video --provider)\n")
	for _, p := range Providers {
		b.WriteString(fmt.Sprintf("  %-18s %s — %s\n", p.ID, p.CostClass, p.CostNote))
	}
	return b.String()
}

// EstimateUSD returns a dry-run cost estimate. Flow/Vids and local engines are $0.
func EstimateUSD(providerID string, seconds float64, resolution string) (float64, error) {
	p, err := ParseProvider(providerID)
	if err != nil {
		return 0, err
	}
	if seconds <= 0 {
		seconds = 8
	}
	switch p.ID {
	case "google-omni":
		rate := 0.07
		switch strings.ToLower(strings.TrimSpace(resolution)) {
		case "360p":
			rate = 0.023
		case "1080p":
			rate = 0.104
		case "4k":
			rate = 0.209
		}
		return rate * seconds, nil
	case "google-veo":
		rate := 0.40
		if strings.Contains(strings.ToLower(resolution), "lite") {
			rate = 0.05
		}
		switch strings.ToLower(strings.TrimSpace(resolution)) {
		case "720p-lite", "lite":
			rate = 0.05
		case "4k":
			rate = 0.40
		}
		return rate * seconds, nil
	default:
		return 0, nil
	}
}

func WorkerDir(root string) string {
	return filepath.Join(root, "workers", "google-video")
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
	script := filepath.Join(dir, "generate.py")
	if _, err := os.Stat(script); err != nil {
		return nil, fmt.Errorf("google-video worker missing at %s", dir)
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
				return nil, fmt.Errorf("google-video json: %w (%s)", jerr, buf.String())
			}
		}
	}
	if err != nil && len(payload) == 0 {
		return nil, fmt.Errorf("google-video: %v (%s)", err, buf.String())
	}
	if payload == nil {
		payload = map[string]any{}
	}
	return payload, nil
}

// CheckHealth is used by ssram check. Missing SDK or GEMINI_API_KEY is optional.
func CheckHealth(root string) map[string]any {
	rep := map[string]any{"ok": true, "worker": "workers/google-video"}
	if _, err := os.Stat(filepath.Join(WorkerDir(root), "generate.py")); err != nil {
		rep["ok"] = false
		rep["error"] = err.Error()
		return rep
	}
	payload, err := runPython(20*time.Second, "--health")
	if err != nil {
		rep["ok"] = false
		rep["error"] = err.Error()
		return rep
	}
	rep["health"] = payload
	status, _ := payload["status"].(string)
	if status == "" {
		status, _ = payload["google_video"].(string)
	}
	rep["status"] = status
	if ok, exists := payload["ok"].(bool); exists && !ok {
		rep["ok"] = false
	}
	return rep
}
