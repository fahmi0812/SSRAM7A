package guard

import (
	"encoding/json"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"strings"

	"github.com/fahmi0812/SSRAM7A/internal/router"
)

const skillMaxBytes = 24000
const museSkillMaxBytes = 6144

// CatalogReport is the result of catalog integrity checks.
type CatalogReport struct {
	OK         bool           `json:"ok"`
	SkillCount int            `json:"skill_count"`
	PackCounts map[string]int `json:"pack_counts"`
	Issues     []string       `json:"issues"`
}

func isExecutableMagic(head []byte) bool {
	if len(head) >= 4 && head[0] == 0x7f && head[1] == 'E' && head[2] == 'L' && head[3] == 'F' {
		return true
	}
	if len(head) >= 2 && head[0] == 'M' && head[1] == 'Z' {
		return true
	}
	if len(head) >= 4 {
		be := uint32(head[0])<<24 | uint32(head[1])<<16 | uint32(head[2])<<8 | uint32(head[3])
		switch be {
		case 0xFEEDFACE, 0xFEEDFACF, 0xCEFAEDFE, 0xCFFAEDFE, 0xCAFEBABE, 0xBEBAFECA:
			return true
		}
	}
	return false
}

func trackedFiles(root string) ([]string, error) {
	cmd := exec.Command("git", "ls-files", "-z")
	cmd.Dir = root
	out, err := cmd.Output()
	if err == nil {
		var files []string
		for _, p := range strings.Split(string(out), "\x00") {
			if p != "" {
				files = append(files, p)
			}
		}
		if len(files) > 0 {
			return files, nil
		}
	}
	var files []string
	err = filepath.Walk(root, func(path string, info os.FileInfo, walkErr error) error {
		if walkErr != nil {
			return walkErr
		}
		if info.IsDir() {
			base := info.Name()
			if base == ".git" || base == "node_modules" || base == "__pycache__" {
				return filepath.SkipDir
			}
			return nil
		}
		rel, err := filepath.Rel(root, path)
		if err != nil {
			return err
		}
		files = append(files, rel)
		return nil
	})
	return files, err
}

// FindCommittedBinaries returns tracked files that look like ELF/Mach-O/PE executables.
func FindCommittedBinaries(root string) ([]string, error) {
	files, err := trackedFiles(root)
	if err != nil {
		return nil, err
	}
	var hits []string
	for _, rel := range files {
		p := filepath.Join(root, rel)
		f, err := os.Open(p)
		if err != nil {
			continue
		}
		head := make([]byte, 8)
		n, _ := f.Read(head)
		_ = f.Close()
		if isExecutableMagic(head[:n]) {
			hits = append(hits, rel)
		}
	}
	return hits, nil
}

// CheckCatalog validates unique IDs, existing paths, and size budgets.
func CheckCatalog(root string) CatalogReport {
	rep := CatalogReport{OK: true, PackCounts: map[string]int{}}
	cat, err := router.LoadCatalog(router.DefaultCatalogPath(root))
	if err != nil {
		rep.OK = false
		rep.Issues = append(rep.Issues, err.Error())
		return rep
	}
	seen := map[string]string{}
	rep.SkillCount = len(cat.Skills)
	for _, s := range cat.Skills {
		if s.ID == "" {
			rep.Issues = append(rep.Issues, "skill missing id")
			continue
		}
		if prev, ok := seen[s.ID]; ok {
			rep.Issues = append(rep.Issues, fmt.Sprintf("duplicate id %s (%s and %s)", s.ID, prev, s.Path))
		}
		seen[s.ID] = s.Path
		rep.PackCounts[s.Pack]++
		p := s.Path
		if !filepath.IsAbs(p) {
			p = filepath.Join(root, p)
		}
		raw, err := os.ReadFile(p)
		if err != nil {
			rep.Issues = append(rep.Issues, fmt.Sprintf("missing path %s: %v", s.Path, err))
			continue
		}
		if len(raw) > skillMaxBytes {
			rep.Issues = append(rep.Issues, fmt.Sprintf("%s is %d B (limit %d B)", s.ID, len(raw), skillMaxBytes))
		}
		if s.Pack == "creator" && s.MuseEligible && len(raw) >= museSkillMaxBytes {
			rep.Issues = append(rep.Issues, fmt.Sprintf("muse skill %s is %d B (limit %d B)", s.ID, len(raw), museSkillMaxBytes))
		}
		if s.Bytes != 0 && s.Bytes != len(raw) {
			rep.Issues = append(rep.Issues, fmt.Sprintf("%s catalog bytes %d != file %d", s.ID, s.Bytes, len(raw)))
		}
	}
	if len(rep.Issues) > 0 {
		rep.OK = false
	}
	return rep
}

// CheckNoBinaries fails if any tracked executable is present.
func CheckNoBinaries(root string) error {
	hits, err := FindCommittedBinaries(root)
	if err != nil {
		return err
	}
	if len(hits) > 0 {
		return fmt.Errorf("committed binaries: %s", strings.Join(hits, ", "))
	}
	return nil
}

// ReportJSON is a helper for CLI output.
func ReportJSON(v any) string {
	raw, _ := json.MarshalIndent(v, "", "  ")
	return string(raw)
}
