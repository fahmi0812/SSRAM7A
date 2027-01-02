package cli

import (
	"bytes"
	"encoding/json"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"testing"

	"github.com/fahmi0812/SSRAM7A/internal/menu"
)

func testEnv(t *testing.T) string {
	t.Helper()
	dir := t.TempDir()
	home := t.TempDir()
	origHome, _ := os.UserHomeDir()
	if userBase := os.Getenv("PYTHONUSERBASE"); userBase != "" {
		t.Setenv("PYTHONUSERBASE", userBase)
	} else if origHome != "" {
		t.Setenv("PYTHONUSERBASE", filepath.Join(origHome, ".local"))
	}
	if cache := os.Getenv("GOCACHE"); cache != "" {
		t.Setenv("GOCACHE", cache)
	} else if orig, err := os.UserHomeDir(); err == nil {
		t.Setenv("GOCACHE", filepath.Join(orig, ".cache", "go-build"))
	}
	if mod := os.Getenv("GOMODCACHE"); mod != "" {
		t.Setenv("GOMODCACHE", mod)
	} else if orig, err := os.UserHomeDir(); err == nil {
		t.Setenv("GOMODCACHE", filepath.Join(orig, "go", "pkg", "mod"))
	}
	if gp := os.Getenv("GOPATH"); gp != "" {
		t.Setenv("GOPATH", gp)
	} else if orig, err := os.UserHomeDir(); err == nil {
		t.Setenv("GOPATH", filepath.Join(orig, "go"))
	}
	t.Setenv("SSRAM_DATA_DIR", dir)
	t.Setenv("SSRAM_ROOT", findRoot(t))
	t.Setenv("SSRAM_TREND_OFFLINE", "1")
	t.Setenv("SSRAM_PIPELINE_DIR", "")
	t.Setenv("HOME", home)
	t.Setenv("SSRAM_UPDATE_SKIP_GIT", "1")
	return dir
}

func findRoot(t *testing.T) string {
	t.Helper()
	wd, err := os.Getwd()
	if err != nil {
		t.Fatal(err)
	}
	dir := wd
	for i := 0; i < 6; i++ {
		if _, err := os.Stat(filepath.Join(dir, "go.mod")); err == nil {
			if _, err := os.Stat(filepath.Join(dir, "engines", "studio")); err == nil {
				return dir
			}
		}
		dir = filepath.Dir(dir)
	}
	t.Fatal("repo root not found")
	return ""
}

func run(t *testing.T, args ...string) (int, string, string) {
	t.Helper()
	var out, errb bytes.Buffer
	code := Run(args, &out, &errb)
	return code, out.String(), errb.String()
}

func TestHelpFlagsExitZero(t *testing.T) {
	testEnv(t)
	for _, args := range [][]string{{"--help"}, {"-h"}, {"help"}} {
		code, out, errb := run(t, args...)
		if code != 0 {
			t.Fatalf("%v exit %d stdout=%s stderr=%s", args, code, out, errb)
		}
		if strings.Contains(out+errb, "unknown command") {
			t.Fatalf("%v printed unknown command: %s %s", args, out, errb)
		}
		if !strings.Contains(out, "ssram") {
			t.Fatalf("%v missing help text: %s", args, out)
		}
	}
}

func TestUnifiedCommandsAndAliases(t *testing.T) {
	testEnv(t)
	cases := [][]string{
		{"start", "--setup", "text", "--menu", "1A", "--json"},
		{"/mulai", "--setup", "2", "--menu", "2A", "--json"},
		{"mulai", "--setup", "text", "--json"},
		{"make", "kartun", "stickman explainer"},
		{"/buat", "kartun"},
		{"motion", "props"},
		{"trend", "tren"},
		{"/riset", "bedah"},
		{"check"},
		{"/cek"},
		{"update"},
		{"brain", "seed", "idea", "--json"},
		{"brain", "refresh"},
	}
	t.Setenv("SSRAM_UPDATE_SKIP_GIT", "1")
	for _, args := range cases {
		code, out, errb := run(t, args...)
		if args[0] == "update" {
			// rebuild may succeed; skip git
			if code != 0 {
				t.Fatalf("%v failed: %s %s", args, out, errb)
			}
			continue
		}
		if code != 0 {
			t.Fatalf("%v exit %d\nstdout=%s\nstderr=%s", args, code, out, errb)
		}
	}
}

