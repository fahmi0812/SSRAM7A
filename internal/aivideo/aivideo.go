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
	CostGratisLokal = "Gratis Lokal"
	CostGratisKuota = "Gratis Kuota Harian/Promo"
	CostKreditAPI   = "Kredit API"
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
		CostNote: "Google Flow 50 credits/day + Google Vids 25 free AI videos promo through 2027-01-31; import MP4s from clips/",
	},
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
	return []string{CostGratisLokal, CostGratisKuota, CostKreditAPI}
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
	case "google-flow-free", "google-flow", "flow", "flow-free", "vids", "google-vids":
		return Providers[3], nil
	}
	return Provider{}, fmt.Errorf("unknown ai-video provider %q (use %s)", raw, strings.Join(ProviderIDs(), "|"))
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
	b.WriteString("  Gratis Kuota Harian/Promo    google-flow-free — Flow 50 credits/day + Vids 25 promo through 2027-01-31\n")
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
	cmd := exec.CommandContext(ctx, "python3", append([]string{script}, args...)...)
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
