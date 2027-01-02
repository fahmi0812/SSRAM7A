package render

import (
	"encoding/json"
	"os"
	"os/exec"
	"path/filepath"
	"strconv"
	"testing"

	"github.com/fahmi0812/SSRAM7A/internal/aivideo"
	"github.com/fahmi0812/SSRAM7A/internal/ledger"
)

func TestVerifyReceiptFailClosed(t *testing.T) {
	store, err := ledger.Open(filepath.Join(t.TempDir(), "t.db"))
	if err != nil {
		t.Fatal(err)
	}
	defer store.Close()
	mp4 := filepath.Join(t.TempDir(), "adhoc.mp4")
	if err := os.WriteFile(mp4, []byte("not-a-real-mp4"), 0o644); err != nil {
		t.Fatal(err)
	}
	if err := VerifyReceipt(store, mp4, ""); err == nil {
		t.Fatal("adhoc mp4 without receipt must fail closed")
	}
}

func TestVerifyReceiptSHAMismatch(t *testing.T) {
	store, err := ledger.Open(filepath.Join(t.TempDir(), "t.db"))
	if err != nil {
		t.Fatal(err)
	}
	defer store.Close()
	mp4 := filepath.Join(t.TempDir(), "out.mp4")
	if err := os.WriteFile(mp4, []byte("original-bytes"), 0o644); err != nil {
		t.Fatal(err)
	}
	sum, err := FileSHA256(mp4)
	if err != nil {
		t.Fatal(err)
	}
	if err := store.SaveRenderReceipt(ledger.RenderReceipt{
		ReceiptID: "rr_test", RunID: "r1", Mode: "komik", Engine: "engines/studio",
		OutputPath: mp4, SHA256: sum, VideoQAOK: true, AntiRewindOK: true,
	}); err != nil {
		t.Fatal(err)
	}
	if err := VerifyReceipt(store, mp4, "r1"); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(mp4, []byte("tampered-bytes"), 0o644); err != nil {
		t.Fatal(err)
	}
	if err := VerifyReceipt(store, mp4, "r1"); err == nil {
		t.Fatal("tampered sha must fail closed")
	}
}

func writePNG(t *testing.T, path string, r, g, b byte) {
	t.Helper()
	// Minimal unique PNG via python3/Pillow so studio render can load cels.
	cmd := exec.Command("python3", "-c", `
from PIL import Image, ImageDraw
import sys
img = Image.new("RGB", (1080, 1920), (int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])))
d = ImageDraw.Draw(img)
d.rectangle((30, 60, 180, 220), fill=(255, 255, 255))
img.save(sys.argv[1])
`, path, itoa(r), itoa(g), itoa(b))
	if out, err := cmd.CombinedOutput(); err != nil {
		t.Fatalf("png: %v %s", err, out)
	}
}

func itoa(v byte) string {
	return string([]byte{'0' + v/100, '0' + (v/10)%10, '0' + v%10})
}

func writeStoryboard(t *testing.T, dir string, pingpong bool) {
	t.Helper()
	cels := filepath.Join(dir, "cels")
	if err := os.MkdirAll(cels, 0o755); err != nil {
		t.Fatal(err)
	}
	type pose struct {
		id, role string
		rgb      [3]byte
		hold     float64
	}
	var poses []pose
	if pingpong {
		poses = []pose{
			{"A", "", [3]byte{220, 20, 20}, 0.22},
			{"B", "", [3]byte{20, 20, 220}, 0.22},
			{"A", "", [3]byte{220, 20, 20}, 0.22},
			{"B", "", [3]byte{20, 20, 220}, 0.22},
		}
	} else {
		poses = []pose{
			{"prep", "prep", [3]byte{30, 30, 30}, 1.00},
			{"action", "action", [3]byte{30, 160, 30}, 1.00},
			{"peak", "peak", [3]byte{200, 180, 20}, 1.00},
			{"settle", "settle", [3]byte{30, 30, 180}, 1.00},
		}
	}
	rows := []map[string]any{}
	for _, p := range poses {
		rel := filepath.Join("cels", p.id+".png")
		writePNG(t, filepath.Join(dir, rel), p.rgb[0], p.rgb[1], p.rgb[2])
		row := map[string]any{"id": p.id, "path": rel, "hold_sec": p.hold}
		if p.role != "" {
			row["role"] = p.role
		}
		rows = append(rows, row)
	}
	board := map[string]any{
		"width": 1080, "height": 1920, "fps": 30, "transition_sec": 0.26,
		"shots": []map[string]any{{"id": "s1", "poses": rows}},
	}
	raw, _ := json.Marshal(board)
	if err := os.WriteFile(filepath.Join(dir, "storyboard.json"), raw, 0o644); err != nil {
		t.Fatal(err)
	}
}

