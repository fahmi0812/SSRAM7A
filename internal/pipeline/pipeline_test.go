package pipeline

import (
	"encoding/json"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"

	"github.com/fahmi0812/SSRAM7A/internal/trend"
)

func TestDirOptIn(t *testing.T) {
	t.Setenv("SSRAM_PIPELINE_DIR", "")
	if Dir(false) != "" {
		t.Fatal("unset flag and env must leave pipeline off")
	}
	if Dir(true) != DefaultDir {
		t.Fatalf("flag without env want %s got %s", DefaultDir, Dir(true))
	}
	dir := t.TempDir()
	t.Setenv("SSRAM_PIPELINE_DIR", dir)
	if Dir(false) != dir {
		t.Fatal("env must enable pipeline")
	}
	if Dir(true) == DefaultDir {
		t.Fatal("tests must not resolve the real default pipeline dir")
	}
}

func TestAtomicWriteLeavesNoTemp(t *testing.T) {
	dir := t.TempDir()
	path := filepath.Join(dir, "pick.json")
	if err := AtomicWrite(path, []byte("one\n"), 0o644); err != nil {
		t.Fatal(err)
	}
	if err := AtomicWrite(path, []byte("two\n"), 0o644); err != nil {
		t.Fatal(err)
	}
	raw, err := os.ReadFile(path)
	if err != nil {
		t.Fatal(err)
	}
	if string(raw) != "two\n" {
		t.Fatalf("got %q", raw)
	}
	entries, _ := os.ReadDir(dir)
	for _, e := range entries {
		if strings.HasPrefix(e.Name(), ".tmp-pipeline-") {
			t.Fatalf("temp leftover %s", e.Name())
		}
	}
}

func TestWriteTrendPicksSchemaAndIdempotent(t *testing.T) {
	root := t.TempDir()
	now := time.Date(2026, 12, 31, 5, 0, 0, 0, time.UTC)
	items := []trend.Item{{
		ID: "seed-tech-1", Platform: "tiktok", Title: "Rahasia edit video viral dalam 3 detik",
		Topic: "edit video viral", Score: 98, URL: "https://example.test/v", ObservedOn: "2026-12-27",
	}}
	paths, err := WriteTrendPicks(root, items, now)
	if err != nil {
		t.Fatal(err)
	}
	if len(paths) != 1 {
		t.Fatalf("paths=%v", paths)
	}
	want := filepath.Join(root, "trends", "2026-12-27", "seed-tech-1.json")
	if paths[0] != want {
		t.Fatalf("path %s want %s", paths[0], want)
	}
	var pick TrendPick
	raw, _ := os.ReadFile(want)
	if err := json.Unmarshal(raw, &pick); err != nil {
		t.Fatal(err)
	}
	if pick.Schema != TrendSchema || pick.ID != "seed-tech-1" || pick.Status != "picked" {
		t.Fatalf("pick=%+v", pick)
	}
	firstPicked := pick.PickedAt
	later := now.Add(2 * time.Hour)
	if _, err := WriteTrendPicks(root, items, later); err != nil {
		t.Fatal(err)
	}
	raw, _ = os.ReadFile(want)
	if err := json.Unmarshal(raw, &pick); err != nil {
		t.Fatal(err)
	}
	if pick.PickedAt != firstPicked {
		t.Fatalf("rerun changed picked_at %s -> %s", firstPicked, pick.PickedAt)
	}
}

func TestWriteRenderQueuesOnlyWhenQAPasses(t *testing.T) {
	root := t.TempDir()
	mp4 := filepath.Join(t.TempDir(), "render.mp4")
	if err := os.WriteFile(mp4, []byte("fake-mp4-bytes"), 0o644); err != nil {
		t.Fatal(err)
	}
	failPayload := map[string]any{
		"ok": false, "video_qa_ok": false, "anti_rewind_ok": false, "output_path": mp4,
	}
	res, err := WriteRender(root, RenderWork{PickID: "seed-tech-1", Mode: "komik", OutputMP4: mp4, Payload: failPayload})
	if err != nil {
		t.Fatal(err)
	}
	if queued, _ := res["queued"].(bool); queued {
		t.Fatal("QA fail must not queue")
	}
	if _, err := os.Stat(filepath.Join(root, "queue", "seed-tech-1")); !os.IsNotExist(err) {
		t.Fatal("queue dir must stay empty on QA fail")
	}
	if _, err := os.Stat(filepath.Join(root, "persona", "seed-tech-1", "brief.json")); err != nil {
		t.Fatal("persona work dir should still be written")
	}

	passPayload := map[string]any{
		"ok": true, "video_qa_ok": true, "anti_rewind_ok": true,
		"sha256": "abc", "output_path": mp4,
		"receipt": map[string]any{"receipt_id": "rr_1", "sha256": "abc"},
	}
	res, err = WriteRender(root, RenderWork{PickID: "seed-tech-1", Mode: "komik", OutputMP4: mp4, Payload: passPayload})
	if err != nil {
		t.Fatal(err)
	}
	if queued, _ := res["queued"].(bool); !queued {
		t.Fatalf("pass should queue: %v", res)
	}
	pkgPath := filepath.Join(root, "queue", "seed-tech-1", "package.json")
	var pkg Package
	raw, _ := os.ReadFile(pkgPath)
	if err := json.Unmarshal(raw, &pkg); err != nil {
		t.Fatal(err)
	}
	if pkg.Schema != PackageSchema || pkg.SHA256 != "abc" || pkg.ReceiptID != "rr_1" || pkg.Status != "queued" {
		t.Fatalf("pkg=%+v", pkg)
	}
	if _, err := os.Stat(filepath.Join(root, "queue", "seed-tech-1", "render.mp4")); err != nil {
		t.Fatal(err)
	}

	if _, err := WriteRender(root, RenderWork{PickID: "seed-tech-1", Mode: "komik", OutputMP4: mp4, Payload: failPayload}); err != nil {
		t.Fatal(err)
	}
	if _, err := os.Stat(pkgPath); !os.IsNotExist(err) {
		t.Fatal("failed rerun must remove stale queue package")
	}
}

