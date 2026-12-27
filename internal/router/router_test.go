package router

import (
	"path/filepath"
	"runtime"
	"testing"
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
}