func TestNaturalLanguageFallback(t *testing.T) {
	testEnv(t)
	code, out, errb := run(t, "buat video ugc review kopi susu")
	if code != 0 {
		t.Fatalf("nl route failed: %s %s", out, errb)
	}
	code, out, errb = run(t, "riset tren hari ini")
	if code != 0 {
		t.Fatalf("nl trend failed: %s %s", out, errb)
	}
	if !strings.Contains(out, "TrendRadar") && !strings.Contains(out, "READY") {
		t.Fatalf("expected trend payload, got %s", out)
	}
}

func TestStep0PictureAndTextAndMenuCodes(t *testing.T) {
	dir := testEnv(t)
	code, out, errb := run(t, "start", "--setup", "picture", "--menu", "1A", "--json")
	if code != 0 {
		t.Fatalf("picture start: %s %s", out, errb)
	}
	preview := filepath.Join(dir, "cache", "previews")
	if _, err := os.Stat(filepath.Join(preview, "step0-picture.svg")); err != nil {
		t.Fatal("picture preview missing")
	}
	if _, err := os.Stat(filepath.Join(preview, "1A.svg")); err != nil {
		t.Fatal("1A preview missing")
	}
	code, out, errb = run(t, "start", "--setup", "text", "--json")
	if code != 0 {
		t.Fatalf("text start: %s %s", out, errb)
	}
	for _, c := range menu.AllCodes() {
		code, out, errb = run(t, "start", "--setup", "text", "--menu", c, "--kontrol", "Manual", "--intensitas", "Cinematic", "--transisi", "Dissolve", "--pacing", "Cepat", "--audio", "Polos", "--gas", "--json")
		if code != 0 {
			t.Fatalf("menu %s: %s %s", c, out, errb)
		}
		var payload map[string]any
		if err := json.Unmarshal([]byte(out), &payload); err != nil {
			t.Fatal(err)
		}
		if payload["menu"] != c {
			t.Fatalf("menu want %s got %v", c, payload["menu"])
		}
		if payload["approved"] != true {
			t.Fatalf("gas approval missing for %s", c)
		}
	}
}

func TestTrendBedahIdeAndFromTrendHandoff(t *testing.T) {
	testEnv(t)
	t.Setenv("SSRAM_TREND_OFFLINE", "1")
	code, out, errb := run(t, "trend", "bedah", "Rahasia edit video viral dalam 3 detik")
	if code != 0 {
		t.Fatalf("bedah: %s %s", out, errb)
	}
	if !strings.Contains(out, `"formula"`) || !strings.Contains(out, "go-deterministic") {
		t.Fatalf("bedah output: %s", out)
	}
	code, out, errb = run(t, "trend", "ide", "--niche", "tech", "--handoff", "--json")
	if code != 0 {
		t.Fatalf("ide: %s %s", out, errb)
	}
	var payload map[string]any
	if err := json.Unmarshal([]byte(out), &payload); err != nil {
		t.Fatal(err)
	}
	hands, _ := payload["handoffs"].([]any)
	if len(hands) == 0 {
		t.Fatalf("no handoffs: %s", out)
	}
	first, _ := hands[0].(map[string]any)
	id, _ := first["id"].(string)
	mode, _ := first["mode"].(string)
	if id == "" || mode == "" {
		t.Fatalf("handoff missing id/mode: %v", first)
	}
	code, out, errb = run(t, "make", mode, "--from-trend", id)
	if code != 0 {
		t.Fatalf("make from-trend: %s %s", out, errb)
	}
	if !strings.Contains(out, "from-trend") && !strings.Contains(out, id) && !strings.Contains(strings.ToLower(out), mode) {
		t.Fatalf("make output missing handoff context: %s", out)
	}
}

func TestMakeKartunScaffold(t *testing.T) {
	testEnv(t)
	code, out, errb := run(t, "make", "kartun", "stickman")
	if code != 0 {
		t.Fatalf("kartun: %s %s", out, errb)
	}
	if !strings.Contains(out, `"submode"`) || !strings.Contains(out, "shotlist") {
		t.Fatalf("expected kartun preview, got %s", out)
	}
}

