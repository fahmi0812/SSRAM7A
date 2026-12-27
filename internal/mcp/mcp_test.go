package mcp

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"testing"
)

func TestInstallSHA256PassAndTamperFailClosed(t *testing.T) {
	payload := []byte("fake-mcp-binary-v1")
	sum := sha256.Sum256(payload)
	good := hex.EncodeToString(sum[:])

	mux := http.NewServeMux()
	mux.HandleFunc("/good", func(w http.ResponseWriter, r *http.Request) {
		_, _ = w.Write(payload)
	})
	mux.HandleFunc("/tampered", func(w http.ResponseWriter, r *http.Request) {
		_, _ = w.Write([]byte("tampered-bytes"))
	})
	srv := httptest.NewServer(mux)
	defer srv.Close()

	writeManifest := func(url, sha string) string {
		man := Manifest{
			Version: 1,
			Binaries: []Binary{{
				Name:    "codebase-memory-mcp",
				Version: "v0.13.0",
				Assets: map[string]Asset{
					"linux/amd64": {URL: url, SHA256: sha, Archive: "raw", Member: "codebase-memory-mcp"},
				},
			}},
		}
		path := filepath.Join(t.TempDir(), "mcp_manifest.json")
		raw, _ := json.Marshal(man)
		if err := os.WriteFile(path, raw, 0o644); err != nil {
			t.Fatal(err)
		}
		return path
	}

	data := t.TempDir()
	okClient := &Client{
		ManifestPath: writeManifest(srv.URL+"/good", good),
		DataDir:      data,
		HTTP:         srv.Client(),
		GOOS:         "linux",
		GOARCH:       "amd64",
	}
	st, err := okClient.Install("codebase-memory-mcp")
	if err != nil {
		t.Fatal(err)
	}
	if !st.Installed || !st.Verified {
		t.Fatalf("expected verified install, got %+v", st)
	}
	got, err := os.ReadFile(st.Path)
	if err != nil {
		t.Fatal(err)
	}
	if string(got) != string(payload) {
		t.Fatalf("installed payload mismatch")
	}

	badData := t.TempDir()
	badClient := &Client{
		ManifestPath: writeManifest(srv.URL+"/tampered", good),
		DataDir:      badData,
		HTTP:         srv.Client(),
		GOOS:         "linux",
		GOARCH:       "amd64",
	}
	if _, err := badClient.Install("codebase-memory-mcp"); err == nil {
		t.Fatal("expected fail-closed checksum mismatch")
	}
	entries, _ := os.ReadDir(filepath.Join(badData, "bin"))
	for _, e := range entries {
		if e.Name() == "codebase-memory-mcp" || filepath.Ext(e.Name()) == ".tmp" || filepath.Ext(e.Name()) == ".dl.tmp" {
			t.Fatalf("unverified artifact left behind: %s", e.Name())
		}
		if len(e.Name()) > 0 && e.Name()[0] == '.' {
			t.Fatalf("temp download left behind: %s", e.Name())
		}
	}
	if _, err := os.Stat(filepath.Join(badData, "bin", "codebase-memory-mcp")); err == nil {
		t.Fatal("tampered binary must not be installed")
	}
}