func TestPackageCopiesAILabelFromPublishPack(t *testing.T) {
	root := t.TempDir()
	project := t.TempDir()
	pack := "# Publish Pack\n\n- Disclosure Tier (`ai_disclosure`): `stylized_exempt`\n- AI disclosure (QA-14): This content is AI-generated. Pengungkapan AI (QA-14): Konten ini dibuat dengan AI.\n- AI label checklist: Toggle the platform AI label before upload. Checklist label AI: Aktifkan label AI di platform sebelum unggah.\n"
	if err := os.WriteFile(filepath.Join(project, "publish_pack.md"), []byte(pack), 0o644); err != nil {
		t.Fatal(err)
	}
	mp4 := filepath.Join(project, "render.mp4")
	if err := os.WriteFile(mp4, []byte("mp4"), 0o644); err != nil {
		t.Fatal(err)
	}
	payload := map[string]any{
		"ok": true, "video_qa_ok": true, "anti_rewind_ok": true,
		"sha256": "deadbeef", "receipt": map[string]any{"receipt_id": "rr_ai"},
	}
	if _, err := WriteRender(root, RenderWork{
		PickID: "pick-ai", Project: project, OutputMP4: mp4, Payload: payload,
	}); err != nil {
		t.Fatal(err)
	}
	raw, err := os.ReadFile(filepath.Join(root, "queue", "pick-ai", "package.json"))
	if err != nil {
		t.Fatal(err)
	}
	var pkg Package
	if err := json.Unmarshal(raw, &pkg); err != nil {
		t.Fatal(err)
	}
	if !pkg.AILabelRequired || pkg.AIDisclosure != "stylized_exempt" {
		t.Fatalf("missing AI flags: %+v", pkg)
	}
	if !strings.Contains(pkg.AIDisclosureLine, "AI disclosure (QA-14)") {
		t.Fatalf("disclosure line=%q", pkg.AIDisclosureLine)
	}
	if !strings.Contains(pkg.AILabelChecklist, "AI label checklist") {
		t.Fatalf("checklist=%q", pkg.AILabelChecklist)
	}
}

func TestQueuedPackageAlwaysCarriesAILabels(t *testing.T) {
	root := t.TempDir()
	t.Setenv("SSRAM_PIPELINE_DIR", root)
	mp4 := filepath.Join(t.TempDir(), "render.mp4")
	if err := os.WriteFile(mp4, []byte("mp4"), 0o644); err != nil {
		t.Fatal(err)
	}
	payload := map[string]any{
		"ok": true, "video_qa_ok": true, "anti_rewind_ok": true,
		"sha256": "abc", "receipt": map[string]any{"receipt_id": "rr_ai_default"},
	}
	if _, err := WriteRender(root, RenderWork{PickID: "no-pack", OutputMP4: mp4, Payload: payload}); err != nil {
		t.Fatal(err)
	}
	raw, err := os.ReadFile(filepath.Join(root, "queue", "no-pack", "package.json"))
	if err != nil {
		t.Fatal(err)
	}
	var pkg Package
	if err := json.Unmarshal(raw, &pkg); err != nil {
		t.Fatal(err)
	}
	if pkg.AIDisclosureLine != DefaultAILine || pkg.AILabelChecklist != DefaultAILabel || !pkg.AILabelRequired {
		t.Fatalf("missing default AI labels: %+v", pkg)
	}

	project := t.TempDir()
	if err := os.WriteFile(filepath.Join(project, "publish_pack.md"), []byte("# Publish Pack\n\n- caption only\n"), 0o644); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(project, "render.mp4"), []byte("mp4"), 0o644); err != nil {
		t.Fatal(err)
	}
	if _, err := WriteRender(root, RenderWork{
		PickID: "blank-pack", Project: project, OutputMP4: filepath.Join(project, "render.mp4"), Payload: payload,
	}); err != nil {
		t.Fatal(err)
	}
	raw, err = os.ReadFile(filepath.Join(root, "queue", "blank-pack", "package.json"))
	if err != nil {
		t.Fatal(err)
	}
	if err := json.Unmarshal(raw, &pkg); err != nil {
		t.Fatal(err)
	}
	if pkg.AIDisclosureLine != DefaultAILine || !pkg.AILabelRequired {
		t.Fatalf("pack without AI line still needs labels: %+v", pkg)
	}
}