func TestMakeKartunPreviewFlagsAndFromTrend(t *testing.T) {
	testEnv(t)
	code, out, errb := run(t, "make", "kartun", "--submode", "3C", "--preview-only", "--improve", "Manual", "--intensity", "Cinematic", "--transition", "Dissolve", "--pacing", "Seimbang", "--audio", "Polos", "infographic")
	if code != 0 {
		t.Fatalf("kartun preview: %s %s", out, errb)
	}
	if !strings.Contains(out, `"submode": "3C"`) || !strings.Contains(out, "PREVIEW") {
		t.Fatalf("preview payload: %s", out)
	}
	code, out, errb = run(t, "motion", "props")
	if code != 0 {
		t.Fatalf("motion props: %s %s", out, errb)
	}
	if !strings.Contains(out, `"count"`) {
		t.Fatalf("props: %s", out)
	}

	code, out, errb = run(t, "trend", "ide", "--niche", "edukasi", "--mode", "kartun", "--handoff", "--json")
	if code != 0 {
		t.Fatalf("ide kartun: %s %s", out, errb)
	}
	var payload map[string]any
	if err := json.Unmarshal([]byte(out), &payload); err != nil {
		t.Fatal(err)
	}
	hands, _ := payload["handoffs"].([]any)
	if len(hands) == 0 {
		t.Fatalf("no handoffs: %s", out)
	}
	first, _ := hands[0].(map[string]any)
	id, _ := first["id"].(string)
	code, out, errb = run(t, "make", "kartun", "--from-trend", id, "--preview-only")
	if code != 0 {
		t.Fatalf("kartun from-trend: %s %s", out, errb)
	}
	if !strings.Contains(out, id) && !strings.Contains(out, "from-trend") && !strings.Contains(out, "from_trend") {
		t.Fatalf("from-trend context missing: %s", out)
	}
}

func TestMotionLintDemo(t *testing.T) {
	dir := testEnv(t)
	code, out, errb := run(t, "make", "kartun", "--preview-only", "lint me")
	if code != 0 {
		t.Fatalf("preview: %s %s", out, errb)
	}
	var payload map[string]any
	if err := json.Unmarshal([]byte(out), &payload); err != nil {
		t.Fatal(err)
	}
	tl := payload["timeline"]
	raw, err := json.Marshal(tl)
	if err != nil {
		t.Fatal(err)
	}
	path := filepath.Join(dir, "timeline.json")
	if err := os.WriteFile(path, raw, 0o644); err != nil {
		t.Fatal(err)
	}
	code, out, errb = run(t, "motion", "lint", path)
	if code != 0 {
		t.Fatalf("motion lint: %s %s", out, errb)
	}
}

func TestPstackVerifyAndShipRequireReceipt(t *testing.T) {
	dir := testEnv(t)
	mp4 := filepath.Join(dir, "adhoc.mp4")
	if err := os.WriteFile(mp4, []byte("adhoc-render"), 0o644); err != nil {
		t.Fatal(err)
	}
	code, out, errb := run(t, "pstack", "start", "--run", "ship1", "--harness", "muse")
	if code != 0 {
		t.Fatalf("start: %s %s", out, errb)
	}
	for _, ev := range []string{"plan", "build", "critic"} {
		code, out, errb = run(t, "pstack", "advance", "--run", "ship1", "--evidence", ev)
		if code != 0 {
			t.Fatalf("advance: %s %s", out, errb)
		}
	}
	code, out, errb = run(t, "pstack", "verify", "--run", "ship1", "--evidence", "ok", "--output", mp4)
	if code == 0 {
		t.Fatalf("verify without receipt must fail: %s %s", out, errb)
	}
	code, out, errb = run(t, "ship", "--output", mp4)
	if code == 0 {
		t.Fatalf("ship without receipt must fail: %s %s", out, errb)
	}
}

