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

var Targets = []string{"muse", "antigravity", "claude", "cursor", "codex", "opencode", "gemini", "grokbot", "upcomputer"}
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

// UpcomputerManifest is the portable manifest written to upcomputer.json.
type UpcomputerManifest struct {
	SchemaVersion             int      `json:"schema_version"`
	Harness                   string   `json:"harness"`
	Pack                      string   `json:"pack"`
	PromptSHA256              string   `json:"prompt_sha256"`
	Workers                   []string `json:"workers"`
	Markers                   []string `json:"markers"`
	SkillCount                int      `json:"skill_count"`
	GeminiSkillsConfigPath    string   `json:"gemini_skills_config_path,omitempty"`
	ManagedSkillPaths         []string `json:"managed_skill_paths,omitempty"`
	ManagedSymlinkDirs        []string `json:"managed_symlink_dirs,omitempty"`
	ManagedSymlinkNames       []string `json:"managed_symlink_names,omitempty"`
	ManagedSymlinkTargetRoots []string `json:"managed_symlink_target_roots,omitempty"`
}

func upcomputerIncludesCreator(pack string) bool {
	return pack == "full" || pack == "creator" || pack == "3d" || pack == "trend"
}

func upcomputerIncludesDev(pack string) bool {
	return pack == "full" || pack == "dev"
}

func upcomputerWorkers(pack string) []string {
	var workers []string
	if upcomputerIncludesCreator(pack) {
		workers = append(workers, "ssram-planner", "ssram-builder", "ssram-critic", "ssram-render")
	}
	if upcomputerIncludesDev(pack) {
		workers = append(workers, "lumi-thinking", "lumi-search", "lumi-builder", "lumi-reviewer")
	}
	return workers
}

func upcomputerMarkers(pack string) []string {
	var markers []string
	if upcomputerIncludesCreator(pack) {
		markers = append(markers, "SSRAM7A_UPCOMPUTER")
	}
	if upcomputerIncludesDev(pack) {
		markers = append(markers, "LUMITOME_UPCOMPUTER")
	}
	return markers
}

func upcomputerRules(pack string) string {
	return fmt.Sprintf(`# SSRAM7A Up.computer Harness (pack=%s)

Route skills on demand before loading SKILL.md files:

    ssram route "<task>" --pack %s --harness upcomputer --top 5

Core commands: ssram start (/mulai), ssram make (/buat), ssram trend (/riset), ssram check (/cek), ssram ship (/kirim), ssram update (/update), ssram render, ssram brain, ssram preset, ssram drama lint, ssram setup, ssram comic build.

Strict Opt-In Guard:
- SSRAM creator workers (ssram-*) only activate on explicit SSRAM triggers (/mulai, /buat, /riset, /cek, /kirim, ssram, modes 1A-6C) and ssram-* tags.
- Lumitome coding workers (lumi-*) only activate on delegated coding tasks carrying lumi-* tags.
- Normal chat coding stays untouched unless explicitly delegated.

Apply or re-sync Up.computer workers and shared instructions using setup-prompt.md in this directory.
`, pack, pack)
}

func upcomputerConfig(pack, promptSHA string, skillCount int, geminiSkillsPath string, managedPaths, symlinkDirs, symlinkNames, symlinkTargetRoots []string) string {
	m := UpcomputerManifest{
		SchemaVersion:             1,
		Harness:                   "upcomputer",
		Pack:                      pack,
		PromptSHA256:              promptSHA,
		Workers:                   upcomputerWorkers(pack),
		Markers:                   upcomputerMarkers(pack),
		SkillCount:                skillCount,
		GeminiSkillsConfigPath:    geminiSkillsPath,
		ManagedSkillPaths:         managedPaths,
		ManagedSymlinkDirs:        symlinkDirs,
		ManagedSymlinkNames:       symlinkNames,
		ManagedSymlinkTargetRoots: symlinkTargetRoots,
	}
	raw, _ := json.MarshalIndent(m, "", "  ")
	return string(raw) + "\n"
}

