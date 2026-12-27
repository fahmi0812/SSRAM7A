package harness

import (
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"strings"

	"github.com/fahmi0812/SSRAM7A/internal/pstack"
	"github.com/fahmi0812/SSRAM7A/internal/router"
)

var Targets = []string{"muse", "antigravity", "claude", "cursor", "codex", "opencode", "gemini"}
var Packs = []string{"creator", "dev", "3d", "trend", "full"}

func ValidTarget(t string) bool {
	if t == "all" {
		return true
	}
	for _, x := range Targets {
		if x == t {
			return true
		}
	}
	return false
}

func ValidPack(p string) bool {
	for _, x := range Packs {
		if x == p {
			return true
		}
	}
	return false
}

func packList(pack string) []string {
	if pack == "full" {
		return []string{"creator", "dev", "3d", "trend"}
	}
	return []string{pack}
}

func loadCatalog(root string) (*router.Catalog, error) {
	return router.LoadCatalog(router.DefaultCatalogPath(root))
}

func skillsForPack(cat *router.Catalog, pack string) []router.Skill {
	want := map[string]struct{}{}
	for _, p := range packList(pack) {
		want[p] = struct{}{}
	}
	var out []router.Skill
	for _, s := range cat.Skills {
		if _, ok := want[s.Pack]; ok {
			out = append(out, s)
		}
	}
	return out
}

func readSkill(root string, s router.Skill) (string, error) {
	p := s.Path
	if !filepath.IsAbs(p) {
		p = filepath.Join(root, p)
	}
	raw, err := os.ReadFile(p)
	return string(raw), err
}

func museAgents() string {
	return `# SSRAM7A
One job: Run the 6 SSRAM commands through ssram, with Persistence Ultrathink.
Anti-jobs: Never stop on TODO, skip pstack phases, write /tmp, or invent FACT.
Voice: ringkas, bukti, tanpa pujian.
Wake: SSRAM, /mulai, /buat, /riset, /cek, /kirim, /update, start, make, trend.

Always ultrathink. Phases: plan -> build -> critic -> verify. Stop only on DONE with evidence or BLOCKED with a concrete blocker.

Paths: data $SSRAM_DATA_DIR default ~/.ssram. TMPDIR=$SSRAM_DATA_DIR/tmp. 0 B to /tmp. FFmpeg 1 thread. Render RSS < 235 MiB.

Commands: start /mulai, make /buat, trend /riset, check /cek, ship /kirim, update /update.

Step 0: 1 Setup with Picture, 2 Setup no Picture. Then menu 1-6 and sub-modes 1A-6C. Improve defaults: Auto, Brutal, Panel Halus, Adem 2.0-3.5s, 3-Layer. Pre-render: show script+shotlist, approve with gas.

Studio engine: engines/studio. Kartun is Phase 5 scaffold. TrendRadar is Phase 4.

## Rule table
| Rule | Enforced by |
| 6 commands, Step 0, menu | ssram start |
| Muse byte budgets | ssram check |
| Ultrathink fail-closed | ssram pstack |
| 1-thread FFmpeg, RSS, /tmp | doctor |
`
}

func museIdentity() string {
	return `Name: SSRAM7A
One job: Produce creator output through the 6 unified SSRAM commands.
Anti-jobs: Never skip Ultrathink phases, write /tmp, or post without A5.
Voice: ringkas, otonom, berbasis bukti.
Wake: /mulai, /buat, /riset, /cek, /kirim, /update. Stay quiet on unrelated chat.
`
}

func museAutonomy() string {
	return "mode: gated\nultrathink: required\nffmpeg_threads: 1\nrender_rss_mib: 235\ntmp: $SSRAM_DATA_DIR/tmp\n"
}

func compactSkill(id, name, desc, body string) string {
	return fmt.Sprintf("---\nname: %s\ndescription: %s\n---\n\n%s\n", name, desc, body)
}