func TestRenderCLIAudioFlagsFailClosedAndMasterWAV(t *testing.T) {
	dir := testEnv(t)
	project := filepath.Join(dir, "proj")
	if err := os.MkdirAll(filepath.Join(project, "cels"), 0o755); err != nil {
		t.Fatal(err)
	}
	poses := []struct {
		id, role string
		rgb      [3]int
	}{
		{"prep", "prep", [3]int{30, 30, 30}},
		{"action", "action", [3]int{30, 160, 30}},
		{"peak", "peak", [3]int{200, 180, 20}},
		{"settle", "settle", [3]int{30, 30, 180}},
	}
	rows := []map[string]any{}
	for _, p := range poses {
		rel := filepath.Join("cels", p.id+".png")
		cmd := exec.Command("python3", "-c", `
from PIL import Image, ImageDraw
import sys
img = Image.new("RGB", (1080, 1920), (int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])))
d = ImageDraw.Draw(img)
d.rectangle((30, 60, 180, 220), fill=(255, 255, 255))
img.save(sys.argv[1])
`, filepath.Join(project, rel), itoaCLI(p.rgb[0]), itoaCLI(p.rgb[1]), itoaCLI(p.rgb[2]))
		if out, err := cmd.CombinedOutput(); err != nil {
			t.Fatalf("png: %v %s", err, out)
		}
		rows = append(rows, map[string]any{"id": p.id, "role": p.role, "path": rel, "hold_sec": 1.00})
	}
	board, _ := json.Marshal(map[string]any{
		"width": 1080, "height": 1920, "fps": 30, "transition_sec": 0.26,
		"shots": []map[string]any{{"id": "s1", "poses": rows}},
	})
	if err := os.WriteFile(filepath.Join(project, "storyboard.json"), board, 0o644); err != nil {
		t.Fatal(err)
	}

	silentOut := filepath.Join(dir, "silent.mp4")
	code, out, errb := run(t, "render", "--mode", "komik", "--project", project, "--run", "silent", "--output", silentOut, "--json")
	if code == 0 {
		t.Fatalf("render without audio must fail closed: %s %s", out, errb)
	}

	master := filepath.Join(project, "master.wav")
	wav := exec.Command("python3", "-c", `
import math, struct, wave, sys
path = sys.argv[1]
rate = 44100
n = int(rate * 3.6)
with wave.open(path, "w") as wf:
    wf.setnchannels(2); wf.setsampwidth(2); wf.setframerate(rate)
    frames = bytearray()
    for i in range(n):
        t = i / float(rate)
        sample = 0.42 * (0.72 * math.sin(2 * math.pi * 246 * t) + 0.22 * math.sin(4 * math.pi * 246 * t))
        val = int(max(-0.95, min(0.95, sample)) * 32767)
        frames.extend(struct.pack("<hh", val, val))
    wf.writeframes(bytes(frames))
`, master)
	if outb, err := wav.CombinedOutput(); err != nil {
		t.Fatalf("wav: %v %s", err, outb)
	}
	goodOut := filepath.Join(dir, "good.mp4")
	code, out, errb = run(t, "render", "--mode", "komik", "--project", project, "--run", "master", "--output", goodOut, "--audio", master, "--json")
	if code != 0 {
		t.Fatalf("ssram render --audio failed: %s %s", out, errb)
	}
	var payload map[string]any
	if err := json.Unmarshal([]byte(out), &payload); err != nil {
		t.Fatal(err)
	}
	if payload["audio_mode"] != "master_audio" {
		t.Fatalf("audio_mode=%v payload=%s", payload["audio_mode"], out)
	}
	code, out, errb = run(t, "pstack", "start", "--run", "master", "--harness", "muse")
	if code != 0 {
		t.Fatalf("start: %s %s", out, errb)
	}
	for _, ev := range []string{"plan", "build", "critic"} {
		code, out, errb = run(t, "pstack", "advance", "--run", "master", "--evidence", ev)
		if code != 0 {
			t.Fatalf("advance: %s %s", out, errb)
		}
	}
	code, out, errb = run(t, "pstack", "verify", "--run", "master", "--evidence", "receipt ok", "--output", goodOut)
	if code != 0 {
		t.Fatalf("verify: %s %s", out, errb)
	}
	code, out, errb = run(t, "ship", "--output", goodOut)
	if code != 0 {
		t.Fatalf("ship: %s %s", out, errb)
	}
}

