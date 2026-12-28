package router

import (
	"path/filepath"
	"runtime"
	"testing"
	"time"
)

func catalog(t *testing.T) *Catalog {
	t.Helper()
	_, file, _, _ := runtime.Caller(0)
	root := filepath.Clean(filepath.Join(filepath.Dir(file), "..", ".."))
	c, err := LoadCatalog(filepath.Join(root, "registry", "catalog.json"))
	if err != nil {
		t.Fatal(err)
	}
	return c
}

func hitIDs(hits []Hit) []string {
	var ids []string
	for _, h := range hits {
		ids = append(ids, h.Skill.ID)
	}
	return ids
}

func containsID(hits []Hit, id string) bool {
	for _, h := range hits {
		if h.Skill.ID == id {
			return true
		}
	}
	return false
}

func TestCatalogHasFullSkillSet(t *testing.T) {
	c := catalog(t)
	if len(c.Skills) < 95 {
		t.Fatalf("expected ~95+ skills, got %d", len(c.Skills))
	}
}

func TestBM25BilingualRoute(t *testing.T) {
	c := catalog(t)
	hits := c.Route("buat video ugc review produk", "creator", 5)
	if len(hits) == 0 {
		t.Fatal("expected hits for ugc query")
	}
	found := false
	for _, h := range hits {
		if h.Skill.Pack == "creator" {
			found = true
		}
		if h.Score <= 0 {
			t.Fatalf("non-positive score for %s", h.Skill.ID)
		}
	}
	if !found {
		t.Fatal("expected a creator skill")
	}
	idHits := c.Route("riset tren sosmed hari ini", "", 3)
	if len(idHits) == 0 {
		t.Fatal("expected Indonesian trend hits")
	}
	enHits := c.Route("systematic debugging reproduce bug", "dev", 3)
	if len(enHits) == 0 {
		t.Fatal("expected dev hits")
	}
}

func TestRouteAccuracyIndonesianAndEnglish(t *testing.T) {
	c := catalog(t)
	cases := []struct {
		query   string
		pack    string
		wantAny []string
	}{
		{"buat komik episode baru", "creator", []string{"komik-pilot", "ssram-make"}},
		{"debug blender rigging", "3d", []string{"blender-pro", "blender-director"}},
		{"debug blender rigging", "", []string{"blender-pro", "blender-director"}},
		{"systematic debugging reproduce bug", "dev", []string{"systematic-debugging"}},
		{"riset tren sosmed hari ini", "trend", []string{"trend-today", "sosmed-draft"}},
		{"tdd red green refactor", "dev", []string{"tdd-discipline"}},
		{"owasp security review", "dev", []string{"owasp-security"}},
		{"godot shader vfx", "3d", []string{"godot-shaders-vfx"}},
		{"bikin microdrama photorealistic studiozxz pakai google vids bahan", "creator", []string{"microdrama-studio", "browser-video-studio"}},
	}
	for _, tc := range cases {
		hits := c.Route(tc.query, tc.pack, 5)
		if len(hits) == 0 {
			t.Fatalf("%q: no hits", tc.query)
		}
		ok := false
		for _, id := range tc.wantAny {
			if containsID(hits, id) {
				ok = true
				break
			}
		}
		if !ok {
			t.Fatalf("%q: want one of %v, got %v", tc.query, tc.wantAny, hitIDs(hits))
		}
	}
}

func TestMicrodramaRouteReturnsStudioAndBrowser(t *testing.T) {
	c := catalog(t)
	hits := c.RouteFiltered("bikin microdrama photorealistic studiozxz pakai google vids bahan", "creator", "grokbot", 5)
	if !containsID(hits, "microdrama-studio") || !containsID(hits, "browser-video-studio") {
		t.Fatalf("want microdrama-studio and browser-video-studio in top 5, got %v", hitIDs(hits))
	}
}

func TestRouteHarnessMuseFilter(t *testing.T) {
	c := catalog(t)
	hits := c.RouteFiltered("ffmpeg video compress", "creator", "muse", 8)
	for _, h := range hits {
		if !h.Skill.MuseEligible {
			t.Fatalf("muse harness returned non-eligible %s", h.Skill.ID)
		}
	}
}

func TestRouteLatencyUnder10ms(t *testing.T) {
	c := catalog(t)
	queries := []string{
		"buat komik episode baru",
		"debug blender rigging",
		"ugc review produk",
		"trend viral analytics",
		"tdd security architecture",
	}
	for _, q := range queries {
		start := time.Now()
		_ = c.Route(q, "", 5)
		elapsed := time.Since(start)
		if elapsed > 10*time.Millisecond {
			t.Fatalf("query %q took %s", q, elapsed)
		}
	}
}

func TestRouteCommandNL(t *testing.T) {
	verb, mode := RouteCommand("buat komik bergerak episode baru")
	if verb != "make" || mode != "komik" {
		t.Fatalf("got %s %s", verb, mode)
	}
	verb, mode = RouteCommand("riset tren hari ini")
	if verb != "trend" {
		t.Fatalf("got %s %s", verb, mode)
	}
	verb, _ = RouteCommand("/mulai")
	if verb != "start" {
		t.Fatalf("got %s", verb)
	}
	verb, _ = RouteCommand("/setup ./my-studio")
	if verb != "setup" {
		t.Fatalf("got %s", verb)
	}
}
