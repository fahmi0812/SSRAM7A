package aivideo

import (
	"path/filepath"
	"runtime"
	"strings"
	"testing"
	"time"
)

func TestParseProviderAndCostClass(t *testing.T) {
	cases := []struct {
		in, id, cost string
	}{
		{"", "elevenlabs", CostKreditAPI},
		{"elevenlabs", "elevenlabs", CostKreditAPI},
		{"google-omni", "google-omni", CostKreditAPI},
		{"omni", "google-omni", CostKreditAPI},
		{"google-veo", "google-veo", CostKreditAPI},
		{"veo-3.1", "google-veo", CostKreditAPI},
		{"google-flow-free", "google-flow-free", CostGratisKuota},
		{"vids", "google-flow-free", CostGratisKuota},
		{"google-browser", "google-browser", CostGratisKuotaBrowser},
		{"browser", "google-browser", CostGratisKuotaBrowser},
	}
	for _, c := range cases {
		p, err := ParseProvider(c.in)
		if err != nil {
			t.Fatalf("%q: %v", c.in, err)
		}
		if p.ID != c.id {
			t.Fatalf("%q id=%s want %s", c.in, p.ID, c.id)
		}
		got, err := ClassifyCost(c.in)
		if err != nil || got != c.cost {
			t.Fatalf("%q cost=%s want %s err=%v", c.in, got, c.cost, err)
		}
	}
}

func TestInvalidProviderFailsCleanly(t *testing.T) {
	_, err := ParseProvider("midjourney")
	if err == nil {
		t.Fatal("expected invalid provider error")
	}
	msg := err.Error()
	for _, want := range []string{"elevenlabs", "google-omni", "google-veo", "google-flow-free", "google-browser"} {
		if !strings.Contains(msg, want) {
			t.Fatalf("error missing %s: %s", want, msg)
		}
	}
}

func TestCostBannerAndEstimates(t *testing.T) {
	banner := CostBanner()
	for _, want := range []string{CostGratisLokal, CostGratisKuota, CostGratisKuotaBrowser, CostKreditAPI, "google-omni", "google-flow-free", "google-browser"} {
		if !strings.Contains(banner, want) {
			t.Fatalf("banner missing %s\n%s", want, banner)
		}
	}
	usd, err := EstimateUSD("google-omni", 10, "720p")
	if err != nil {
		t.Fatal(err)
	}
	if usd < 0.69 || usd > 0.71 {
		t.Fatalf("omni 10s 720p estimate %v", usd)
	}
	free, err := EstimateUSD("google-flow-free", 8, "720p")
	if err != nil || free != 0 {
		t.Fatalf("flow-free estimate %v %v", free, err)
	}
	browser, err := EstimateUSD("google-browser", 8, "720p")
	if err != nil || browser != 0 {
		t.Fatalf("google-browser estimate %v %v", browser, err)
	}
}

func TestBrowserOptionsNormalizeAndValidate(t *testing.T) {
	opt, err := ResolveBrowserOptions("", "", "")
	if err != nil {
		t.Fatal(err)
	}
	if opt.App != BrowserAppFlow || opt.Target != BrowserTargetExtension || opt.Finish != BrowserFinishHybrid {
		t.Fatalf("defaults %+v", opt)
	}
	opt, err = ResolveBrowserOptions("vids.new", "2. Browser VM", "hybrid")
	if err != nil {
		t.Fatal(err)
	}
	if opt.App != BrowserAppVids || opt.Target != BrowserTargetVM || opt.AppURL != BrowserVidsURL {
		t.Fatalf("vids vm %+v", opt)
	}
	opt, err = ResolveBrowserOptions("google-vids", "extension", "full-vids")
	if err != nil || opt.Finish != BrowserFinishFullVids {
		t.Fatalf("full-vids %+v %v", opt, err)
	}
	if _, err := ResolveBrowserOptions("google-flow", "extension", "full-vids"); err == nil {
		t.Fatal("full-vids on google-flow must fail")
	}
	if _, _, err := ParseBrowserApp("midjourney"); err == nil {
		t.Fatal("invalid browser app must fail")
	}
	if _, _, err := ParseBrowserTarget("phone"); err == nil {
		t.Fatal("invalid browser target must fail")
	}
	if _, err := ParseBrowserFinish("raw"); err == nil {
		t.Fatal("invalid browser finish must fail")
	}
	p, err := ParseProvider("google-flow")
	if err != nil || p.ID != "google-flow-free" {
		t.Fatalf("google-flow alias must stay google-flow-free, got %+v %v", p, err)
	}
	p, err = ParseProvider("google-vids")
	if err != nil || p.ID != "google-flow-free" {
		t.Fatalf("google-vids alias must stay google-flow-free, got %+v %v", p, err)
	}
	banner := BrowserBanner(opt)
	for _, want := range []string{"Buat gambar", "text-only", "Bahan (Omni)", "6 reference"} {
		if !strings.Contains(banner, want) {
			t.Fatalf("browser banner missing %q\n%s", want, banner)
		}
	}
	split := GoogleVidsSplit()
	if !split.BuatGambarTextOnly || split.BuatGambarModelPick || split.BuatGambarRefUpload || split.OmniMaxRefImages != 6 {
		t.Fatalf("vids split %+v", split)
	}
}

func TestFlowPeakHourWindow(t *testing.T) {
	peak := time.Date(2026, 12, 27, 15, 0, 0, 0, time.UTC) // 22:00 WIB
	off := time.Date(2026, 12, 27, 10, 0, 0, 0, time.UTC)
	if !FlowPeakHour(peak) {
		t.Fatal("15:00 UTC must be Flow peak hour")
	}
	if FlowPeakHour(off) {
		t.Fatal("10:00 UTC must not be Flow peak hour")
	}
}

func TestCheckHealthOptionalMissingSDK(t *testing.T) {
	_, file, _, _ := runtime.Caller(0)
	root := filepath.Clean(filepath.Join(filepath.Dir(file), "..", ".."))
	t.Setenv("SSRAM_ROOT", root)
	t.Setenv("SSRAM_DATA_DIR", t.TempDir())
	t.Setenv("GEMINI_API_KEY", "")
	rep := CheckHealth(root)
	if ok, _ := rep["ok"].(bool); !ok {
		t.Fatalf("google-video health must stay ok: %+v", rep)
	}
	status, _ := rep["status"].(string)
	if status != "ok" && status != "optional_missing_sdk" {
		t.Fatalf("unexpected status %q: %+v", status, rep)
	}
}