func TestRenderRejectsPingPongAndWritesReceiptOnForward(t *testing.T) {
	root := findRoot(t)
	t.Setenv("SSRAM_ROOT", root)
	data := t.TempDir()
	t.Setenv("SSRAM_DATA_DIR", data)
	store, err := ledger.Open(filepath.Join(data, "ssram.db"))
	if err != nil {
		t.Fatal(err)
	}
	defer store.Close()

	bad := t.TempDir()
	writeStoryboard(t, bad, true)
	badOut := filepath.Join(bad, "bad.mp4")
	payload, err := Run(store, Options{Mode: "komik", Project: bad, RunID: "bad", Output: badOut, AllowPlaceholderAudio: true})
	if err != nil {
		t.Fatal(err)
	}
	if ok, _ := payload["ok"].(bool); ok {
		t.Fatalf("ping-pong render must fail: %v", payload)
	}
	if written, _ := payload["receipt_written"].(bool); written {
		t.Fatal("receipt must not be written on failed gates")
	}

	good := t.TempDir()
	writeStoryboard(t, good, false)
	goodOut := filepath.Join(good, "good.mp4")
	payload, err = Run(store, Options{Mode: "komik", Project: good, RunID: "good", Output: goodOut, AllowPlaceholderAudio: true})
	if err != nil {
		t.Fatal(err)
	}
	if ok, _ := payload["ok"].(bool); !ok {
		t.Fatalf("forward render must pass: %v", payload)
	}
	if err := VerifyReceipt(store, goodOut, "good"); err != nil {
		t.Fatal(err)
	}
	if rec, err := store.FindReceiptByPath(goodOut); err != nil {
		t.Fatal(err)
	} else if rec.AudioMode != "placeholder_audio" {
		t.Fatalf("placeholder receipt audio_mode=%q", rec.AudioMode)
	}
}

func writeWAV(t *testing.T, path string, freq float64, seconds float64) {
	t.Helper()
	cmd := exec.Command("python3", "-c", `
import math, struct, sys, wave
path, freq, seconds = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
rate = 44100
n = max(1, int(rate * seconds))
with wave.open(path, "w") as wf:
    wf.setnchannels(2)
    wf.setsampwidth(2)
    wf.setframerate(rate)
    frames = bytearray()
    for i in range(n):
        t = i / float(rate)
        sample = 0.42 * (0.72 * math.sin(2 * math.pi * freq * t) + 0.22 * math.sin(4 * math.pi * freq * t))
        val = int(max(-0.95, min(0.95, sample)) * 32767)
        frames.extend(struct.pack("<hh", val, val))
    wf.writeframes(bytes(frames))
`, path, strconv.FormatFloat(freq, 'f', 3, 64), strconv.FormatFloat(seconds, 'f', 3, 64))
	if out, err := cmd.CombinedOutput(); err != nil {
		t.Fatalf("wav: %v %s", err, out)
	}
}

func TestRenderFailClosedWithoutAudioAndAcceptsMasterWAV(t *testing.T) {
	root := findRoot(t)
	t.Setenv("SSRAM_ROOT", root)
	data := t.TempDir()
	t.Setenv("SSRAM_DATA_DIR", data)
	store, err := ledger.Open(filepath.Join(data, "ssram.db"))
	if err != nil {
		t.Fatal(err)
	}
	defer store.Close()

	silent := t.TempDir()
	writeStoryboard(t, silent, false)
	silentOut := filepath.Join(silent, "silent.mp4")
	payload, err := Run(store, Options{Mode: "komik", Project: silent, RunID: "silent", Output: silentOut})
	if err != nil {
		t.Fatal(err)
	}
	if ok, _ := payload["ok"].(bool); ok {
		t.Fatalf("render without audio must fail closed: %v", payload)
	}
	if written, _ := payload["receipt_written"].(bool); written {
		t.Fatal("receipt must not be written when audio is missing")
	}

	good := t.TempDir()
	writeStoryboard(t, good, false)
	master := filepath.Join(good, "master.wav")
	writeWAV(t, master, 246, 3.6)
	goodOut := filepath.Join(good, "good.mp4")
	payload, err = Run(store, Options{Mode: "komik", Project: good, RunID: "master", Output: goodOut, Audio: master})
	if err != nil {
		t.Fatal(err)
	}
	if ok, _ := payload["ok"].(bool); !ok {
		t.Fatalf("master audio render must pass: %v", payload)
	}
	if mode, _ := payload["audio_mode"].(string); mode != "master_audio" {
		t.Fatalf("audio_mode=%v payload=%v", payload["audio_mode"], payload)
	}
	rec, err := store.FindReceiptByPath(goodOut)
	if err != nil {
		t.Fatal(err)
	}
	if rec.AudioMode != "master_audio" {
		t.Fatalf("receipt audio_mode=%q", rec.AudioMode)
	}
	if err := VerifyReceipt(store, goodOut, "master"); err != nil {
		t.Fatal(err)
	}
}