func TestInstallHarnessGrokbotAndMuseUntouched(t *testing.T) {
	testEnv(t)
	base := t.TempDir()
	grok := filepath.Join(base, "grokbot")
	code, out, errb := run(t, "install", "--harness", "grokbot", "--target", grok, "--pack", "creator")
	if code != 0 {
		t.Fatalf("grokbot install: %s %s", out, errb)
	}
	if _, err := os.Stat(filepath.Join(grok, "grokbot.json")); err != nil {
		t.Fatal("grokbot.json missing")
	}
	if _, err := os.Stat(filepath.Join(grok, "skills", "html-motion-studio", "SKILL.md")); err != nil {
		t.Fatal("html-motion-studio missing from grokbot install")
	}
	if _, err := os.Stat(filepath.Join(grok, "skills", "google-video-studio", "SKILL.md")); err != nil {
		t.Fatal("google-video-studio missing from grokbot install")
	}
	if _, err := os.Stat(filepath.Join(grok, "skills", "browser-video-studio", "SKILL.md")); err != nil {
		t.Fatal("browser-video-studio missing from grokbot install")
	}
	muse := filepath.Join(base, "muse")
	code, out, errb = run(t, "install", "--target", "muse", "--dir", muse, "--pack", "creator")
	if code != 0 {
		t.Fatalf("muse install: %s %s", out, errb)
	}
	if _, err := os.Stat(filepath.Join(muse, "custom-skills", "html-motion-studio", "SKILL.md")); err == nil {
		t.Fatal("muse install must skip grokbot-only skills")
	}
	if _, err := os.Stat(filepath.Join(muse, "custom-skills", "google-video-studio", "SKILL.md")); err == nil {
		t.Fatal("muse install must skip grokbot-only google-video skill")
	}
	if _, err := os.Stat(filepath.Join(muse, "custom-skills", "browser-video-studio", "SKILL.md")); err != nil {
		t.Fatal("muse install must include muse-eligible browser-video-studio")
	}
	agents, err := os.ReadFile(filepath.Join(muse, "AGENTS.md"))
	if err != nil {
		t.Fatal(err)
	}
	if len(agents) >= 1600 {
		t.Fatalf("AGENTS.md %d B exceeds 1600", len(agents))
	}
	if 1600-len(agents) < 50 {
		t.Fatalf("AGENTS.md headroom %d < 50", 1600-len(agents))
	}
	if !strings.Contains(string(agents), "ssram setup") {
		t.Fatalf("AGENTS.md missing setup: %s", agents)
	}
}

func TestAIVideoProviderParsingAndCostClasses(t *testing.T) {
	testEnv(t)
	code, out, errb := run(t, "start", "--setup", "text", "--engine", "ai-video", "--provider", "google-omni", "--json")
	if code != 0 {
		t.Fatalf("start google-omni: %s %s", out, errb)
	}
	var payload map[string]any
	if err := json.Unmarshal([]byte(out), &payload); err != nil {
		t.Fatal(err)
	}
	if payload["provider"] != "google-omni" {
		t.Fatalf("provider=%v", payload["provider"])
	}
	if payload["cost_class"] != "Kredit API" {
		t.Fatalf("cost_class=%v", payload["cost_class"])
	}
	code, out, errb = run(t, "start", "--setup", "text", "--provider", "google-flow-free", "--json")
	if code != 0 {
		t.Fatalf("start flow-free: %s %s", out, errb)
	}
	if err := json.Unmarshal([]byte(out), &payload); err != nil {
		t.Fatal(err)
	}
	if payload["engine"] != "ai-video" || payload["cost_class"] != "Gratis Kuota Harian/Promo" {
		t.Fatalf("flow payload=%s", out)
	}
	code, out, errb = run(t, "start", "--setup", "text", "--provider", "sora", "--json")
	if code == 0 {
		t.Fatal("invalid provider must fail")
	}
	if !strings.Contains(errb, "google-omni") || !strings.Contains(errb, "google-flow-free") || !strings.Contains(errb, "google-browser") {
		t.Fatalf("invalid provider error missing options: %s %s", out, errb)
	}
	code, out, errb = run(t, "start", "--setup", "text", "--menu", "1A", "--provider", "google-browser", "--browser-app", "google-vids", "--browser-target", "vm", "--browser-finish", "hybrid", "--json")
	if code != 0 {
		t.Fatalf("start google-browser: %s %s", out, errb)
	}
	if err := json.Unmarshal([]byte(out), &payload); err != nil {
		t.Fatal(err)
	}
	if payload["provider"] != "google-browser" || payload["cost_class"] != "Gratis Kuota Harian/Promo (Browser)" {
		t.Fatalf("google-browser payload=%s", out)
	}
	if payload["browser_app"] != "google-vids" || payload["browser_target"] != "vm" || payload["browser_finish"] != "hybrid" {
		t.Fatalf("browser options payload=%s", out)
	}
	code, out, errb = run(t, "start", "--setup", "text", "--provider", "google-browser", "--browser-app", "google-flow", "--browser-finish", "full-vids", "--json")
	if code == 0 {
		t.Fatal("full-vids with google-flow must fail")
	}
	code, out, errb = run(t, "start", "--setup", "text", "--provider", "elevenlabs", "--browser-app", "google-flow", "--json")
	if code == 0 {
		t.Fatal("browser flags without google-browser must fail")
	}
	code, out, errb = run(t, "start", "--setup", "text", "--provider", "google-flow-free", "--json")
	if code != 0 {
		t.Fatalf("backward compatible google-flow-free: %s %s", out, errb)
	}
	code, _, errb = run(t, "render", "--mode", "ugc", "--project", t.TempDir(), "--provider", "not-a-provider")
	if code == 0 {
		t.Fatal("render invalid provider must fail")
	}
	if !strings.Contains(errb, "elevenlabs") {
		t.Fatalf("render invalid provider: %s", errb)
	}
}

