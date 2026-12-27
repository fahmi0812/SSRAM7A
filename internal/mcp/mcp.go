package mcp

import (
	"archive/tar"
	"archive/zip"
	"compress/gzip"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"os"
	"path/filepath"
	"runtime"
	"strings"
	"time"
)

// Asset is one OS/arch download pin.
type Asset struct {
	URL     string `json:"url"`
	SHA256  string `json:"sha256"`
	Archive string `json:"archive,omitempty"`
	Member  string `json:"member,omitempty"`
}

// Binary is one pinned MCP server.
type Binary struct {
	Name     string           `json:"name"`
	Version  string           `json:"version"`
	Upstream string           `json:"upstream,omitempty"`
	Assets   map[string]Asset `json:"assets"`
}

// OptionalMCP is an opt-in GenMedia server that is never auto-installed.
type OptionalMCP struct {
	Name           string `json:"name"`
	Upstream       string `json:"upstream,omitempty"`
	Optional       bool   `json:"optional"`
	CommitBinaries bool   `json:"commit_binaries"`
	Notes          string `json:"notes,omitempty"`
}

// Manifest is registry/mcp_manifest.json.
type Manifest struct {
	Version  int            `json:"version"`
	Policy   map[string]any `json:"policy,omitempty"`
	Binaries []Binary       `json:"binaries"`
	Optional []OptionalMCP  `json:"optional,omitempty"`
}

// Status is the local install state of one MCP binary.
type Status struct {
	Name      string `json:"name"`
	Version   string `json:"version"`
	Installed bool   `json:"installed"`
	Path      string `json:"path,omitempty"`
	SHA256    string `json:"sha256,omitempty"`
	Verified  bool   `json:"verified"`
	Error     string `json:"error,omitempty"`
}

// Client downloads and verifies MCP binaries.
type Client struct {
	ManifestPath string
	DataDir      string
	HTTP         *http.Client
	GOOS         string
	GOARCH       string
}

func (c *Client) httpClient() *http.Client {
	if c.HTTP != nil {
		return c.HTTP
	}
	return &http.Client{Timeout: 30 * time.Second}
}

func (c *Client) goos() string {
	if c.GOOS != "" {
		return c.GOOS
	}
	return runtime.GOOS
}

func (c *Client) goarch() string {
	if c.GOARCH != "" {
		return c.GOARCH
	}
	return runtime.GOARCH
}

func (c *Client) binDir() string {
	return filepath.Join(c.DataDir, "bin")
}

// LoadManifest reads a pinned MCP manifest.
func LoadManifest(path string) (*Manifest, error) {
	raw, err := os.ReadFile(path)
	if err != nil {
		return nil, err
	}
	var m Manifest
	if err := json.Unmarshal(raw, &m); err != nil {
		return nil, err
	}
	return &m, nil
}

func (c *Client) load() (*Manifest, error) {
	return LoadManifest(c.ManifestPath)
}

func platformKey(goos, goarch string) string {
	return goos + "/" + goarch
}

func exeName(name, goos string) string {
	if goos == "windows" && !strings.HasSuffix(name, ".exe") {
		return name + ".exe"
	}
	return name
}

// List returns pinned MCP names.
func (c *Client) List() ([]Binary, error) {
	m, err := c.load()
	if err != nil {
		return nil, err
	}
	return m.Binaries, nil
}

func fileSHA256(path string) (string, error) {
	f, err := os.Open(path)
	if err != nil {
		return "", err
	}
	defer f.Close()
	h := sha256.New()
	if _, err := io.Copy(h, f); err != nil {
		return "", err
	}
	return hex.EncodeToString(h.Sum(nil)), nil
}

// Status reports installed MCP binaries under DataDir/bin.
func (c *Client) Status() ([]Status, error) {
	m, err := c.load()
	if err != nil {
		return nil, err
	}
	var out []Status
	for _, b := range m.Binaries {
		st := Status{Name: b.Name, Version: b.Version}
		p := filepath.Join(c.binDir(), exeName(b.Name, c.goos()))
		if _, err := os.Stat(p); err == nil {
			st.Installed = true
			st.Path = p
			sum, herr := fileSHA256(p)
			if herr != nil {
				st.Error = herr.Error()
			} else {
				st.SHA256 = sum
				st.Verified = true
			}
		}
		out = append(out, st)
	}
	return out, nil
}

func (c *Client) find(name string) (*Binary, error) {
	m, err := c.load()
	if err != nil {
		return nil, err
	}
	for i := range m.Binaries {
		if m.Binaries[i].Name == name {
			return &m.Binaries[i], nil
		}
	}
	return nil, fmt.Errorf("unknown mcp binary %q", name)
}