func upcomputerSSRAMSkill(pack string) string {
	return fmt.Sprintf(`---
name: ssram
description: "SSRAM7A creator studio entrypoint for Up.computer (Step 0, modes 1A-6C, on-demand ssram route, and ssram-* workers)."
---

# SSRAM7A Creator Studio (Up.computer)

Use this skill when the user invokes $ssram or requests SSRAM7A creator workflows (UGC, Komik, Kartun 3A-3D, Remake, Clip, Trend 6A-6C).

1. Route skills on demand before reading SKILL.md files:
   `+"`"+`ssram route "<task>" --pack %s --harness upcomputer --top 5`+"`"+`
2. Follow Step 0 (Picture / No-Picture) and Menu 1A-6C. Keep at most 1 active `+"`"+`To Do`+"`"+` task per project (put downstream stages in `+"`"+`Queued`+"`"+`).
3. Delegate to the global `+"`"+`ssram-*`+"`"+` workers:
   - `+"`"+`ssram-planner`+"`"+` (`+"`"+`To Do`+"`"+` + `+"`"+`ssram-plan`+"`"+`)
   - `+"`"+`ssram-builder`+"`"+` (`+"`"+`To Do`+"`"+` + `+"`"+`ssram-build`+"`"+`)
   - `+"`"+`ssram-critic`+"`"+` (`+"`"+`In Review`+"`"+` + `+"`"+`ssram-critic`+"`"+`)
   - `+"`"+`ssram-render`+"`"+` (`+"`"+`To Do`+"`"+` + `+"`"+`ssram-render`+"`"+`, ONLY after explicit "gas")
4. Hard gates: always create `+"`"+`ssram-render`+"`"+`, paid, or publish tasks in `+"`"+`Idea`+"`"+` (never `+"`"+`To Do`+"`"+`); stop at `+"`"+`Needs You`+"`"+` before render ("gas") and before posting ("post"/"kirim"); declare cost class and AI label.
`, pack)
}

func upcomputerLumitomeSkill() string {
	return `---
name: lumitome
description: "Lumitome coding team entrypoint for Up.computer threads (delegates to global lumi-* workers; in Antigravity IDE use lumitome-low..ultra)."
---

# Lumitome Coding Team (Up.computer)

> Scope note: For Up.computer threads; in Antigravity IDE use ` + "`lumitome-low`" + `..` + "`lumitome-ultra`" + `.

Use this skill when the user invokes $lumitome to run structured multi-step coding, research, implementation, and review via the 4 global Up.computer ` + "`lumi-*`" + ` workers:

1. ` + "`lumi-thinking`" + ` (` + "`To Do`" + ` + ` + "`lumi-plan`" + `): architecture, spec, acceptance criteria.
2. ` + "`lumi-search`" + ` (` + "`To Do`" + ` + ` + "`lumi-search`" + `): read-only codebase/docs/web research with exact file+line citations.
3. ` + "`lumi-builder`" + ` (` + "`To Do`" + ` + ` + "`lumi-build`" + `): implement code, run real tests/builds, attach ` + "`FACT`" + ` evidence, hand off to ` + "`In Review`" + ` + ` + "`lumi-review`" + `.
4. ` + "`lumi-reviewer`" + ` (` + "`In Review`" + ` + ` + "`lumi-review`" + `): inspect ` + "`git diff`" + `, standards, spec, and ` + "`FACT`" + ` proof; fail -> ` + "`To Do`" + ` + ` + "`lumi-build`" + `, pass -> ` + "`To Verify`" + `.

Rules:
- Keep at most 1 active ` + "`To Do`" + ` coding task per project (put downstream tasks in ` + "`Queued`" + `).
- Keep destructive, push, or deploy tasks in ` + "`Idea`" + ` until explicitly approved.
- Change worker models directly in Up.computer's **Workers** UI (no preset switcher required).
`
}