func TestBrainSmokeSeedSlopAndRefresh(t *testing.T) {
	dir := testEnv(t)
	code, out, errb := run(t, "brain", "seed", "visual", "--json")
	if code != 0 {
		t.Fatalf("seed: %s %s", out, errb)
	}
	var first map[string]any
	if err := json.Unmarshal([]byte(out), &first); err != nil {
		t.Fatal(err)
	}
	axes, _ := first["axes"].(map[string]any)
	method, _ := axes["method"].(string)
	if method == "" {
		t.Fatalf("seed missing method: %s", out)
	}
	seen := map[string]bool{method: true}
	for i := 0; i < 11; i++ {
		code, out, errb = run(t, "brain", "seed", "visual", "--json")
		if code != 0 {
			t.Fatalf("seed loop: %s %s", out, errb)
		}
		var payload map[string]any
		_ = json.Unmarshal([]byte(out), &payload)
		ax, _ := payload["axes"].(map[string]any)
		m, _ := ax["method"].(string)
		seen[m] = true
	}
	code, out, errb = run(t, "brain", "seed", "visual", "--json")
	if code != 0 {
		t.Fatalf("seed 13: %s %s", out, errb)
	}
	var thirteenth map[string]any
	_ = json.Unmarshal([]byte(out), &thirteenth)
	ax, _ := thirteenth["axes"].(map[string]any)
	m13, _ := ax["method"].(string)
	if seen[m13] && len(seen) >= 12 {
		// last-12 exclusion: 13th method should not repeat a last-12 value when the pool is large
		t.Fatalf("13th seed reused last-12 method %q seen=%v", m13, seen)
	}

	code, out, errb = run(t, "brain", "check", "Di era digital ini kita siap membawa brand ke level berikutnya.")
	if code == 0 {
		t.Fatalf("BRAIN-01 must reject AI-slop: %s", out)
	}
	code, out, errb = run(t, "brain", "move", "add", "--default-avoided", "generic", "--move", "open on the cracked case at the warung counter")
	if code == 0 {
		t.Fatalf("vague default_avoided must fail: %s %s", out, errb)
	}

	code, out, errb = run(t, "trend", "fetch", "--json")
	if code != 0 {
		t.Fatalf("trend fetch: %s %s", out, errb)
	}
	code, out, errb = run(t, "brain", "refresh")
	if code != 0 {
		t.Fatalf("refresh: %s %s", out, errb)
	}
	var refresh map[string]any
	if err := json.Unmarshal([]byte(out), &refresh); err != nil {
		t.Fatal(err)
	}
	if refresh["ok"] != true {
		t.Fatalf("refresh payload: %s", out)
	}
	live, _ := refresh["live_atoms"].(float64)
	if live <= 0 {
		t.Fatalf("brain refresh must populate brain_fresh_atoms: %s", out)
	}
	_ = dir
}

