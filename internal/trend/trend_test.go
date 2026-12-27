package trend

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"strings"
	"testing"

	"github.com/fahmi0812/SSRAM7A/internal/ledger"
)

func repoRoot(t *testing.T) string {
	t.Helper()
	_, file, _, _ := runtime.Caller(0)
	return filepath.Clean(filepath.Join(filepath.Dir(file), "..", ".."))
}

func testEngine(t *testing.T) *Engine {
	t.Helper()
	t.Setenv("SSRAM_TREND_OFFLINE", "1")
	root := repoRoot(t)
	led, err := ledger.Open(filepath.Join(t.TempDir(), "ssram.db"))
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { _ = led.Close() })
	eng, err := Open(root, led)
	if err != nil {
		t.Fatal(err)
	}
	return eng
}

func TestFormulasRegistryIntegrity(t *testing.T) {
	lib, err := LoadFormulas(DefaultFormulasPath(repoRoot(t)))
	if err != nil {
		t.Fatal(err)
	}
	if len(lib.Formulas) != 12 || len(lib.Findings) != 5 {
		t.Fatalf("formulas=%d findings=%d", len(lib.Formulas), len(lib.Findings))
	}
	for _, id := range []string{"F01", "F12"} {
		if lib.FormulaByID(id) == nil {
			t.Fatalf("missing %s", id)
		}
	}
	for _, id := range []string{"K01", "K05"} {
		if lib.FindingByID(id) == nil {
			t.Fatalf("missing %s", id)
		}
	}
}

func TestIngestFTSBedahIdeAndHandoff(t *testing.T) {
	eng := testEngine(t)
	items, source, err := eng.Today("tech", 5)
	if err != nil {
		t.Fatal(err)
	}
	if source != "seed" {
		t.Fatalf("offline source=%s", source)
	}
	if len(items) == 0 {
		t.Fatal("no trend items")
	}
	hits, err := eng.Store.SearchItems("edit video", 5)
	if err != nil {
		t.Fatal(err)
	}
	if len(hits) == 0 {
		t.Fatal("fts miss")
	}
	res, err := eng.Bedah("Rahasia edit video viral dalam 3 detik", false)
	if err != nil {
		t.Fatal(err)
	}
	if res.Formula.ID == "" || res.Engine != "go-deterministic" {
		t.Fatalf("%+v", res)
	}
	if res.CTA == "" || res.Pacing == "" || res.Hook == "" {
		t.Fatalf("missing hook/pacing/cta: %+v", res)
	}
	ideas, hands, err := eng.Ide("tech", "F04", "1", true)
	if err != nil {
		t.Fatal(err)
	}
	if len(ideas) == 0 || len(hands) == 0 {
		t.Fatalf("ideas=%d handoffs=%d", len(ideas), len(hands))
	}
	if ideas[0].Mode != "ugc" {
		t.Fatalf("mode=%s", ideas[0].Mode)
	}
	got, err := eng.LoadHandoff(hands[0].ID)
	if err != nil {
		t.Fatal(err)
	}
	if got.HookFormula != "F04" || got.Topic == "" || got.ShotBrief == "" {
		t.Fatalf("%+v", got)
	}
}

func TestHTTPAPIEndpoints(t *testing.T) {
	eng := testEngine(t)
	srv := httptest.NewServer(eng.Handler())
	t.Cleanup(srv.Close)

	mustGET := func(path string) map[string]any {
		t.Helper()
		resp, err := http.Get(srv.URL + path)
		if err != nil {
			t.Fatal(err)
		}
		defer resp.Body.Close()
		if resp.StatusCode != 200 {
			t.Fatalf("%s status %d", path, resp.StatusCode)
		}
		var payload map[string]any
		if strings.HasPrefix(path, "/api/") {
			if err := json.NewDecoder(resp.Body).Decode(&payload); err != nil {
				t.Fatal(err)
			}
		}
		return payload
	}

	health := mustGET("/api/health")
	if health["ok"] != true {
		t.Fatalf("health %+v", health)
	}
	formulas := mustGET("/api/formulas")
	raw, _ := json.Marshal(formulas["formulas"])
	if !strings.Contains(string(raw), "F01") || !strings.Contains(string(raw), "F12") {
		t.Fatalf("formulas payload missing ids")
	}
	trends := mustGET("/api/trends?niche=tech&limit=3")
	if trends["ok"] != true {
		t.Fatalf("trends %+v", trends)
	}
	bedah := mustGET("/api/bedah?input=Rahasia+edit+video+viral+dalam+3+detik")
	if bedah["formula"] == nil {
		t.Fatalf("bedah %+v", bedah)
	}
	ide := mustGET("/api/ide?niche=tech&formula=F04&mode=1&handoff=1")
	if ide["ok"] != true {
		t.Fatalf("ide %+v", ide)
	}
	hands := mustGET("/api/handoffs")
	if hands["ok"] != true {
		t.Fatalf("handoffs %+v", hands)
	}
	resp, err := http.Get(srv.URL + "/")
	if err != nil {
		t.Fatal(err)
	}
	defer resp.Body.Close()
	if resp.StatusCode != 200 {
		t.Fatalf("dashboard %d", resp.StatusCode)
	}
}

func TestWorkerProbeGraceful(t *testing.T) {
	root := repoRoot(t)
	script := WorkerPath(root)
	if _, err := os.Stat(script); err != nil {
		t.Fatal(err)
	}
	cmd := exec.Command("python3", script, "--probe")
	out, err := cmd.CombinedOutput()
	if err != nil {
		t.Fatalf("probe failed: %v %s", err, out)
	}
	var payload map[string]any
	if err := json.Unmarshal(out, &payload); err != nil {
		t.Fatalf("probe json: %v %s", err, out)
	}
	if payload["ok"] != true {
		t.Fatalf("%s", out)
	}
	if payload["ml_ready"] != false && payload["ml_ready"] != true {
		t.Fatalf("ml_ready missing: %s", out)
	}
}

func TestDeepMLMissingHint(t *testing.T) {
	eng := testEngine(t)
	res, err := eng.Bedah("clip.mp4", true)
	if err != nil {
		t.Fatal(err)
	}
	if res.DeepML == nil {
		t.Fatal("expected deep_ml payload")
	}
}
