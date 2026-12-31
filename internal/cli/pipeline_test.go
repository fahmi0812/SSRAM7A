package cli

import (
	"encoding/json"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"testing"
)

func TestTrendPipelineWritesPicksAndDefaultPathUnchanged(t *testing.T) {
	testEnv(t)
	pipe := t.TempDir()

	code, out, errb := run(t, "trend", "today", "--json", "--limit", "2")
	if code != 0 {
		t.Fatalf("trend default: %s %s", out, errb)
	}
	if strings.Contains(out, "pipeline_picks") {
		t.Fatalf("default trend must not mention pipeline: %s", out)
	}
	if _, err := os.Stat(filepath.Join(pipe, "trends")); !os.IsNotExist(err) {
		t.Fatal("unset pipeline must not write trends/")
	}

	t.Setenv("SSRAM_PIPELINE_DIR", pipe)
	code, out, errb = run(t, "trend", "today", "--json", "--limit", "2")
	if code != 0 {
		t.Fatalf("trend pipeline: %s %s", out, errb)
	}
	var payload map[string]any
	if err := json.Unmarshal([]byte(out), &payload); err != nil {
		t.Fatal(err)
	}
	picks, _ := payload["pipeline_picks"].([]any)
	if len(picks) != 2 {
		t.Fatalf("want 2 picks, got %v payload=%s", picks, out)
	}
	first, _ := picks[0].(string)
	raw, err := os.ReadFile(first)
	if err != nil {
		t.Fatal(err)
	}
	var pick map[string]any
	if err := json.Unmarshal(raw, &pick); err != nil {
		t.Fatal(err)
	}
	if pick["schema"] != "ssram.pipeline.trend.v1" || pick["status"] != "picked" {
		t.Fatalf("pick schema: %v", pick)
	}
	if pick["id"] == "" || pick["title"] == "" {
		t.Fatalf("pick missing fields: %v", pick)
	}

	code, out, errb = run(t, "trend", "today", "--pipeline", "--json", "--limit", "2")
	if code != 0 {
		t.Fatalf("trend --pipeline rerun: %s %s", out, errb)
	}
}

func TestRenderPipelineQueuesOnPassAndSkipsQueueOnQAFail(t *testing.T) {
	dir := testEnv(t)
	pipe := filepath.Join(dir, "pipeline")
	t.Setenv("SSRAM_PIPELINE_DIR", pipe)
	project := filepath.Join(dir, "proj")
	writeCLIStoryboard(t, project, false)
	pack := "- Disclosure Tier (`ai_disclosure`): `stylized_exempt`\n- AI disclosure (QA-14): This content is AI-generated. Pengungkapan AI (QA-14): Konten ini dibuat dengan AI.\n- AI label checklist: Toggle the platform AI label before upload.\n"
	if err := os.WriteFile(filepath.Join(project, "publish_pack.md"), []byte(pack), 0o644); err != nil {
		t.Fatal(err)
	}

	code, out, errb := run(t, "render", "--mode", "komik", "--project", project, "--run", "pipe-fail", "--pipeline", "--pick", "seed-tech-1", "--json")
	if code == 0 {
		t.Fatalf("QA fail must exit non-zero: %s %s", out, errb)
	}
	if _, err := os.Stat(filepath.Join(pipe, "queue", "seed-tech-1", "package.json")); !os.IsNotExist(err) {
		t.Fatal("QA fail must leave queue empty")
	}
	if _, err := os.Stat(filepath.Join(pipe, "persona", "seed-tech-1", "brief.json")); err != nil {
		t.Fatalf("persona work dir missing after fail: %v", err)
	}

	master := filepath.Join(project, "master.wav")
	writeCLIWAV(t, master)
	code, out, errb = run(t, "render", "--mode", "komik", "--project", project, "--run", "pipe-ok", "--pipeline", "--pick", "seed-tech-1", "--audio", master, "--json")
	if code != 0 {
		t.Fatalf("pipeline render: %s %s", out, errb)
	}
	pkgPath := filepath.Join(pipe, "queue", "seed-tech-1", "package.json")
	raw, err := os.ReadFile(pkgPath)
	if err != nil {
		t.Fatal(err)
	}
	var pkg map[string]any
	if err := json.Unmarshal(raw, &pkg); err != nil {
		t.Fatal(err)
	}
	if pkg["schema"] != "ssram.pipeline.package.v1" {
		t.Fatalf("schema=%v", pkg["schema"])
	}
	if pkg["sha256"] == "" || pkg["receipt_id"] == "" {
		t.Fatalf("package missing sha/receipt: %v", pkg)
	}
	if pkg["ai_label_required"] != true {
		t.Fatalf("AI label flags missing: %v", pkg)
	}
	if !strings.Contains(out, "pipeline_dir") && !strings.Contains(errb, "pipeline_dir") {
		t.Fatalf("pipeline root missing from CLI output: %s %s", out, errb)
	}
	if !strings.HasPrefix(pipe, dir) {
		t.Fatalf("test pipeline dir escaped temp: %s", pipe)
	}
	if _, err := os.Stat(filepath.Join(pipe, "queue", "seed-tech-1", "render.mp4")); err != nil {
		t.Fatal(err)
	}
	if _, err := os.Stat(filepath.Join(pipe, "approved")); err != nil {
		t.Fatal("approved/ folder should exist empty")
	}
	entries, _ := os.ReadDir(filepath.Join(pipe, "approved"))
	if len(entries) != 0 {
		t.Fatalf("approved/ must stay empty, got %v", entries)
	}

	code, out, errb = run(t, "render", "--mode", "komik", "--project", project, "--run", "pipe-ok-2", "--pipeline", "--pick", "seed-tech-1", "--audio", master, "--json")
	if code != 0 {
		t.Fatalf("idempotent rerun: %s %s", out, errb)
	}
}