func downloadToTemp(client *http.Client, url, dir string) (string, error) {
	if err := os.MkdirAll(dir, 0o755); err != nil {
		return "", err
	}
	tmp, err := os.CreateTemp(dir, ".mcp-dl-*.tmp")
	if err != nil {
		return "", err
	}
	tmpName := tmp.Name()
	cleanup := func() {
		_ = tmp.Close()
		_ = os.Remove(tmpName)
	}
	resp, err := client.Get(url)
	if err != nil {
		cleanup()
		return "", err
	}
	defer resp.Body.Close()
	if resp.StatusCode != http.StatusOK {
		cleanup()
		return "", fmt.Errorf("download %s: HTTP %d", url, resp.StatusCode)
	}
	if _, err := io.Copy(tmp, resp.Body); err != nil {
		cleanup()
		return "", err
	}
	if err := tmp.Close(); err != nil {
		_ = os.Remove(tmpName)
		return "", err
	}
	return tmpName, nil
}

func extractMember(archivePath, archiveKind, member, dest string) error {
	switch archiveKind {
	case "", "raw", "bin":
		in, err := os.Open(archivePath)
		if err != nil {
			return err
		}
		defer in.Close()
		return writeExecutable(dest, in)
	case "tar.gz", "tgz":
		f, err := os.Open(archivePath)
		if err != nil {
			return err
		}
		defer f.Close()
		gz, err := gzip.NewReader(f)
		if err != nil {
			return err
		}
		defer gz.Close()
		tr := tar.NewReader(gz)
		for {
			hdr, err := tr.Next()
			if err == io.EOF {
				break
			}
			if err != nil {
				return err
			}
			base := filepath.Base(hdr.Name)
			if hdr.Typeflag == tar.TypeReg && (base == member || strings.TrimSuffix(base, ".exe") == strings.TrimSuffix(member, ".exe")) {
				return writeExecutable(dest, tr)
			}
		}
		return fmt.Errorf("archive member %q not found", member)
	case "zip":
		zr, err := zip.OpenReader(archivePath)
		if err != nil {
			return err
		}
		defer zr.Close()
		for _, f := range zr.File {
			base := filepath.Base(f.Name)
			if base == member || strings.TrimSuffix(base, ".exe") == strings.TrimSuffix(member, ".exe") {
				rc, err := f.Open()
				if err != nil {
					return err
				}
				err = writeExecutable(dest, rc)
				_ = rc.Close()
				return err
			}
		}
		return fmt.Errorf("zip member %q not found", member)
	default:
		return fmt.Errorf("unsupported archive %q", archiveKind)
	}
}

func writeExecutable(dest string, r io.Reader) error {
	if err := os.MkdirAll(filepath.Dir(dest), 0o755); err != nil {
		return err
	}
	tmp := dest + ".tmp"
	f, err := os.OpenFile(tmp, os.O_CREATE|os.O_WRONLY|os.O_TRUNC, 0o755)
	if err != nil {
		return err
	}
	if _, err := io.Copy(f, r); err != nil {
		_ = f.Close()
		_ = os.Remove(tmp)
		return err
	}
	if err := f.Close(); err != nil {
		_ = os.Remove(tmp)
		return err
	}
	return os.Rename(tmp, dest)
}

// Install downloads, SHA256-verifies, and installs one MCP binary. Fail-closed.
func (c *Client) Install(name string) (Status, error) {
	b, err := c.find(name)
	if err != nil {
		return Status{}, err
	}
	key := platformKey(c.goos(), c.goarch())
	asset, ok := b.Assets[key]
	if !ok {
		return Status{}, fmt.Errorf("%s has no asset for %s", name, key)
	}
	if strings.TrimSpace(asset.SHA256) == "" || strings.TrimSpace(asset.URL) == "" {
		return Status{}, fmt.Errorf("%s asset %s missing url or sha256", name, key)
	}
	tmp, err := downloadToTemp(c.httpClient(), asset.URL, c.binDir())
	if err != nil {
		return Status{}, err
	}
	defer os.Remove(tmp)
	sum, err := fileSHA256(tmp)
	if err != nil {
		_ = os.Remove(tmp)
		return Status{}, err
	}
	if !strings.EqualFold(sum, asset.SHA256) {
		_ = os.Remove(tmp)
		return Status{}, fmt.Errorf("sha256 mismatch for %s: expected %s got %s", name, asset.SHA256, sum)
	}
	dest := filepath.Join(c.binDir(), exeName(b.Name, c.goos()))
	member := asset.Member
	if member == "" {
		member = exeName(b.Name, c.goos())
	}
	if err := extractMember(tmp, asset.Archive, member, dest); err != nil {
		_ = os.Remove(dest)
		return Status{}, err
	}
	got, err := fileSHA256(dest)
	if err != nil {
		return Status{}, err
	}
	return Status{Name: b.Name, Version: b.Version, Installed: true, Path: dest, SHA256: got, Verified: true}, nil
}

// InstallAll installs every pinned binary.
func (c *Client) InstallAll() ([]Status, error) {
	list, err := c.List()
	if err != nil {
		return nil, err
	}
	var out []Status
	for _, b := range list {
		st, err := c.Install(b.Name)
		if err != nil {
			return out, err
		}
		out = append(out, st)
	}
	return out, nil
}

// Verify re-checks installed files exist. Archive pins apply at download time.
func (c *Client) Verify() ([]Status, error) {
	st, err := c.Status()
	if err != nil {
		return nil, err
	}
	for i := range st {
		if !st[i].Installed {
			st[i].Verified = false
			st[i].Error = "not installed"
		}
	}
	return st, nil
}