func museSkillBody(s router.Skill) string {
	return compactSkill(s.ID, s.Title, s.Description,
		fmt.Sprintf("# %s\n\nUse `ssram route` then `ssram %s`. Persistence Ultrathink: plan -> build -> critic -> verify.\nPack: %s.\n", s.Title, commandForSkill(s), s.Pack))
}

func commandForSkill(s router.Skill) string {
	id := strings.ToLower(s.ID + " " + s.Title + " " + strings.Join(s.Tags, " "))
	switch {
	case strings.Contains(id, "trend") || strings.Contains(id, "riset"):
		return "trend"
	case strings.Contains(id, "check") || strings.Contains(id, "doctor"):
		return "check"
	case strings.Contains(id, "ship") || strings.Contains(id, "kirim"):
		return "ship"
	case strings.Contains(id, "update"):
		return "update"
	case strings.Contains(id, "start") || strings.Contains(id, "mulai"):
		return "start"
	default:
		return "make"
	}
}

func shrinkMuseSkills(root string, skills []router.Skill) []struct {
	ID   string
	Body string
} {
	budget := DefaultMuseBudget()
	var out []struct {
		ID   string
		Body string
	}
	fm := 0
	for _, s := range skills {
		body, err := readSkill(root, s)
		if err != nil || len(body) >= budget.SkillMDMax {
			body = museSkillBody(s)
		}
		n, err := frontmatterBytes(body)
		if err != nil {
			body = museSkillBody(s)
			n, _ = frontmatterBytes(body)
		}
		if fm+n >= budget.FrontmatterMax {
			body = museSkillBody(s)
			n, _ = frontmatterBytes(body)
			if fm+n >= budget.FrontmatterMax {
				continue
			}
		}
		if len(body) >= budget.SkillMDMax {
			continue
		}
		fm += n
		out = append(out, struct {
			ID   string
			Body string
		}{ID: s.ID, Body: body})
	}
	return out
}

func universalRules(target, pack string) string {
	roles, _ := json.MarshalIndent(pstack.MultiModelRoles(target), "", "  ")
	return fmt.Sprintf(`# SSRAM7A (%s)

Use the single binary ssram. Route skills before loading context:

    ssram route "<task>" --pack %s --top 5

Unified commands: start, make, trend, check, ship, update.
Aliases: /mulai /buat /riset /cek /kirim /update.

pstack roles:
%s

Always finish with verification evidence. Stop only on DONE or BLOCKED.
`, target, pack, string(roles))
}

func antigravityPlugin(pack string) string {
	return fmt.Sprintf(`{
  "name": "ssram7a",
  "version": "0.1.0",
  "pack": %q,
  "skills_dir": "skills",
  "pstack": "pstack.json"
}
`, pack)
}

func mcpManifest() string {
	return `{
  "mcpServers": {
    "codebase-memory-mcp": {
      "download": {
        "version": "v0.13.0",
        "note": "Download on demand. Zero binaries committed to git.",
        "assets": {
          "linux-amd64": {
            "url": "https://github.com/DeusData/codebase-memory-mcp/releases/download/v0.13.0/codebase-memory-mcp-linux-amd64-portable.tar.gz",
            "sha256": "1d5faa15a19db9237fc5ccba5820f9c8c097b9e5001e28e99df7af98614c7681"
          }
        }
      }
    },
    "rust-blender-mcp": {
      "download": {
        "version": "v0.5.7",
        "note": "Download on demand. Zero binaries committed to git.",
        "assets": {
          "linux-amd64": {
            "url": "https://github.com/EL4CTEO/rust-blender-mcp/releases/download/v0.5.7/rust-blender-mcp-x86_64-unknown-linux-gnu.tar.gz",
            "sha256": "ebb4554c7456b129c81c8772a5b4de3385120cf18be14c3be8211c6eea8e5cc9"
          }
        }
      }
    }
  }
}
`
}
