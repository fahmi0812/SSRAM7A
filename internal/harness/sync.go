package harness

import (
	"fmt"
	"io"
	"os"
	"path/filepath"
	"strings"
)

func defaultProfilesDir() string {
	home, _ := os.UserHomeDir()
	return filepath.Join(home, ".antigravity-accounts", "profiles")
}

func discoverProfiles(profilesDir string) []string {
	if profilesDir == "" {
		return nil
	}
	entries, err := os.ReadDir(profilesDir)
	if err != nil {
		return nil
	}
	var out []string
	for _, e := range entries {
		if !e.IsDir() || strings.HasPrefix(e.Name(), ".") {
			continue
		}
		out = append(out, filepath.Join(profilesDir, e.Name()))
	}
	return out
}

func linkOrCopyFile(src, dst string) error {
	if err := os.MkdirAll(filepath.Dir(dst), 0o755); err != nil {
		return err
	}
	_ = os.Remove(dst)
	if err := os.Link(src, dst); err == nil {
		return nil
	}
	in, err := os.Open(src)
	if err != nil {
		return err
	}
	defer in.Close()
	info, err := in.Stat()
	if err != nil {
		return err
	}
	out, err := os.OpenFile(dst, os.O_CREATE|os.O_WRONLY|os.O_TRUNC, info.Mode())
	if err != nil {
		return err
	}
	if _, err := io.Copy(out, in); err != nil {
		_ = out.Close()
		return err
	}
	return out.Close()
}

func syncTreeHardlink(src, dst string) error {
	return filepath.Walk(src, func(path string, info os.FileInfo, err error) error {
		if err != nil {
			return err
		}
		rel, err := filepath.Rel(src, path)
		if err != nil {
			return err
		}
		target := filepath.Join(dst, rel)
		if info.IsDir() {
			return os.MkdirAll(target, 0o755)
		}
		return linkOrCopyFile(path, target)
	})
}

func sameFile(a, b string) bool {
	sa, err1 := os.Stat(a)
	sb, err2 := os.Stat(b)
	if err1 != nil || err2 != nil {
		return false
	}
	return os.SameFile(sa, sb)
}

// SyncAntigravityProfiles hardlinks the primary plugin tree into each profile.
func SyncAntigravityProfiles(primary, profilesDir string) (int, error) {
	profiles := discoverProfiles(profilesDir)
	synced := 0
	for _, profile := range profiles {
		dest := filepath.Join(profile, ".gemini", "config", "plugins", "ssram7a")
		if filepath.Clean(dest) == filepath.Clean(primary) {
			continue
		}
		if err := syncTreeHardlink(primary, dest); err != nil {
			return synced, fmt.Errorf("sync profile %s: %w", profile, err)
		}
		synced++
	}
	return synced, nil
}