func upcomputerSetupPrompt(pack, promptSHA string) string {
	hasCreator := upcomputerIncludesCreator(pack)
	hasDev := upcomputerIncludesDev(pack)

	var b strings.Builder
	fmt.Fprintf(&b, "# SSRAM7A Up.computer Setup Prompt (pack=%s, sha256=%s)\n\n", pack, promptSHA)
	b.WriteString("Paste this prompt into an Up.computer chat thread (recommended provider: Antigravity) to install or re-sync SSRAM7A idempotently.\n\n")
	b.WriteString("```text\n")
	fmt.Fprintf(&b, "SYNC SSRAM7A TO UP.COMPUTER ORCHESTRATOR (PORTABLE, IDEMPOTENT, PACK=%s, SHA256=%s)\n\n", pack, promptSHA)
	b.WriteString("You are setting up or syncing my SSRAM7A system inside Up.computer.\n")
	b.WriteString("Do NOT create a bot (bots are scoped to one project). Create/update global workers (`projectId: null`, \"All projects\").\n")
	b.WriteString("Do NOT start any production, render, trend collection, posting, git commit/push, rebuild, or file deletion during this setup.\n\n")

	b.WriteString("PHASE 1: DISCOVERY & DRIFT CHECK (READ BEFORE ANY WRITE)\n")
	b.WriteString("1. Call `task_context(include: [\"agentCreation\", \"providers\", \"projects\"])` to inspect live enabled providers, exact model slugs, and active task statuses (`To Do`, `Idea`, `Queued`, `In Review`, `Needs You`, `Blocked`, `To Verify`, `Done`). NEVER invent providers or unverified model slugs.\n")
	b.WriteString("2. Call `agent_search` to list existing global workers (for idempotent upsert by exact `name`: 1 match -> `agent_update`, 0 matches -> `agent_create`, >1 duplicates -> HALT & report).\n")
	b.WriteString("3. Call `instructions_get()` (global) to read current text and `revision` for `allChats`, `taskCreation`, `agentCreation`, `taskExecution`.\n")
	fmt.Fprintf(&b, "   - Drift check: if existing marker blocks already contain `sha256=%s` AND all target workers already exist with matching config, report \"ALREADY UP TO DATE\" and skip redundant writes.\n", promptSHA)
	b.WriteString("4. Verify the `ssram` CLI on PATH (`ssram check` and `ssram --help`). Because `ssram` auto-resolves its repo root from `$SSRAM_DATA_DIR/root`, use bare `ssram` in commands without hardcoding laptop paths.\n")
	b.WriteString("5. Linux note only: if running on Linux and assigning Grok Build (`cursor`), use `runtimeMode: \"full-access\"` unless `/etc/apparmor.d/t3-cursor-sandbox` is present.\n\n")

	b.WriteString("PHASE 2: UPSERT GLOBAL WORKERS (`projectId: null`, `enabled: true`, `startRunStatuses: []`, `skills: []`)\n")
	b.WriteString("NEVER copy catalog skills into workers; route skills on demand with `ssram route \"<task>\" --pack full --harness upcomputer --top 5`.\n\n")

	if hasCreator {
		b.WriteString("--- CREATOR TEAM (`ssram-*`, strictly opt-in for SSRAM creator work) ---\n")
		b.WriteString("1. `ssram-planner` | `startStatuses: [\"To Do\"]` | `startTags: [\"ssram-plan\"]` | `interactionMode: \"plan\"` | `runtimeMode: \"auto-accept-edits\"` | Strongest reasoning model (prefer Antigravity).\n")
		b.WriteString("   Role: Step 0 (Picture/No-Picture), Menu 1A-6C (including 6A-6C trends with `observed_on` freshness + direct viral links), `ssram route --pack full --harness upcomputer --top 5`, `ssram preset`, Improve Presets defaults, script + shotlist + per-stage ownership (`runs/<run-id>/<stage>/`). Max 1 active `To Do` task per project (downstream in `Queued`). HARD GATE: create `ssram-render`, paid, or publish tasks in `Idea` (NEVER `To Do`); stop at `Needs You` before render waiting for explicit \"gas\".\n")
		b.WriteString("2. `ssram-builder` | `startStatuses: [\"To Do\"]` | `startTags: [\"ssram-build\"]` | `interactionMode: \"default\"` | `runtimeMode: \"full-access\"` | Fast capable build model (prefer Grok Build first-party or Antigravity/Claude/Codex).\n")
		b.WriteString("   Role: Build scripts, shotlists, production packs, captions, covers, `ssram comic build`, Kartun 3A-3D (`workers/motion-2d/`, `ssram motion lint`), `ssram brain seed|move`, `ssram preset`. Never run paid generation or final `ssram render` without \"gas\". Hand off to `In Review` + `ssram-critic`.\n")
		b.WriteString("3. `ssram-critic` | `startStatuses: [\"In Review\"]` | `startTags: [\"ssram-critic\"]` | `interactionMode: \"default\"` | `runtimeMode: \"full-access\"` | Fast cost-efficient review model.\n")
		b.WriteString("   Role: Check output vs routed `SKILL.md`, AI-slop, hook, pacing, captions, AI label, `ssram drama lint` / `ssram motion lint`, verify 2-3 facts against source files (checked vs unchecked, never invent FACT). Fail -> `To Do` + `ssram-build`; Pass -> `Needs You` with script + shotlist + cost class waiting for \"gas\".\n")
		b.WriteString("4. `ssram-render` | `startStatuses: [\"To Do\"]` | `startTags: [\"ssram-render\"]` | `interactionMode: \"default\"` | `runtimeMode: \"approval-required\"` (Supervised) | Reliable deterministic execution model.\n")
		b.WriteString("   Role: Step 1 hard gate: require explicit \"gas\" + declared cost class; if absent, immediately set `Needs You` and exit. Always render via `ssram render` (SQLite `render_receipt` with `video_qa_ok` & `anti_rewind_ok`; pose `prep -> action -> peak -> settle`, hold >= 0.55s, dissolve 0.22-0.30s; `TMPDIR=\"$SSRAM_DATA_DIR/tmp\"`, 0 B `/tmp`, FFmpeg 1 thread). AI label required; draft-only until explicit \"post\"/\"kirim\" at `Needs You`.\n\n")
	}

	if hasDev {
		b.WriteString("--- CODING TEAM (`lumi-*`, strictly for coding/dev/UI — separate from `ssram-*`) ---\n")
		b.WriteString("1. `lumi-thinking` | `startStatuses: [\"To Do\"]` | `startTags: [\"lumi-plan\"]` | `interactionMode: \"plan\"` | `runtimeMode: \"auto-accept-edits\"` | Strong reasoning model from live catalog. Spec, architecture, acceptance criteria, max 1 active `To Do` coding task/project.\n")
		b.WriteString("2. `lumi-search` | `startStatuses: [\"To Do\"]` | `startTags: [\"lumi-search\"]` | `interactionMode: \"default\"` | `runtimeMode: \"auto-accept-edits\"` | Fast search/exploration model from live catalog. Read-only codebase/docs/web research with exact file+line citations.\n")
		b.WriteString("3. `lumi-builder` | `startStatuses: [\"To Do\"]` | `startTags: [\"lumi-build\"]` | `interactionMode: \"default\"` | `runtimeMode: \"full-access\"` | Fast capable build/coding model from live catalog. Implement code + run real tests/build + attach `FACT` evidence -> hand off to `In Review` + `lumi-review`.\n")
		b.WriteString("4. `lumi-reviewer` | `startStatuses: [\"In Review\"]` | `startTags: [\"lumi-review\"]` | `interactionMode: \"default\"` | `runtimeMode: \"full-access\"` | Strong review model from live catalog. Inspect `git diff`, standards, spec, verify `FACT` proof; fail -> `To Do` + `lumi-build`, pass -> `To Verify`.\n\n")
	}

	b.WriteString("PHASE 3: ADDITIVE, IDEMPOTENT UPDATE OF `Settings -> Instructions`\n")
	b.WriteString("Use `instructions_update` with `expectedRevision` from `instructions_get()`. NEVER delete unrelated user instructions; leave `automationCreation` untouched. Preserve other team markers if not included in this pack.\n")

	if hasCreator {
		fmt.Fprintf(&b, "- Wrap SSRAM7A blocks in: `<!-- SSRAM7A_UPCOMPUTER_BEGIN v1 sha256=%s -->` ... `<!-- SSRAM7A_UPCOMPUTER_END -->` (replace any existing `SSRAM7A_UPCOMPUTER_BEGIN` block, with or without `sha256=`).\n", promptSHA)
		b.WriteString("  * `allChats` (<=5 lines, STRICT OPT-IN): SSRAM7A applies ONLY on explicit triggers (`/mulai`, `/buat`, `/riset`, `/cek`, `/kirim`, `ssram`, modes `1A-6C`) or inside the SSRAM7A repo; IGNORE completely during normal coding. When triggered: use `ssram route \"<task>\" --pack full --harness upcomputer --top 5`, never render without \"gas\", never post without \"post\"/\"kirim\", state cost class + AI label.\n")
		b.WriteString("  * `taskCreation`: For SSRAM tasks only, use `ssram-*` tags, max 1 active `To Do` per project (rest `Queued`), always create `ssram-render`/paid/publish tasks in `Idea`.\n")
		b.WriteString("  * `agentCreation`: Future `ssram-*` workers use `projectId: null`, `skills: []`, `startRunStatuses: []`, live verified models.\n")
		b.WriteString("  * `taskExecution` (1-line guard): If task has an `ssram-*` tag, follow its SSRAM worker contract; ignore for non-SSRAM tasks.\n")
	}

	if hasDev {
		fmt.Fprintf(&b, "- Wrap Lumitome blocks in: `<!-- LUMITOME_UPCOMPUTER_BEGIN v1 sha256=%s -->` ... `<!-- LUMITOME_UPCOMPUTER_END -->` (replace any existing `LUMITOME_UPCOMPUTER_BEGIN` block, with or without `sha256=`).\n", promptSHA)
		b.WriteString("  * `allChats` (1 line): Normal coding: answer directly in chat; delegate to `lumi-*` workers (`lumi-plan`, `lumi-search`, `lumi-build`, `lumi-review`) only when asked for background/multi-step coding or `lumi`/`lumitome`.\n")
		b.WriteString("  * `taskCreation` (1 line): For delegated coding tasks, use `lumi-plan`, `lumi-search`, `lumi-build`, `lumi-review` tags, max 1 active `To Do`/project, keep destructive/push/deploy tasks in `Idea`.\n")
		b.WriteString("  * `agentCreation`: REMOVE any existing `<!-- LUMITOME_UPCOMPUTER_BEGIN ... -->` ... `<!-- LUMITOME_UPCOMPUTER_END -->` block (including legacy `v1` without `sha256=` and any legacy mode-tier config). Do NOT write a new `LUMITOME_UPCOMPUTER` block to `agentCreation`; preserve `SSRAM7A_UPCOMPUTER` and all unrelated instructions.\n")
		b.WriteString("  * `taskExecution`: REMOVE any existing `<!-- LUMITOME_UPCOMPUTER_BEGIN ... -->` ... `<!-- LUMITOME_UPCOMPUTER_END -->` block (worker contracts live inside the 4 `lumi-*` workers). Preserve `SSRAM7A_UPCOMPUTER` and all unrelated instructions.\n")
	}

	b.WriteString("\nPHASE 4: READ-BACK VERIFICATION\n")
	if hasDev {
		b.WriteString("Call `agent_search` and `instructions_get()` and report: Worker Table, Instructions Table (confirm `sha256` markers on updated slots and confirm `agentCreation` & `taskExecution` have NO `LUMITOME_UPCOMPUTER` block), `ssram check` result, and any unresolved blockers.\n")
	} else {
		b.WriteString("Call `agent_search` and `instructions_get()` and report: Worker Table, Instructions Table (with `sha256` marker confirmation), `ssram check` result, and any unresolved blockers.\n")
	}
	b.WriteString("```\n")
	return b.String()
}