func TestRenderWithoutPipelineKeepsCallerOutput(t *testing.T) {
	dir := testEnv(t)
	project := filepath.Join(dir, "proj")
	writeCLIStoryboard(t, project, false)
	master := filepath.Join(project, "master.wav")
	writeCLIWAV(t, master)
	outMP4 := filepath.Join(dir, "caller.mp4")
	code, out, errb := run(t, "render", "--mode", "komik", "--project", project, "--run", "plain", "--output", outMP4, "--audio", master, "--json")
	if code != 0 {
		t.Fatalf("plain render: %s %s", out, errb)
	}
	if _, err := os.Stat(outMP4); err != nil {
		t.Fatal(err)
	}
	if strings.Contains(out, `"pipeline"`) {
		t.Fatalf("plain render must not attach pipeline: %s", out)
	}
}

func writeCLIStoryboard(t *testing.T, project string, pingpong bool) {
	t.Helper()
	if err := os.MkdirAll(filepath.Join(project, "cels"), 0o755); err != nil {
		t.Fatal(err)
	}
	type pose struct {
		id, role string
		rgb      [3]int
		hold     float64
	}
	var poses []pose
	if pingpong {
		poses = []pose{
			{"A", "", [3]int{220, 20, 20}, 0.22},
			{"B", "", [3]int{20, 20, 220}, 0.22},
			{"A", "", [3]int{220, 20, 20}, 0.22},
			{"B", "", [3]int{20, 20, 220}, 0.22},
		}
	} else {
		poses = []pose{
			{"prep", "prep", [3]int{30, 30, 30}, 1.00},
			{"action", "action", [3]int{30, 160, 30}, 1.00},
			{"peak", "peak", [3]int{200, 180, 20}, 1.00},
			{"settle", "settle", [3]int{30, 30, 180}, 1.00},
		}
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
		row := map[string]any{"id": p.id, "path": rel, "hold_sec": p.hold}
		if p.role != "" {
			row["role"] = p.role
		}
		rows = append(rows, row)
	}
	board, _ := json.Marshal(map[string]any{
		"width": 1080, "height": 1920, "fps": 30, "transition_sec": 0.26,
		"shots": []map[string]any{{"id": "s1", "poses": rows}},
	})
	if err := os.WriteFile(filepath.Join(project, "storyboard.json"), board, 0o644); err != nil {
		t.Fatal(err)
	}
}

func writeCLIWAV(t *testing.T, path string) {
	t.Helper()
	cmd := exec.Command("python3", "-c", `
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
`, path)
	if out, err := cmd.CombinedOutput(); err != nil {
		t.Fatalf("wav: %v %s", err, out)
	}
}
