package menu

import (
	"os"
	"path/filepath"
	"testing"
)

func TestAllMenuCodesAndStep0(t *testing.T) {
	codes := AllCodes()
	if len(codes) != 24 {
		t.Fatalf("want 24 codes, got %d %v", len(codes), codes)
	}
	for _, c := range codes {
		if _, _, ok := Lookup(c); !ok {
			t.Fatalf("missing %s", c)
		}
	}
	if m, err := ParseStep0("1"); err != nil || m != "picture" {
		t.Fatal(m, err)
	}
	if m, err := ParseStep0("Setup no Picture"); err != nil || m != "text" {
		t.Fatal(m, err)
	}
}

func TestPreviewCardsStayInCache(t *testing.T) {
	dir := filepath.Join(t.TempDir(), "cache", "previews")
	written, err := WritePreviewCards(dir)
	if err != nil {
		t.Fatal(err)
	}
	if len(written) < 30 {
		t.Fatalf("too few cards: %d", len(written))
	}
	if _, err := os.Stat(filepath.Join(dir, "6C.svg")); err != nil {
		t.Fatal(err)
	}
}
