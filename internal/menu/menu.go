package menu

import (
	"fmt"
	"strings"
)

// Step0Choice is the binary picture/text setup.
type Step0Choice struct {
	ID    string
	Label string
}

var Step0 = []Step0Choice{
	{ID: "picture", Label: "1. Setup with Picture"},
	{ID: "text", Label: "2. Setup no Picture"},
}

// SubMode is a second-level menu entry.
type SubMode struct {
	Code  string
	Title string
}

// TopMode is a first-level menu entry.
type TopMode struct {
	Number int
	Title  string
	Subs   []SubMode
}

// Catalog is the 2-level numbered menu.
var Catalog = []TopMode{
	{1, "UGC & Iklan Produk", []SubMode{
		{"1A", "Review/Demo"},
		{"1B", "Problem-Solusi"},
		{"1C", "Storytelling/Founder + 360 product turntable"},
		{"1D", "Battle A vs B"},
		{"1E", "Wild/Eksperimental"},
	}},
	{2, "Komik Bergerak & Bersuara", []SubMode{
		{"2A", "Pilot Episode Baru 8-12 shot"},
		{"2B", "Lanjut Episode"},
		{"2C", "Action/Battle + mecha/vehicle props"},
		{"2D", "Slice-of-Life/Komedi/Emosional"},
		{"2E", "Trailer/Teaser"},
	}},
	{3, "Kartun 2D / 2.5D Studio", []SubMode{
		{"3A", "Stickman Explainer FK-rig"},
		{"3B", "Storytime/Sketsa 2D"},
		{"3C", "Motion Infographic + ply2d/Visualize layer"},
		{"3D", "2.5D Showcase addon + ply2d sprite-stack"},
	}},
	{4, "Remake Video Viral", []SubMode{
		{"4A", "Bedah Formula -> Remake + visual PR/diff explainer"},
		{"4B", "Ganti Karakter/Niche"},
		{"4C", "Upgrade Sinematik"},
		{"4D", "Dari Top Tren"},
	}},
	{5, "Clipper & Potong Video Panjang", []SubMode{
		{"5A", "Auto-Cari 3-5 Momen Hook 9:16"},
		{"5B", "Potong + Upgrade Audio 3-Layer & Subtitle"},
		{"5C", "Highlight/Montage"},
	}},
	{6, "Riset Tren & Sosmed", []SubMode{
		{"6A", "Tarik Tren Hari Ini"},
		{"6B", "Bedah Video Viral F01-F12"},
		{"6C", "Ide & Jadwal Konten -> Menu 1-5 + interactive explainer"},
	}},
}

// ImprovePreset is one granular per-run control.
type ImprovePreset struct {
	Key     string
	Label   string
	Default string
	Options []string
}

