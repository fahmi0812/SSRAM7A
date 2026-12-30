package menu

import (
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestAllMenuCodesAndStep0(t *testing.T) {
	codes := AllCodes()
	if len(codes) != 24 {
		t.Fatalf("want 24 codes, got %d %v", len(codes), codes)
	}
	for _, c := range codes {
		if _, _, ok := Lookup(c); !ok {
			t.Fatalf("missing %s", c)
		}
	}
	if m, err := ParseStep0("1"); err != nil || m != "picture" {
		t.Fatal(m, err)
	}
	if m, err := ParseStep0("Setup no Picture"); err != nil || m != "text" {
		t.Fatal(m, err)
	}
}

func TestPreviewCardsStayInCache(t *testing.T) {
	dir := filepath.Join(t.TempDir(), "cache", "previews")
	written, err := WritePreviewCards(dir)
	if err != nil {
		t.Fatal(err)
	}
	if len(written) < 30 {
		t.Fatalf("too few cards: %d", len(written))
	}
	if _, err := os.Stat(filepath.Join(dir, "6C.svg")); err != nil {
		t.Fatal(err)
	}
}

func TestImprovePresetsIncludeCameraAndVisualStyle(t *testing.T) {
	foundCam, foundVis := false, false
	for _, p := range ImprovePresets {
		if p.Key == "camera_style" {
			foundCam = true
			if NormalizeImprove("camera_style", "OneTake Continuous") != "onetake" {
				t.Fatal("onetake normalize")
			}
		}
		if p.Key == "visual_style" {
			foundVis = true
			if NormalizeImprove("visual_style", "Hand-Drawn Whiteboard") != "hand_drawn" {
				t.Fatal("hand_drawn normalize")
			}
		}
	}
	if !foundCam || !foundVis {
		t.Fatal("missing camera_style or visual_style presets")
	}
	text := RenderText("text", "")
	if !strings.Contains(text, "OneTake Continuous") || !strings.Contains(text, "Hand-Drawn Whiteboard") {
		t.Fatal(text)
	}
}

func TestProductionEnginesMenu(t *testing.T) {
	found := false
	for _, p := range ImprovePresets {
		if p.Key == "engine" {
			found = true
			if len(p.Options) != 4 {
				t.Fatalf("want 4 engines, got %v", p.Options)
			}
		}
	}
	if !found {
		t.Fatal("missing engine preset")
	}
	if NormalizeImprove("engine", "ai-video (Pakai Kredit ElevenLabs / Video Gen)") != "ai-video" {
		t.Fatal("ai-video normalize")
	}
	if NormalizeImprove("engine", "html-motion (Gratis Lokal)") != "html-motion" {
		t.Fatal("html-motion normalize")
	}
	if NormalizeImprove("engine", "motion-2d (Gratis Lokal)") != "motion-2d" {
		t.Fatal("motion-2d normalize")
	}
	if NormalizeImprove("engine", "photo-motion (Gratis Lokal / Ultra-Ringan)") != "photo-motion" {
		t.Fatal("photo-motion normalize")
	}
	text := RenderText("text", "")
	for _, want := range []string{"ai-video", "html-motion", "motion-2d", "photo-motion", "Pakai Kredit ElevenLabs", "Gratis Lokal", "Gratis Kuota Harian/Promo", "Kredit API", "google-omni", "google-veo", "google-flow-free", "google-browser"} {
		if !strings.Contains(text, want) {
			t.Fatalf("menu missing %s\n%s", want, text)
		}
	}
	// Langkah 2 target sosmed has its own 1-10 numbering; the production
	// catalog itself must stay Menu 1-6.
	if strings.Contains(text, "Menu 7") {
		t.Fatal("catalog must stay Menu 1-6; no Menu 7")
	}
	if NormalizeImprove("provider", "google-omni (Kredit API, $0.07/s 720p)") != "google-omni" {
		t.Fatal("google-omni provider normalize")
	}
	if NormalizeImprove("provider", "google-flow-free (Gratis Kuota Harian/Promo)") != "google-flow-free" {
		t.Fatal("google-flow-free provider normalize")
	}
	if NormalizeImprove("provider", "google-browser (Gratis Kuota Harian/Promo (Browser))") != "google-browser" {
		t.Fatal("google-browser provider normalize")
	}
	if NormalizeImprove("browser_app", "google-vids (vids.new)") != "google-vids" {
		t.Fatal("browser_app vids normalize")
	}
	if NormalizeImprove("browser_target", "2. Browser VM") != "vm" {
		t.Fatal("browser_target vm normalize")
	}
	if NormalizeImprove("browser_finish", "full-vids (export edited MP4/GIF from Google Vids)") != "full-vids" {
		t.Fatal("browser_finish full-vids normalize")
	}
}

func TestPreRenderGoogleBrowserAfterSubMenu(t *testing.T) {
	summary := PreRenderSummary("1A", "review kopi")
	if !strings.Contains(summary, "Engine -> Provider") || !strings.Contains(summary, "google-browser") {
		t.Fatalf("1A must surface google-browser in Engine -> Provider:\n%s", summary)
	}
	if strings.Contains(summary, "Menu 7") {
		t.Fatal("must not introduce Menu 7")
	}
	chosen := PreRenderSummaryRun("5C", "highlight", "", "", "ai-video", "google-browser", "google-vids", "vm", "hybrid")
	for _, want := range []string{"google-browser", "google-vids", "2. Browser VM", "hybrid", "ssram render", "clips/"} {
		if !strings.Contains(chosen, want) {
			t.Fatalf("google-browser summary missing %s\n%s", want, chosen)
		}
	}
	research := PreRenderSummary("6A", "tren")
	if strings.Contains(research, "Engine -> Provider") {
		t.Fatalf("6A is research, not production Engine -> Provider:\n%s", research)
	}
	codes := AllCodes()
	if len(codes) != 24 {
		t.Fatalf("want 24 codes, got %d", len(codes))
	}
}

func TestRemakeAudioPreset(t *testing.T) {
	found := false
	for _, p := range ImprovePresets {
		if p.Key != "remake_audio" {
			continue
		}
		found = true
		if len(p.Options) != 3 {
			t.Fatalf("want 3 remake audio options, got %v", p.Options)
		}
	}
	if !found {
		t.Fatal("missing remake_audio preset")
	}
	if NormalizeImprove("remake_audio", "Pakai Sound Viral Referensi (reference_audio)") != "reference_audio" {
		t.Fatal("reference_audio normalize")
	}
	if NormalizeImprove("remake_audio", "Sinkron Beat + Use Audio IG/TikTok (sync_for_platform)") != "sync_for_platform" {
		t.Fatal("sync_for_platform normalize")
	}
	if NormalizeImprove("remake_audio", "Audio Baru 3-Layer Original (original_3layer)") != "original_3layer" {
		t.Fatal("original_3layer normalize")
	}
	text := RenderText("text", "")
	if !strings.Contains(text, "Pakai Sound Viral Referensi") || !strings.Contains(text, "sync_for_platform") {
		t.Fatal(text)
	}
	summary := PreRenderSummary("4A", "remake viral")
	if !strings.Contains(summary, "reference_audio") || !strings.Contains(summary, "original_3layer") {
		t.Fatal(summary)
	}
}

func TestRenderTextShowsLangkah2Targets(t *testing.T) {
	text := RenderText("text", "")
	for _, needle := range []string{
		"Langkah 2 — Target sosmed",
		"1. Semua (YouTube, Instagram, TikTok, Threads, Facebook, X, LinkedIn, SeleVerse/SeleVista)",
		"9. SeleVerse/SeleVista",
		"10. Pilih sendiri (bisa lebih dari satu, mis. 3,4,9)",
	} {
		if !strings.Contains(text, needle) {
			t.Fatalf("menu missing %q:\n%s", needle, text)
		}
	}
	step0 := strings.Index(text, "Step 0")
	langkah2 := strings.Index(text, "Langkah 2")
	menu := strings.Index(text, "Menu 1-6")
	if !(step0 < langkah2 && langkah2 < menu) {
		t.Fatalf("order step0=%d langkah2=%d menu=%d", step0, langkah2, menu)
	}
}
