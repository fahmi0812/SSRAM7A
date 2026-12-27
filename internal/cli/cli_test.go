package cli

import (
	"bytes"
	"encoding/json"
	"os"
	"path/filepath"
	"strings"
	"testing"

	"github.com/fahmi0812/SSRAM7A/internal/menu"
)

func testEnv(t *testing.T) string {
	t.Helper()
	dir := t.TempDir()
	t.Setenv("SSRAM_DATA_DIR", dir)
	t.Setenv("SSRAM_ROOT", findRoot(t))
	t.Setenv("SSRAM_TREND_OFFLINE", "1")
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