var ImprovePresets = []ImprovePreset{
	{Key: "improve_mode", Label: "Kontrol", Default: "Auto", Options: []string{"Auto", "Manual"}},
	{Key: "cinematic_intensity", Label: "Intensitas", Default: "Brutal", Options: []string{"Brutal", "Cinematic", "Subtle"}},
	{Key: "transition_style", Label: "Transisi", Default: "Panel Halus", Options: []string{"Panel Halus", "Dissolve", "Impact Cepat"}},
	{Key: "pacing_style", Label: "Pacing", Default: "Adem & Kebaca (2.0-3.5s)", Options: []string{"Adem & Kebaca (2.0-3.5s)", "Seimbang", "Cepat"}},
	{Key: "audio_mode", Label: "Audio", Default: "3-Layer Lengkap", Options: []string{"3-Layer Lengkap", "Voice + Ambience", "Polos"}},
	{Key: "remake_audio", Label: "Remake Audio", Default: "Audio Baru 3-Layer Original (original_3layer)", Options: []string{
		"Pakai Sound Viral Referensi (reference_audio)",
		"Sinkron Beat + Use Audio IG/TikTok (sync_for_platform)",
		"Audio Baru 3-Layer Original (original_3layer)",
	}},
	{Key: "visual_layer", Label: "Visual Layer", Default: "Standard", Options: []string{"Standard", "2.5D Sprite-Stack (ply2d)", "Interactive Cutaway (Visualize)"}},
	{Key: "camera_style", Label: "Camera", Default: "Standard", Options: []string{"Standard", "OneTake Continuous"}},
	{Key: "visual_style", Label: "Visual Style", Default: "Clean Vector", Options: []string{"Clean Vector", "Hand-Drawn Whiteboard", "2.5D Sprite-Stack (ply2d)"}},
	{Key: "engine", Label: "Engine", Default: "Pilih engine (grokbot: photo-motion optional)", Options: []string{
		"ai-video (Pakai Kredit ElevenLabs / Video Gen)",
		"html-motion (Gratis Lokal)",
		"motion-2d (Gratis Lokal)",
		"photo-motion (Gratis Lokal / Ultra-Ringan)",
	}},
	{Key: "provider", Label: "AI Video Provider", Default: "elevenlabs (Kredit API)", Options: []string{
		"elevenlabs (Kredit API)",
		"google-omni (Kredit API, $0.07/s 720p)",
		"google-veo (Kredit API, $0.05–$0.40/s)",
		"google-flow-free (Gratis Kuota Harian/Promo)",
		"google-browser (Gratis Kuota Harian/Promo (Browser))",
	}},
	{Key: "browser_app", Label: "Browser App", Default: "google-flow (labs.google/fx/tools/flow)", Options: []string{
		"google-flow (labs.google/fx/tools/flow, 50 credits/day = 5x Veo 3.1 Lite)",
		"google-vids (vids.new, 25 free AI videos promo through 2027-01-31)",
	}},
	{Key: "browser_target", Label: "Browser Target", Default: "1. Browser Laptop (Extension)", Options: []string{
		"1. Browser Laptop (Extension)",
		"2. Browser VM",
	}},
	{Key: "browser_finish", Label: "Browser Finish", Default: "hybrid (clips/ then ssram render)", Options: []string{
		"hybrid (clips/ then ssram render)",
		"full-vids (export edited MP4/GIF from Google Vids)",
	}},
}

// AllCodes returns every 2-level menu code.
func AllCodes() []string {
	var out []string
	for _, top := range Catalog {
		for _, sub := range top.Subs {
			out = append(out, sub.Code)
		}
	}
	return out
}

// Lookup finds a sub-mode by code (case-insensitive).
// Catalog 1A-6C stay first; extra /setup tree leaves resolve after that.
func Lookup(code string) (TopMode, SubMode, bool) {
	want := strings.ToUpper(strings.TrimSpace(code))
	for _, top := range Catalog {
		for _, sub := range top.Subs {
			if sub.Code == want {
				return top, sub, true
			}
		}
	}
	if node, ok := TreeLookup(want); ok && node.Code != "1" && node.Code != "2" && len(node.Children) == 0 {
		return TopMode{Title: node.Skill}, SubMode{Code: node.Code, Title: node.Title}, true
	}
	return TopMode{}, SubMode{}, false
}

// ParseStep0 maps user input to picture|text.
func ParseStep0(raw string) (string, error) {
	s := strings.ToLower(strings.TrimSpace(raw))
	switch s {
	case "1", "picture", "gambar", "with picture", "setup with picture", "ya", "yes":
		return "picture", nil
	case "2", "text", "teks", "no picture", "setup no picture", "tidak", "no", "":
		return "text", nil
	default:
		return "", fmt.Errorf("unknown Step 0 choice %q (use 1/picture or 2/text)", raw)
	}
}