func TestDramaLintInitAndCheck(t *testing.T) {
	testEnv(t)
	dir := t.TempDir()
	code, out, errb := run(t, "drama", "init", dir, "--brand", "studiozxz")
	if code != 0 {
		t.Fatalf("drama init: %s %s", out, errb)
	}
	ep := filepath.Join(dir, "episode.json")
	code, out, errb = run(t, "drama", "lint", ep)
	if code != 0 {
		t.Fatalf("valid drama lint exit %d: %s %s", code, out, errb)
	}
	if !strings.Contains(out, "PASS") {
		t.Fatalf("expected PASS: %s", out)
	}
	code, out, errb = run(t, "drama", "lint", ep, "--json")
	if code != 0 {
		t.Fatalf("valid drama lint json: %s %s", out, errb)
	}
	var payload map[string]any
	if err := json.Unmarshal([]byte(out), &payload); err != nil {
		t.Fatal(err)
	}
	if payload["ok"] != true {
		t.Fatalf("valid json lint: %s", out)
	}

	raw, err := os.ReadFile(ep)
	if err != nil {
		t.Fatal(err)
	}
	var spec map[string]any
	if err := json.Unmarshal(raw, &spec); err != nil {
		t.Fatal(err)
	}
	spec["ai_disclosure_required"] = false
	spec["target_duration_sec"] = 180
	poison, _ := json.MarshalIndent(spec, "", "  ")
	slop := filepath.Join(dir, "slop.json")
	if err := os.WriteFile(slop, poison, 0o644); err != nil {
		t.Fatal(err)
	}
	code, out, errb = run(t, "drama", "lint", slop)
	if code != 1 {
		t.Fatalf("slop lint must exit 1, got %d: %s %s", code, out, errb)
	}
	if !strings.Contains(out, "MICRODRAMA-01") || !strings.Contains(out, "MICRODRAMA-03") {
		t.Fatalf("slop lint missing gate codes: %s", out)
	}

	code, out, errb = run(t, "preset", "list", "--layer", "looks")
	if code != 0 {
		t.Fatalf("preset list: %s %s", out, errb)
	}
	if !strings.Contains(out, "a24-warm-cafe") {
		t.Fatalf("preset list missing look: %s", out)
	}
	code, out, errb = run(t, "preset", "show", "romcom-2000s-warm")
	if code != 0 {
		t.Fatalf("preset show: %s %s", out, errb)
	}
	if !strings.Contains(out, "2000s-romcom-kodak") || !strings.Contains(out, "look ") {
		t.Fatalf("preset show combo must expand look: %s", out)
	}
	code, out, errb = run(t, "preset", "suggest", "--genre", "microdrama", "--avoid", "romcom-2000s-warm")
	if code != 0 {
		t.Fatalf("preset suggest: %s %s", out, errb)
	}
	if strings.Contains(out, "romcom-2000s-warm") {
		t.Fatalf("suggest must avoid requested combo: %s", out)
	}

	code, out, errb = run(t, "check")
	if code != 0 {
		t.Fatalf("check: %s %s", out, errb)
	}
	var check map[string]any
	if err := json.Unmarshal([]byte(out), &check); err != nil {
		t.Fatal(err)
	}
	md, _ := check["microdrama"].(map[string]any)
	if md["ok"] != true {
		t.Fatalf("check microdrama: %s", out)
	}
}