func TestHTMLMotionEngineFailClosedAndReceipt(t *testing.T) {
	root := findRoot(t)
	t.Setenv("SSRAM_ROOT", root)
	data := t.TempDir()
	t.Setenv("SSRAM_DATA_DIR", data)
	store, err := ledger.Open(filepath.Join(data, "ssram.db"))
	if err != nil {
		t.Fatal(err)
	}
	defer store.Close()

	silent := t.TempDir()
	silentOut := filepath.Join(silent, "silent.mp4")
	payload, err := Run(store, Options{Mode: "ugc", Engine: "html-motion", Style: "launch", Project: silent, RunID: "html-silent", Output: silentOut})
	if err != nil {
		t.Fatal(err)
	}
	if ok, _ := payload["ok"].(bool); ok {
		t.Fatalf("html-motion without audio must fail closed: %v", payload)
	}

	good := t.TempDir()
	master := filepath.Join(good, "master.wav")
	writeWAV(t, master, 220, 3.2)
	goodOut := filepath.Join(good, "good.mp4")
	payload, err = Run(store, Options{Mode: "ugc", Engine: "html-motion", Style: "vox", Project: good, RunID: "html-good", Output: goodOut, Audio: master})
	if err != nil {
		t.Fatal(err)
	}
	if ok, _ := payload["ok"].(bool); !ok {
		t.Fatalf("html-motion render must pass: %v", payload)
	}
	if payload["engine"] != "html-motion" {
		t.Fatalf("engine=%v", payload["engine"])
	}
	rec, err := store.FindReceiptByPath(goodOut)
	if err != nil {
		t.Fatal(err)
	}
	if rec.Engine != "html-motion" {
		t.Fatalf("receipt engine=%q", rec.Engine)
	}
}

func TestGoogleBrowserRenderRecordsOptionsAndFullVidsGIF(t *testing.T) {
	root := findRoot(t)
	t.Setenv("SSRAM_ROOT", root)
	data := t.TempDir()
	t.Setenv("SSRAM_DATA_DIR", data)
	store, err := ledger.Open(filepath.Join(data, "ssram.db"))
	if err != nil {
		t.Fatal(err)
	}
	defer store.Close()

	missing := t.TempDir()
	payload, err := Run(store, Options{
		Mode: "ugc", Engine: "ai-video", Provider: "google-browser",
		BrowserApp: "google-flow", BrowserTarget: "extension", BrowserFinish: "hybrid",
		Project: missing, RunID: "gb-missing", Output: filepath.Join(missing, "out.mp4"),
		AllowPlaceholderAudio: true,
	})
	if err != nil {
		t.Fatal(err)
	}
	if ok, _ := payload["ok"].(bool); ok {
		t.Fatalf("google-browser without clips must fail closed: %v", payload)
	}

	gifProj := t.TempDir()
	if err := os.MkdirAll(filepath.Join(gifProj, "clips"), 0o755); err != nil {
		t.Fatal(err)
	}
	gif := []byte("GIF89a-ssram-full-vids")
	if err := os.WriteFile(filepath.Join(gifProj, "clips", "export.gif"), gif, 0o644); err != nil {
		t.Fatal(err)
	}
	gifOut := filepath.Join(gifProj, "export.gif")
	payload, err = Run(store, Options{
		Mode: "ugc", Engine: "ai-video", Provider: "google-browser",
		BrowserApp: "google-vids", BrowserTarget: "vm", BrowserFinish: "full-vids",
		Project: gifProj, RunID: "gb-gif", Output: gifOut,
	})
	if err != nil {
		t.Fatal(err)
	}
	if ok, _ := payload["ok"].(bool); !ok {
		t.Fatalf("full-vids gif export must pass: %v", payload)
	}
	if payload["provider"] != "google-browser" {
		t.Fatalf("provider=%v", payload["provider"])
	}
	if payload["cost_class"] != aivideo.CostGratisKuotaBrowser {
		t.Fatalf("cost_class=%v", payload["cost_class"])
	}
	if payload["browser_app"] != "google-vids" || payload["browser_target"] != "vm" || payload["browser_finish"] != "full-vids" {
		t.Fatalf("browser payload=%v", payload)
	}
	if written, _ := payload["receipt_written"].(bool); !written {
		t.Fatalf("full-vids must write receipt: %v", payload)
	}
	if err := VerifyReceipt(store, gifOut, "gb-gif"); err != nil {
		t.Fatal(err)
	}

	if _, err := Run(store, Options{
		Mode: "ugc", Engine: "ai-video", Provider: "google-browser",
		BrowserApp: "google-flow", BrowserFinish: "full-vids",
		Project: gifProj, RunID: "gb-bad", Output: filepath.Join(gifProj, "bad.gif"),
	}); err == nil {
		t.Fatal("full-vids with google-flow must fail validation")
	}
}

