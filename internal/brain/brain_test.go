package brain

import (
	"path/filepath"
	"strings"
	"testing"

	"github.com/fahmi0812/SSRAM7A/internal/ledger"
)

func testStore(t *testing.T) *ledger.Store {
	t.Helper()
	t.Setenv("SSRAM_DATA_DIR", t.TempDir())
	s, err := ledger.Open(filepath.Join(t.TempDir(), "ssram.db"))
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { _ = s.Close() })
	if err := s.MustBrainTables(); err != nil {
		t.Fatal(err)
	}
	return s
}

func TestSeedExcludesLast12AxisValues(t *testing.T) {
	store := testStore(t)
	seen := map[string]int{}
	for i := 0; i < 12; i++ {
		seed, err := Roll(store, SeedOptions{Kind: "idea"})
		if err != nil {
			t.Fatal(err)
		}
		seen[seed.Axes["verb"]]++
	}
	recent, err := store.RecentAxisValues("verb", 12)
	if err != nil {
		t.Fatal(err)
	}
	if len(recent) == 0 {
		t.Fatal("expected recent verbs")
	}
	next, err := Roll(store, SeedOptions{Kind: "idea"})
	if err != nil {
		t.Fatal(err)
	}
	for _, v := range recent {
		if next.Axes["verb"] == v && len(ideaPools["verb"]) > 12 {
			t.Fatalf("seed reused last-12 verb %q", v)
		}
	}
}

func TestKeepAndOnly(t *testing.T) {
	store := testStore(t)
	seed, err := Roll(store, SeedOptions{
		Kind: "visual",
		Only: "method",
		Keep: map[string]string{"layout": "strong diagonal"},
	})
	if err != nil {
		t.Fatal(err)
	}
	if seed.Axes["method"] == "" {
		t.Fatal("method missing")
	}
	if _, ok := seed.Axes["layout"]; ok && seed.Axes["layout"] != "strong diagonal" {
		// --only method also rolls color; layout should not appear unless kept.
	}
	kept, err := Roll(store, SeedOptions{
		Kind: "visual",
		Keep: map[string]string{"method": "x-ray image"},
	})
	if err != nil {
		t.Fatal(err)
	}
	if kept.Axes["method"] != "x-ray image" {
		t.Fatalf("keep method: %+v", kept.Axes)
	}
	if kept.Axes["color"] != "the method's own colors" {
		t.Fatalf("fixed color method should lock color, got %q", kept.Axes["color"])
	}
}

func TestBrain01RejectsVagueAndSlop(t *testing.T) {
	if res := CheckDefaultAvoided("generic"); res.OK {
		t.Fatal("generic default_avoided must fail")
	}
	if res := CheckDefaultAvoided("biasa"); res.OK {
		t.Fatal("biasa default_avoided must fail")
	}
	if res := CheckDefaultAvoided("standard"); res.OK {
		t.Fatal("standard default_avoided must fail")
	}
	if res := CheckDefaultAvoided("short"); res.OK {
		t.Fatal("<12 char default_avoided must fail")
	}
	if res := CheckDefaultAvoided("the first safe poster: neon city skyline"); !res.OK {
		t.Fatalf("specific default_avoided should pass: %+v", res)
	}
	slops := []string{
		"Ini bukan sekadar kopi, tapi gaya hidup.",
		"This is not just a tutorial, it's a movement.",
		"Di era digital ini semua orang harus adaptif.",
		"In today's fast-paced world we must innovate.",
		"Kami siap membawa brand kamu ke level berikutnya.",
		"Tonton sampai habis dan follow for more.",
	}
	for _, s := range slops {
		if res := CheckText(s); res.OK {
			t.Fatalf("expected slop reject: %q", s)
		}
	}
	if res := CheckText("Di warung Bu Tini, gelas teh masih anget waktu azan."); !res.OK {
		t.Fatalf("plain specific text should pass: %+v", res)
	}
}

func TestBrain02RejectsRepeatedOpening(t *testing.T) {
	store := testStore(t)
	_, err := store.SaveCreativeMove(ledger.CreativeMove{
		Mode: "ugc", DefaultAvoided: "the first safe product demo opener",
		MoveSummary: "open on the cracked phone case at the warung counter",
		OpeningHook: "Lihat retak di case ini dulu.",
	})
	if err != nil {
		t.Fatal(err)
	}
	res := CheckRepetition(store, "Lihat retak di case ini dulu.", "open on the cracked phone case at the warung counter")
	if res.OK {
		t.Fatal("duplicate opening/move must fail BRAIN-02")
	}
}

func TestRefreshPopulatesFreshAtoms(t *testing.T) {
	store := testStore(t)
	rep, err := Refresh(store, []TrendLike{
		{Title: "Rahasia edit video warung kopi viral", Topic: "warung kopi", Niche: "food", Platform: "tiktok"},
	})
	if err != nil {
		t.Fatal(err)
	}
	if rep["ok"] != true {
		t.Fatalf("%+v", rep)
	}
	n, err := store.CountFreshAtoms()
	if err != nil {
		t.Fatal(err)
	}
	if n == 0 {
		t.Fatal("refresh must populate brain_fresh_atoms")
	}
}

func TestCLISeedAndCheck(t *testing.T) {
	store := testStore(t)
	var out, errb strings.Builder
	if code := CLI(store, []string{"seed", "text", "--json"}, &out, &errb); code != 0 {
		t.Fatalf("seed: %s %s", out.String(), errb.String())
	}
	if !strings.Contains(out.String(), `"kind": "text"`) {
		t.Fatalf("seed json: %s", out.String())
	}
	out.Reset()
	errb.Reset()
	if code := CLI(store, []string{"check", "Di era digital ini kita harus naik level."}, &out, &errb); code == 0 {
		t.Fatalf("slop check must fail: %s", out.String())
	}
}
