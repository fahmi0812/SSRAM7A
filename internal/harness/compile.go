package harness

import (
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"strings"

	"github.com/fahmi0812/SSRAM7A/internal/microdrama"
	"github.com/fahmi0812/SSRAM7A/internal/pstack"
	"github.com/fahmi0812/SSRAM7A/internal/router"
)

func microdramaGateCSV() string {
	return strings.Join(microdrama.Gates, ", ")
}

func microdramaGatesJSON() string {
	raw, err := json.Marshal(microdrama.Gates)
	if err != nil {
		return "[]"
	}
	return string(raw)
}

var Targets = []string{"muse", "antigravity", "claude", "cursor", "codex", "opencode", "gemini", "grokbot"}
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

func museEligible(skills []router.Skill) []router.Skill {
	var out []router.Skill
	for _, s := range skills {
		if s.MuseEligible {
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
	return MuseAgents()
}

// MuseAgents is the compiled Muse AGENTS.md body.
func MuseAgents() string {
	return `# SSRAM7A
One job: Run SSRAM commands via ssram, with Persistence Ultrathink.
Anti-jobs: Never stop on TODO, skip pstack, write /tmp, invent FACT, or ad-hoc UGC/Komik/Remake/Clip/Kartun renders.
Voice: ringkas, bukti, tanpa pujian.
Wake: SSRAM, /mulai, /buat, /riset, /cek, /kirim, /update, /setup, start, make, trend, render, setup.

Ultrathink: plan -> build -> critic -> verify. Stop only on DONE with evidence or BLOCKED with a concrete blocker.

Render: always ssram render --combo|--look. SQLite render_receipt required by pstack verify and ship. Never ping-pong A-B-A-B (0.22s). Each shot: prep -> action -> peak -> settle, hold >= 0.55s, dissolve 0.22-0.30s.
Preset: ssram preset list|show|suggest. Drama: ssram drama lint PRESET-01 format_mode 22-45s/60-90s.
Brain: ssram brain seed|move (avoid default pick, log move, zero AI-slop).
Setup: /setup runs ssram setup <dir> to spawn/reuse Studio+Scout sessions.

Paths: $SSRAM_DATA_DIR=~/.ssram. TMPDIR=$SSRAM_DATA_DIR/tmp. 0 B to /tmp. FFmpeg 1 thread. RSS < 235 MiB.

Commands: start /mulai, make /buat, trend /riset, check /cek, ship /kirim, update /update, render, brain, preset, drama, setup.

Step 0: 1 Picture, 2 no Picture. Menu 1-6, 1A-6C. Improve: Auto, Brutal, Panel Halus, Adem 2.0-3.5s, 3-Layer. Pre-render: script+shotlist, gas.

Studio: engines/studio. Kartun 3A-3D: workers/motion-2d. TrendRadar is Go.

## Rules
start/menu: ssram start. budgets: ssram check. Ultrathink: pstack. FFmpeg/RSS/tmp: doctor. anti-rewind: MOTION-01/02. Brain: BRAIN-01/02.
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

Extended commands: render (--combo|--look), preset (list|show|suggest), drama lint (11 gates: %s + PRESET-01; format_mode standalone 22-45s / serialized 60-90s), brain, decompile, fetch-ref, setup (ssram setup <project_dir>).

Production references: docs/playbooks/ (8 portable playbooks).

pstack roles:
%s

Always finish with verification evidence. Stop only on DONE or BLOCKED.
`, target, pack, microdramaGateCSV(), string(roles))
}

func antigravityPlugin(pack string) string {
	return fmt.Sprintf(`{
  "name": "ssram7a",
  "version": "0.3.0",
  "pack": %q,
  "skills_dir": "skills",
  "pstack": "pstack.json",
  "route": "ssram route",
  "presets": "registry/presets.json",
  "microdrama_gates": %s
}
`, pack, microdramaGatesJSON())
}

func grokbotRules(pack string) string {
	roles, _ := json.MarshalIndent(pstack.MultiModelRoles("grokbot"), "", "  ")
	return fmt.Sprintf(`# SSRAM7A Grok Bot

Full-box harness. No Muse 1600 B AGENTS.md cap and no 235 MiB starvation envelope.

Route before loading skills:

    ssram route "<task>" --pack %s --harness grokbot --top 5

Unified commands: start, make, trend, check, ship, update, render, decompile, fetch-ref, brain, drama, preset, setup.

Setup: ssram setup <project_dir> scaffolds BIBLE.md/STATE.json and reports Studio+Scout spawn/reuse.
Preset: ssram preset list|show|suggest. Render look: ssram render --combo|--look. PRESET-01 validates optional preset IDs against registry/presets.json.
Playbooks: docs/playbooks/ (8 portable production playbooks).
Grok Bots: Trend Scout, Persona Studio, Publisher, Stack Engineer, SIAB Engineer, dr eggbot. Wiring: docs/grokbot-wiring-blueprint.md.
Content pipeline: /workspace/ai-influencer/{trends,persona,queue,approved,posted}.

Microdrama: ssram drama lint <episode.json> before burning Google Vids/Omni quota. Gates: %s. OPTICS-01 single-lens vanishing point, OPTICS-02 golden ratio / rule of thirds, OPTICS-03 single key-light + catchlight, OPTICS-04 slow-in/slow-out + max 1 camera axis, MICRODRAMA-01 9:16 format_mode standalone 22-45s vs serialized 60-90s hook + studiozxz clean_en_only, MICRODRAMA-02 max 2 chars/Omni shot + >=70%% solo close-up/medium + max 6 Omni refs, MICRODRAMA-03 Instagram AI Info ai_disclosure_required, LOC-01 4-check location lock, ASSET-01 >2-shot prop lock + character-sheet hygiene, PROMPT-01 Line-1 Size+Angle+Lens + emotional subtext + anti-slop, DRAMA-04 4-part arc + music dead-stop, PRESET-01 optional preset IDs. Google Vids split: Buat gambar is text-only (no model picker, no ref upload); Klip video AI -> Bahan (Omni) accepts up to 6 refs, 9:16, 10s.

Production engines (pick explicitly; photo-motion is optional, never the forced default):
1. ai-video — multi-provider. --provider elevenlabs|google-omni|google-veo|google-flow-free|google-browser. Creative Flows, Templates, GenerateVideo, Gemini Omni Flash, Vertex Veo 3.1, Flow/Vids clip import, synced browser Flow/Vids.
2. html-motion — Gratis Lokal. HTML/CSS/GSAP/Canvas + Playwright or honest Pillow fallback -> 1-thread FFmpeg. Styles: launch, vox, kurzgesagt, fern, 3b1b.
3. motion-2d — Gratis Lokal. FK stickman, 31 expressions, onetake, hand-drawn whiteboard, ply2d.
4. photo-motion — Gratis Lokal / Ultra-Ringan. Still-pose / comic panels.

Cost classes before any paid job: Gratis Lokal | Gratis Kuota Harian/Promo | Gratis Kuota Harian/Promo (Browser) | Kredit API.
ElevenLabs Creative Studio MCP: user-Elevenlabs (Flows/Templates/Video/Image/Voice/Music/SFX) plus native GenerateImage/GenerateVideo. Google video: workers/google-video (google-omni default).

Brain: ssram brain seed|move. Anti-generic gates BRAIN-01/02. Remake audio: ssram fetch-ref, reference_audio, sync_for_platform.

Render: always ssram render --engine <ai-video|html-motion|motion-2d|photo-motion>. Fail-closed without real audio. SQLite render_receipt required. MOTION-01/02 anti-rewind. 1-thread FFmpeg. TMPDIR=$SSRAM_DATA_DIR/tmp. 0 B to /tmp.

pstack roles:
%s

Always finish with verification evidence. Stop only on DONE or BLOCKED.
`, pack, microdramaGateCSV(), string(roles))
}

func grokbotConfig(pack string) string {
	return fmt.Sprintf(`{
  "harness": "grokbot",
  "pack": %q,
  "full_box": true,
  "muse_agents_md_limit": false,
  "muse_rss_starvation": false,
  "engines": ["ai-video", "html-motion", "motion-2d", "photo-motion"],
  "default_engine": "html-motion",
  "photo_motion_forced_default": false,
  "elevenlabs_mcp": "user-Elevenlabs",
  "google_video_worker": "workers/google-video",
  "ai_video_providers": ["elevenlabs", "google-omni", "google-veo", "google-flow-free", "google-browser"],
  "native_generate": ["GenerateImage", "GenerateVideo"],
  "brain": true,
  "drama": true,
  "presets": "registry/presets.json",
  "playbooks": "docs/playbooks",
  "wiring": "docs/grokbot-wiring-blueprint.md",
  "bots": ["Trend Scout", "Persona Studio", "Publisher", "Stack Engineer", "SIAB Engineer", "dr eggbot"],
  "content_pipeline": "/workspace/ai-influencer/{trends,persona,queue,approved,posted}",
  "microdrama_gates": %s,
  "google_vids_split": {
    "buat_gambar": "text-only, no model picker, no reference-image upload",
    "omni_bahan": "Klip video AI -> Bahan (Omni)",
    "omni_max_ref_images": 6,
    "omni_aspect_ratio": "9:16",
    "omni_clip_seconds": 10
  },
  "remake_audio": ["fetch-ref", "reference_audio", "sync_for_platform", "original_3layer"],
  "credit_labels": ["Gratis Lokal", "Gratis Kuota Harian/Promo", "Gratis Kuota Harian/Promo (Browser)", "Kredit API", "Pakai Kredit ElevenLabs"]
}
`, pack, microdramaGatesJSON())
}

func antigravityRules(pack string) string {
	roles, _ := json.MarshalIndent(pstack.MultiModelRoles("antigravity"), "", "  ")
	return fmt.Sprintf(`# SSRAM7A Antigravity

Route before loading skills:

    ssram route "<task>" --pack %s --harness antigravity --top 5

Preset: ssram preset list|show|suggest. 50 entries across 5 layers: looks, cameras, lighting, transitions, combos.
Render: ssram render --combo <id> --look <id>.
Drama: ssram drama lint. 11 gates: %s. format_mode: standalone 22-45s vs serialized 60-90s. PRESET-01 validates optional preset IDs.
Brain: ssram brain seed|move.
Setup: ssram setup <project_dir> scaffolds the studio folder and reports Studio+Scout spawn/reuse.
Playbooks: docs/playbooks/ (8 portable production playbooks).

pstack roles (planner, builder, critic, verifier):
%s

Install MCP binaries on demand (never from git):

    ssram mcp install all

Always finish with verification evidence. Stop only on DONE or BLOCKED.
`, pack, microdramaGateCSV(), string(roles))
}

func mcpManifest(root string) (string, error) {
	raw, err := os.ReadFile(filepath.Join(root, "registry", "mcp_manifest.json"))
	if err != nil {
		return "", err
	}
	return string(raw), nil
}