func TestUnknownComboFailsClosed(t *testing.T) {
	_, err := Run(nil, Options{Mode: "ugc", Project: t.TempDir(), Combo: "not-a-combo"})
	if err == nil {
		t.Fatal("unknown combo must fail closed")
	}
}

func TestApplyLookGrade(t *testing.T) {
	if _, err := exec.LookPath("ffmpeg"); err != nil {
		t.Fatal("ffmpeg required")
	}
	dir := t.TempDir()
	t.Setenv("SSRAM_DATA_DIR", dir)
	src := filepath.Join(dir, "src.mp4")
	cmd := exec.Command("ffmpeg", "-v", "error", "-y",
		"-f", "lavfi", "-i", "testsrc2=duration=0.4:size=320x180:rate=10",
		"-f", "lavfi", "-i", "sine=frequency=440:duration=0.4",
		"-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", src)
	if out, err := cmd.CombinedOutput(); err != nil {
		t.Fatalf("seed mp4: %v %s", err, out)
	}
	if err := applyLookGrade(src, "eq=contrast=1.05:saturation=1.04,unsharp=5:5:0.4:5:5:0.0"); err != nil {
		t.Fatal(err)
	}
	if st, err := os.Stat(src); err != nil || st.Size() < 100 {
		t.Fatalf("graded mp4 missing: %v", err)
	}
}

func TestApplyUpscaleAndTwoPassLoudnorm(t *testing.T) {
	if _, err := exec.LookPath("ffmpeg"); err != nil {
		t.Fatal("ffmpeg required")
	}
	if _, err := parseUpscaleTarget("8k"); err == nil {
		t.Fatal("unknown upscale target must fail")
	}
	dir := t.TempDir()
	t.Setenv("SSRAM_DATA_DIR", dir)
	src := filepath.Join(dir, "vert.mp4")
	cmd := exec.Command("ffmpeg", "-v", "error", "-y",
		"-f", "lavfi", "-i", "testsrc2=duration=0.6:size=180x320:rate=10",
		"-f", "lavfi", "-i", "sine=frequency=440:duration=0.6",
		"-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", src)
	if out, err := cmd.CombinedOutput(); err != nil {
		t.Fatalf("seed mp4: %v %s", err, out)
	}
	w, h, err := applyUpscale(src, "2k")
	if err != nil {
		t.Fatalf("applyUpscale: %v", err)
	}
	if w != 1440 || h != 2560 {
		t.Fatalf("want vertical 2K 1440x2560, got %dx%d", w, h)
	}
	gotW, gotH, err := probeVideoDimensions(src)
	if err != nil {
		t.Fatalf("probeVideoDimensions: %v", err)
	}
	if gotW != 1440 || gotH != 2560 {
		t.Fatalf("probed dimensions %dx%d, want 1440x2560", gotW, gotH)
	}
	if err := applyTwoPassLoudnorm(src); err != nil {
		t.Fatalf("applyTwoPassLoudnorm: %v", err)
	}
	if st, err := os.Stat(src); err != nil || st.Size() < 1000 {
		t.Fatalf("finished mp4 invalid: %v", err)
	}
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
			return dir
		}
		dir = filepath.Dir(dir)
	}
	t.Fatal("root not found")
	return ""
}