// NormalizeImprove maps a preset value to a canonical ledger token.
func NormalizeImprove(key, raw string) string {
	s := strings.ToLower(strings.TrimSpace(raw))
	switch key {
	case "improve_mode":
		if strings.Contains(s, "manual") {
			return "manual"
		}
		return "auto"
	case "cinematic_intensity":
		if strings.Contains(s, "cine") {
			return "cinematic"
		}
		if strings.Contains(s, "sub") {
			return "subtle"
		}
		return "brutal"
	case "transition_style":
		if strings.Contains(s, "diss") {
			return "dissolve"
		}
		if strings.Contains(s, "impact") || strings.Contains(s, "cepat") {
			return "impact"
		}
		return "panel_halus"
	case "pacing_style":
		if strings.Contains(s, "seimbang") || strings.Contains(s, "balance") {
			return "seimbang"
		}
		if strings.Contains(s, "cepat") || strings.Contains(s, "fast") {
			return "cepat"
		}
		return "adem"
	case "audio_mode":
		if strings.Contains(s, "polos") || strings.Contains(s, "plain") {
			return "polos"
		}
		if strings.Contains(s, "voice") || strings.Contains(s, "ambience") {
			return "voice_ambience"
		}
		return "3layer"
	case "remake_audio":
		if strings.Contains(s, "sync_for_platform") || strings.Contains(s, "use audio") || strings.Contains(s, "sinkron") {
			return "sync_for_platform"
		}
		if strings.Contains(s, "reference_audio") || strings.Contains(s, "viral") || strings.Contains(s, "referensi") {
			return "reference_audio"
		}
		return "original_3layer"
	case "visual_layer":
		if strings.Contains(s, "ply2d") || strings.Contains(s, "sprite") || strings.Contains(s, "2.5") {
			return "ply2d"
		}
		if strings.Contains(s, "visualize") || strings.Contains(s, "cutaway") || strings.Contains(s, "interactive") {
			return "visualize"
		}
		return "standard"
	case "camera_style":
		if strings.Contains(s, "onetake") || strings.Contains(s, "one take") || strings.Contains(s, "continuous") {
			return "onetake"
		}
		return "standard"
	case "visual_style":
		if strings.Contains(s, "hand") || strings.Contains(s, "whiteboard") {
			return "hand_drawn"
		}
		if strings.Contains(s, "ply2d") || strings.Contains(s, "sprite") || strings.Contains(s, "2.5") {
			return "ply2d"
		}
		return "clean_vector"
	case "engine":
		if strings.Contains(s, "ai-video") || strings.Contains(s, "elevenlabs") || strings.Contains(s, "video gen") || strings.Contains(s, "google-omni") || strings.Contains(s, "google-veo") || strings.Contains(s, "google-flow") || strings.Contains(s, "google-browser") {
			return "ai-video"
		}
		if strings.Contains(s, "html-motion") || strings.Contains(s, "hyperframes") || strings.Contains(s, "vox") {
			return "html-motion"
		}
		if strings.Contains(s, "motion-2d") || strings.Contains(s, "stickman") || strings.Contains(s, "kartun") {
			return "motion-2d"
		}
		if strings.Contains(s, "photo-motion") || strings.Contains(s, "slideshow") || strings.Contains(s, "komik") {
			return "photo-motion"
		}
		return "html-motion"
	case "provider":
		if strings.Contains(s, "google-browser") || strings.Contains(s, "browser") {
			return "google-browser"
		}
		if strings.Contains(s, "google-omni") || strings.Contains(s, "omni") {
			return "google-omni"
		}
		if strings.Contains(s, "google-veo") || strings.Contains(s, "veo") || strings.Contains(s, "vertex") {
			return "google-veo"
		}
		if strings.Contains(s, "google-flow") || strings.Contains(s, "flow-free") || strings.Contains(s, "vids") || strings.Contains(s, "kuota") {
			return "google-flow-free"
		}
		return "elevenlabs"
	case "browser_app":
		if strings.Contains(s, "vids") {
			return "google-vids"
		}
		return "google-flow"
	case "browser_target":
		if strings.Contains(s, "vm") || strings.HasPrefix(s, "2") {
			return "vm"
		}
		return "extension"
	case "browser_finish":
		if strings.Contains(s, "full") {
			return "full-vids"
		}
		return "hybrid"
	}
	return s
}

// MakeModeFor maps a menu code onto a make/trend verb.
func MakeModeFor(code string) string {
	if code == "" {
		return ""
	}
	switch code[0] {
	case '1':
		return "ugc"
	case '2':
		return "komik"
	case '3':
		return "kartun"
	case '4':
		return "remake"
	case '5':
		return "clip"
	case '6':
		return "sosmed"
	}
	switch {
	case strings.HasPrefix(code, "MD"), strings.HasPrefix(code, "LV"), strings.HasPrefix(code, "SC"), strings.HasPrefix(code, "IP"):
		return "ugc"
	case strings.HasPrefix(code, "CF"):
		return "kartun"
	case strings.HasPrefix(code, "DT"):
		return "remake"
	}
	return ""
}

