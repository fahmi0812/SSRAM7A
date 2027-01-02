package menu

import (
	"strings"
	"testing"
)

func TestSetupTreeLevel0AndLegacyCodes(t *testing.T) {
	if len(SetupTree) != 2 {
		t.Fatalf("want 2 top-level menus, got %d", len(SetupTree))
	}
	if SetupTree[0].Title != "BUAT KONTEN" || SetupTree[1].Title != "SIAPKAN & CEK" {
		t.Fatalf("level 0 = %q / %q", SetupTree[0].Title, SetupTree[1].Title)
	}
	text := RenderSetupTree()
	if !strings.HasPrefix(strings.TrimSpace(text), "Menu /setup\n1. BUAT KONTEN\n2. SIAPKAN & CEK") {
		t.Fatalf("level 0 must print first:\n%s", text)
	}
	if strings.Contains(text, "Menu 7") {
		t.Fatal("must not introduce Menu 7")
	}
	for _, code := range AllCodes() {
		if _, _, ok := Lookup(code); !ok {
			t.Fatalf("legacy code %s missing", code)
		}
		if !strings.Contains(text, code+"  ") {
			t.Fatalf("setup tree missing legacy %s\n%s", code, text)
		}
	}
	for _, needle := range []string{
		"Hook lab", "5 hook types", "3-second stranger test",
		"1:1 replicate", "Dance one-take", "silent motion",
		"Long video 60-120s", "4-5s tail-to-head",
		"Code-rendered film", "Quick mode", "Film mode",
		"Story-commerce", "VO-timeline", "Frame-sample QA",
		"clip-hook", "remake-formula", "microdrama-studio", "html-motion-studio",
	} {
		if !strings.Contains(text, needle) {
			t.Fatalf("setup tree missing %q", needle)
		}
	}
}

func TestSetupTreeLeavesHaveSkills(t *testing.T) {
	leaves := TreeLeaves()
	if len(leaves) < 40 {
		t.Fatalf("too few leaves: %d", len(leaves))
	}
	for _, leaf := range leaves {
		if strings.TrimSpace(leaf.Skill) == "" {
			t.Fatalf("leaf %s missing skill", leaf.Code)
		}
		if _, ok := TreeLookup(leaf.Code); !ok {
			t.Fatalf("TreeLookup missed %s", leaf.Code)
		}
	}
	if _, _, ok := Lookup("4E"); !ok {
		t.Fatal("Lookup should resolve 4E")
	}
	if _, _, ok := Lookup("H1"); !ok {
		t.Fatal("Lookup should resolve H1")
	}
	if MakeModeFor("4E") != "remake" || MakeModeFor("DT1") != "remake" || MakeModeFor("CF2") != "kartun" {
		t.Fatal("MakeModeFor extra codes")
	}
}

func TestRenderTextStillOrdersStep0ThenMenu16(t *testing.T) {
	text := RenderText("text", "")
	step0 := strings.Index(text, "Step 0")
	langkah2 := strings.Index(text, "Langkah 2")
	menu := strings.Index(text, "Menu 1-6")
	setup := strings.Index(text, "Menu /setup")
	if !(step0 < langkah2 && langkah2 < menu && menu < setup) {
		t.Fatalf("order step0=%d langkah2=%d menu=%d setup=%d", step0, langkah2, menu, setup)
	}
}