func TestSetupCLIScaffoldReuseAndJSON(t *testing.T) {
	testEnv(t)
	dir := filepath.Join(t.TempDir(), "cli-studio")
	code, out, errb := run(t, "setup", dir, "--name", "CLI Studio", "--json")
	if code != 0 {
		t.Fatalf("setup first run: %s %s", out, errb)
	}
	var first map[string]any
	if err := json.Unmarshal([]byte(out), &first); err != nil {
		t.Fatal(err)
	}
	if first["project_name"] != "CLI Studio" {
		t.Fatalf("project_name=%v", first["project_name"])
	}
	menuText, _ := first["menu_text"].(string)
	if !strings.Contains(menuText, "1. BUAT KONTEN") || !strings.Contains(menuText, "2. SIAPKAN & CEK") {
		t.Fatalf("setup json missing level-0 menus: %s", out)
	}
	if strings.Contains(menuText, "Menu 7") {
		t.Fatal("setup must not introduce Menu 7")
	}
	sessions, _ := first["sessions"].([]any)
	if len(sessions) != 2 {
		t.Fatalf("sessions: %s", out)
	}
	for _, raw := range sessions {
		s, _ := raw.(map[string]any)
		if s["action"] != "spawn" {
			t.Fatalf("expected spawn: %s", out)
		}
		prompt, _ := s["bootstrap_prompt"].(string)
		if strings.TrimSpace(prompt) == "" || !strings.Contains(strings.ToLower(prompt), "anti-ping-pong") {
			t.Fatalf("bootstrap prompt: %s", out)
		}
	}
	for _, rel := range []string{"BIBLE.md", "STATE.json", "briefs", "episodes", "exports"} {
		if _, err := os.Stat(filepath.Join(dir, rel)); err != nil {
			t.Fatalf("missing %s: %v", rel, err)
		}
	}

	biblePath := filepath.Join(dir, "BIBLE.md")
	if err := os.WriteFile(biblePath, []byte("custom bible\n"), 0o644); err != nil {
		t.Fatal(err)
	}
	code, out, errb = run(t, "/setup", dir, "--json")
	if code != 0 {
		t.Fatalf("setup second run: %s %s", out, errb)
	}
	got, err := os.ReadFile(biblePath)
	if err != nil {
		t.Fatal(err)
	}
	if string(got) != "custom bible\n" {
		t.Fatalf("second setup overwrote BIBLE.md: %s", got)
	}

	statePath := filepath.Join(dir, "STATE.json")
	stateRaw, err := os.ReadFile(statePath)
	if err != nil {
		t.Fatal(err)
	}
	var st map[string]any
	if err := json.Unmarshal(stateRaw, &st); err != nil {
		t.Fatal(err)
	}
	st["sessions"] = map[string]any{"scout": "scout-abc", "studio": "studio-xyz"}
	updated, _ := json.MarshalIndent(st, "", "  ")
	if err := os.WriteFile(statePath, append(updated, '\n'), 0o644); err != nil {
		t.Fatal(err)
	}
	code, out, errb = run(t, "setup", dir, "--json")
	if code != 0 {
		t.Fatalf("setup reuse: %s %s", out, errb)
	}
	var reuse map[string]any
	if err := json.Unmarshal([]byte(out), &reuse); err != nil {
		t.Fatal(err)
	}
	reuseSessions, _ := reuse["sessions"].([]any)
	ids := map[string]string{}
	actions := map[string]string{}
	for _, raw := range reuseSessions {
		s, _ := raw.(map[string]any)
		role, _ := s["role"].(string)
		ids[role], _ = s["existing_id"].(string)
		actions[role], _ = s["action"].(string)
	}
	if actions["studio"] != "reuse" || ids["studio"] != "studio-xyz" {
		t.Fatalf("studio reuse payload: %s", out)
	}
	if actions["scout"] != "reuse" || ids["scout"] != "scout-abc" {
		t.Fatalf("scout reuse payload: %s", out)
	}

	code, out, errb = run(t, "setup")
	if code != 2 {
		t.Fatalf("setup without dir should exit 2, got %d: %s %s", code, out, errb)
	}
}

func itoaCLI(v int) string {
	return string([]byte{'0' + byte(v/100), '0' + byte((v/10)%10), '0' + byte(v%10)})
}

func TestSetupCLIInvalidTargetsCreatesNoFiles(t *testing.T) {
	testEnv(t)
	dir := filepath.Join(t.TempDir(), "bad-targets")
	code, out, errb := run(t, "setup", dir, "--targets", "10", "--json")
	if code != 2 {
		t.Fatalf("invalid targets should exit 2, got %d: %s %s", code, out, errb)
	}
	if _, err := os.Stat(dir); !os.IsNotExist(err) {
		t.Fatalf("invalid targets must not create scaffold, stat err=%v", err)
	}
}

func TestSetupCLITargetsFlagStored(t *testing.T) {
	testEnv(t)
	dir := filepath.Join(t.TempDir(), "with-targets")
	code, out, errb := run(t, "setup", dir, "--targets", "instagram,tiktok,seleverse", "--json")
	if code != 0 {
		t.Fatalf("setup with targets: %s %s", out, errb)
	}
	var res map[string]any
	if err := json.Unmarshal([]byte(out), &res); err != nil {
		t.Fatal(err)
	}
	if res["targets_source"] != "flag" {
		t.Fatalf("targets_source=%v", res["targets_source"])
	}
	targets, _ := res["targets"].([]any)
	if len(targets) != 3 || targets[2] != "seleverse" {
		t.Fatalf("targets=%v", res["targets"])
	}
	raw, err := os.ReadFile(filepath.Join(dir, "STATE.json"))
	if err != nil {
		t.Fatal(err)
	}
	var st map[string]any
	if err := json.Unmarshal(raw, &st); err != nil {
		t.Fatal(err)
	}
	stored, _ := st["targets"].([]any)
	if len(stored) != 3 || stored[0] != "instagram" {
		t.Fatalf("stored targets=%v", st["targets"])
	}
}
