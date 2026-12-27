package aivideo

import (
	"path/filepath"
	"runtime"
	"strings"
	"testing"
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
	for _, want := range []string{"elevenlabs", "google-omni", "google-veo", "google-flow-free"} {
		if !strings.Contains(msg, want) {
			t.Fatalf("error missing %s: %s", want, msg)
		}
	}
}

func TestCostBannerAndEstimates(t *testing.T) {
	banner := CostBanner()
	for _, want := range []string{CostGratisLokal, CostGratisKuota, CostKreditAPI, "google-omni", "google-flow-free"} {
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
