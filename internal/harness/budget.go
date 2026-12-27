package harness

import (
	"fmt"
	"os"
	"path/filepath"
	"strings"
)

// MuseBudget is the strict Muse byte/runtime envelope.
type MuseBudget struct {
	AgentsMDMax       int
	IdentityMDMax     int
	CombinedConfigMax int
	SkillMDMax        int
	FrontmatterMax    int
	AssetsMax         int
}

func DefaultMuseBudget() MuseBudget {
	return MuseBudget{
		AgentsMDMax:       1600,
		IdentityMDMax:     450,
		CombinedConfigMax: 4096,
		SkillMDMax:        6144,
		FrontmatterMax:    4800,
		AssetsMax:         450 * 1024,
	}
}

// BudgetReport is the result of Muse validation.
type BudgetReport struct {
	OK               bool     `json:"ok"`
	AgentsBytes      int      `json:"agents_bytes"`
	IdentityBytes    int      `json:"identity_bytes"`
	CombinedBytes    int      `json:"combined_bytes"`
	FrontmatterBytes int      `json:"frontmatter_bytes"`
	AssetsBytes      int      `json:"assets_bytes"`
	SkillCount       int      `json:"skill_count"`
	Issues           []string `json:"issues"`
}

func fileSize(path string) int {
	st, err := os.Stat(path)
	if err != nil {
		return 0
	}
	return int(st.Size())
}

func frontmatterBytes(raw string) (int, error) {
	if !strings.HasPrefix(raw, "---") {
		return 0, fmt.Errorf("missing YAML frontmatter")
	}
	parts := strings.SplitN(raw, "---", 3)
	if len(parts) < 3 {
		return 0, fmt.Errorf("truncated YAML frontmatter")
	}
	return len([]byte(parts[1])), nil
}

// SourceBudget measures compiled AGENTS.md and muse-eligible skill frontmatter from the repo.
func SourceBudget(root string) BudgetReport {
	rep := BudgetReport{OK: true}
	rep.AgentsBytes = len([]byte(MuseAgents()))
	cat, err := loadCatalog(root)
	if err != nil {
		rep.OK = false
		rep.Issues = append(rep.Issues, err.Error())
		return rep
	}
	for _, s := range cat.Skills {
		if !s.MuseEligible {
			continue
		}
		body, err := readSkill(root, s)
		if err != nil {
			rep.OK = false
			rep.Issues = append(rep.Issues, err.Error())
			continue
		}
		n, err := frontmatterBytes(body)
		if err != nil {
			rep.OK = false
			rep.Issues = append(rep.Issues, s.ID+": "+err.Error())
			continue
		}
		rep.SkillCount++
		rep.FrontmatterBytes += n
	}
	if rep.AgentsBytes > 1550 {
		rep.OK = false
		rep.Issues = append(rep.Issues, fmt.Sprintf("AGENTS.md is %d B (limit 1550 B)", rep.AgentsBytes))
	}
	return rep
}

// ValidateMuseDir enforces Muse budgets on an install directory.
func ValidateMuseDir(dir string) BudgetReport {
	b := DefaultMuseBudget()
	rep := BudgetReport{OK: true}
	agents := filepath.Join(dir, "AGENTS.md")
	ident := filepath.Join(dir, "IDENTITY.md")
	auto := filepath.Join(dir, "autonomy.yaml")
	rep.AgentsBytes = fileSize(agents)
	rep.IdentityBytes = fileSize(ident)
	rep.CombinedBytes = rep.AgentsBytes + rep.IdentityBytes + fileSize(auto)
	if rep.AgentsBytes == 0 {
		rep.Issues = append(rep.Issues, "AGENTS.md missing")
	} else if rep.AgentsBytes > b.AgentsMDMax {
		rep.Issues = append(rep.Issues, fmt.Sprintf("AGENTS.md is %d B (limit %d B)", rep.AgentsBytes, b.AgentsMDMax))
	}
	if rep.IdentityBytes == 0 {
		rep.Issues = append(rep.Issues, "IDENTITY.md missing")
	} else if rep.IdentityBytes > b.IdentityMDMax {
		rep.Issues = append(rep.Issues, fmt.Sprintf("IDENTITY.md is %d B (limit %d B)", rep.IdentityBytes, b.IdentityMDMax))
	}
	if rep.CombinedBytes >= b.CombinedConfigMax {
		rep.Issues = append(rep.Issues, fmt.Sprintf("combined config is %d B (limit < %d B)", rep.CombinedBytes, b.CombinedConfigMax))
	}
	skillsDir := filepath.Join(dir, "custom-skills")
	entries, _ := os.ReadDir(skillsDir)
	for _, e := range entries {
		if !e.IsDir() {
			continue
		}
		p := filepath.Join(skillsDir, e.Name(), "SKILL.md")
		raw, err := os.ReadFile(p)
		if err != nil {
			continue
		}
		rep.SkillCount++
		if len(raw) >= b.SkillMDMax {
			rep.Issues = append(rep.Issues, fmt.Sprintf("%s is %d B (limit %d B)", e.Name(), len(raw), b.SkillMDMax))
		}
		fm, err := frontmatterBytes(string(raw))
		if err != nil {
			rep.Issues = append(rep.Issues, e.Name()+": "+err.Error())
			continue
		}
		rep.FrontmatterBytes += fm
		fmText := strings.SplitN(string(raw), "---", 3)[1]
		if !strings.Contains(fmText, "name:") || !strings.Contains(fmText, "description:") {
			rep.Issues = append(rep.Issues, e.Name()+" frontmatter missing name or description")
		}
	}
	if rep.FrontmatterBytes >= b.FrontmatterMax {
		rep.Issues = append(rep.Issues, fmt.Sprintf("aggregate skill frontmatter is %d B (limit %d B)", rep.FrontmatterBytes, b.FrontmatterMax))
	}
	assets := filepath.Join(dir, "assets")
	_ = filepath.Walk(assets, func(path string, info os.FileInfo, err error) error {
		if err != nil || info == nil || info.IsDir() {
			return nil
		}
		rep.AssetsBytes += int(info.Size())
		return nil
	})
	if rep.AssetsBytes >= b.AssetsMax {
		rep.Issues = append(rep.Issues, fmt.Sprintf("assets/ is %d B (limit %d B)", rep.AssetsBytes, b.AssetsMax))
	}
	if len(rep.Issues) > 0 {
		rep.OK = false
	}
	return rep
}