// RenderText prints the Step 0 prompt and 2-level menu.
func RenderText(setup string, previewDir string) string {
	var b strings.Builder
	b.WriteString("SSRAM7A — Step 0\n")
	for _, c := range Step0 {
		b.WriteString("  " + c.Label + "\n")
		if setup == "picture" && previewDir != "" {
			b.WriteString("    preview: " + previewDir + "/step0-" + c.ID + ".svg\n")
		}
	}
	b.WriteString("\nLangkah 2 — Target sosmed\n")
	b.WriteString("  1. Semua (YouTube, Instagram, TikTok, Threads, Facebook, X, LinkedIn, SeleVerse/SeleVista)\n")
	b.WriteString("  2. YouTube\n")
	b.WriteString("  3. Instagram\n")
	b.WriteString("  4. TikTok\n")
	b.WriteString("  5. Threads\n")
	b.WriteString("  6. Facebook\n")
	b.WriteString("  7. X\n")
	b.WriteString("  8. LinkedIn\n")
	b.WriteString("  9. SeleVerse/SeleVista\n")
	b.WriteString("  10. Pilih sendiri (bisa lebih dari satu, mis. 3,4,9)\n")
	b.WriteString("  Simpan pilihan: ssram setup <project_dir> --targets <pilihan>\n")
	b.WriteString("\nMenu 1-6\n")
	for _, top := range Catalog {
		b.WriteString(fmt.Sprintf("%d. %s\n", top.Number, top.Title))
		if setup == "picture" && previewDir != "" {
			b.WriteString(fmt.Sprintf("   preview: %s/menu-%d.svg\n", previewDir, top.Number))
		}
		for _, sub := range top.Subs {
			b.WriteString(fmt.Sprintf("   %s  %s\n", sub.Code, sub.Title))
			if setup == "picture" && previewDir != "" {
				b.WriteString(fmt.Sprintf("      preview: %s/%s.svg\n", previewDir, sub.Code))
			}
		}
	}
	b.WriteString("\nProduction engines\n")
	b.WriteString("  1. ai-video     multi-provider — elevenlabs | google-omni | google-veo | google-flow-free | google-browser\n")
	b.WriteString("  2. html-motion  Gratis Lokal — HTML/CSS/GSAP/Canvas launch films + Vox/Kurzgesagt/Fern/3Blue1Brown\n")
	b.WriteString("  3. motion-2d    Gratis Lokal — FK stickman, 31 expressions, onetake, whiteboard, ply2d\n")
	b.WriteString("  4. photo-motion Gratis Lokal / Ultra-Ringan — still-pose / comic panels (optional, not grokbot default)\n")
	b.WriteString("\nCost classes (state before any paid API generation)\n")
	b.WriteString("  Gratis Lokal                 html-motion, motion-2d, photo-motion\n")
	b.WriteString("  Gratis Kuota Harian/Promo    google-flow-free — Flow 50 credits/day + Vids 25 promo through 2027-01-31\n")
	b.WriteString("  Gratis Kuota Harian/Promo (Browser)  google-browser — Flow/Vids in Browser Laptop (Extension) or Browser VM\n")
	b.WriteString("  Kredit API                   elevenlabs (Pakai Kredit ElevenLabs) | google-omni $0.07/s 720p | google-veo $0.05–$0.40/s\n")
	b.WriteString("  --provider elevenlabs|google-omni|google-veo|google-flow-free|google-browser\n")
	b.WriteString("  google-browser: --browser-app google-flow|google-vids  --browser-target extension|vm  --browser-finish hybrid|full-vids\n")
	b.WriteString("\nImprove Presets (defaults)\n")
	for _, p := range ImprovePresets {
		b.WriteString(fmt.Sprintf("  %s: %s  [%s]\n", p.Label, p.Default, strings.Join(p.Options, " / ")))
	}
	b.WriteString("\nPre-render check: review script + shotlist, then ketik gas.\n")
	b.WriteString("\n")
	b.WriteString(RenderSetupTree())
	return b.String()
}

// PreRenderSummary is the always-on script + shotlist gate.
func PreRenderSummary(code, prompt string) string {
	if _, _, ok := Lookup(code); !ok {
		return "Pre-render: pilih kode menu 1A-6C dulu.\nKetik gas untuk lanjut setelah ringkasan tampil."
	}
	if prompt == "" {
		prompt = "(prompt belum diisi — pakai default mode)"
	}
	return PreRenderSummaryBrain(code, prompt, "", "")
}

// PreRenderSummaryBrain surfaces Default avoided + Fresh angle before gas.
func PreRenderSummaryBrain(code, prompt, avoided, angle string) string {
	return PreRenderSummaryRun(code, prompt, avoided, angle, "", "", "", "", "")
}

// PreRenderSummaryRun adds Engine -> Provider (and google-browser options) after 1A-5C.
func PreRenderSummaryRun(code, prompt, avoided, angle, engine, provider, browserApp, browserTarget, browserFinish string) string {
	top, sub, ok := Lookup(code)
	if !ok {
		return "Pre-render: pilih kode menu 1A-6C dulu.\nKetik gas untuk lanjut setelah ringkasan tampil."
	}
	if prompt == "" {
		prompt = "(prompt belum diisi — pakai default mode)"
	}
	if avoided == "" {
		avoided = "the first generic hook any creator would open with"
	}
	if angle == "" {
		angle = "(roll ssram brain seed before gas)"
	}
	extra := ""
	switch {
	case strings.HasPrefix(sub.Code, "6"):
		extra = "Skill: visualize-explainer for interactive /riset diagrams.\n"
	case strings.HasPrefix(sub.Code, "4"):
		extra = "Skill: visualize-explainer Visual PR/Diff mode (codebase).\n"
		if sub.Code == "4A" || sub.Code == "4B" || sub.Code == "4C" {
			extra += "Remake Audio: 1 Pakai Sound Viral Referensi (reference_audio) / 2 Sinkron Beat + Use Audio IG/TikTok (sync_for_platform) / 3 Audio Baru 3-Layer Original (original_3layer). Honor the user's pick.\n"
		}
	case sub.Code == "3D" || sub.Code == "3C" || sub.Code == "2C" || sub.Code == "1C" || sub.Code == "3A" || sub.Code == "3B" || sub.Code == "2A" || sub.Code == "2B":
		extra = "Camera: Standard / OneTake Continuous. Visual: Clean Vector / Hand-Drawn Whiteboard / 2.5D Sprite-Stack (ply2d).\n"
	}
	if isProductionSubMode(sub.Code) {
		extra += engineProviderBlock(engine, provider, browserApp, browserTarget, browserFinish)
	}
	return fmt.Sprintf("Pre-render check\nMode: %s %s / %s\nPrompt: %s\nDefault avoided: %s\nFresh angle/seed: %s\nShotlist/angle: hook 0-3s, bukti, payoff; 9:16; improve defaults aktif.\n%sKetik gas untuk 1-step approval.\n",
		sub.Code, top.Title, sub.Title, prompt, avoided, angle, extra)
}

func isProductionSubMode(code string) bool {
	if code == "" {
		return false
	}
	return code[0] >= '1' && code[0] <= '5'
}

func engineProviderBlock(engine, provider, browserApp, browserTarget, browserFinish string) string {
	var b strings.Builder
	b.WriteString("Engine -> Provider: ai-video -> elevenlabs | google-omni | google-veo | google-flow-free | google-browser (Gratis Kuota Harian/Promo (Browser))\n")
	prov := NormalizeImprove("provider", provider)
	if provider == "" {
		prov = ""
	}
	if engine != "" {
		b.WriteString("Selected engine: " + NormalizeImprove("engine", engine) + "\n")
	}
	if prov != "" {
		b.WriteString("Selected provider: " + prov + "\n")
	}
	if prov == "google-browser" {
		app := NormalizeImprove("browser_app", browserApp)
		if browserApp == "" {
			app = "google-flow"
		}
		target := NormalizeImprove("browser_target", browserTarget)
		if browserTarget == "" {
			target = "extension"
		}
		finish := NormalizeImprove("browser_finish", browserFinish)
		if browserFinish == "" {
			finish = "hybrid"
		}
		targetLabel := "1. Browser Laptop (Extension)"
		if target == "vm" {
			targetLabel = "2. Browser VM"
		}
		b.WriteString("Browser App: " + app + " (google-flow https://labs.google/fx/tools/flow | google-vids https://vids.new)\n")
		b.WriteString("Browser Target: " + targetLabel + " — pilih 1. Browser Laptop (Extension) atau 2. Browser VM\n")
		if finish == "full-vids" {
			b.WriteString("Finish: full-vids — export edited MP4/GIF from Google Vids, still record render_receipt/checks.\n")
		} else {
			b.WriteString("Finish: hybrid — download hero MP4 clips to clips/, then ssram render (MOTION-01/02, -16 LUFS, Remake Viral Audio, render_receipt).\n")
		}
	}
	return b.String()
}
