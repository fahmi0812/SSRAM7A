# SSRAM7A

Unified multi-harness creator, trend, and agentic studio. Phase 4 ships the 2D / 2.5D Animation Studio (`workers/motion-2d/`) and wires Menu `3A–3D` (`/buat kartun`) end-to-end.

Targets: Muse, Antigravity, Claude Code, Cursor, Codex, OpenCode, Gemini CLI, Grok Bot, Up.computer.

## Install / update

```bash
git clone https://github.com/fahmi0812/SSRAM7A.git
cd SSRAM7A
CGO_ENABLED=0 go build -o "$HOME/.local/bin/ssram" ./cmd/ssram
ssram install --target muse --pack creator
ssram check
```

Update later with the same tree:

```bash
ssram update
```

`ssram update` runs `git pull --ff-only`, rebuilds `$SSRAM_DATA_DIR/bin/ssram` (default `~/.ssram/bin/ssram`), and refreshes the trend brain. If `$HOME/.local/bin/ssram` already exists, that README install path is updated too. It then re-syncs every harness that is already installed, using the recorded target, pack, and directory. If no harness is installed, update leaves harness dirs untouched. A first-time harness still uses `ssram install --target <harness> --pack <pack>`.

Running Grok Bots? See [`docs/grokbot-auto-update.md`](docs/grokbot-auto-update.md) for a copy-paste daily auto-update routine and live-playbooks skill so updates flow into every bot without editing profiles.

Using Up.computer? Run `ssram install --target upcomputer --pack full` and paste `~/.ssram/harness/upcomputer/setup-prompt.md` into an Up.computer chat — see [`docs/upcomputer.md`](docs/upcomputer.md).

Zero prebuilt binaries are committed. Build locally with `CGO_ENABLED=0` (`modernc.org/sqlite`, no CGO). MCP servers download later with `ssram mcp install`. Motion renders need `python3`, Pillow, and FFmpeg.

## Tests

Install the same packages CI uses, then run the same suites. From the repo root:

```bash
sudo apt-get install -y ffmpeg   # or otherwise put ffmpeg and ffprobe on PATH
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r engines/studio/requirements.txt -r workers/motion-2d/requirements.txt -r workers/comic/requirements.txt

CGO_ENABLED=0 go build ./cmd/ssram
go vet ./...
go test ./...

python -m unittest discover -s engines/studio/tests -q
python -m unittest discover -s workers/motion-2d/tests -q
python -m unittest discover -s workers/comic/tests -q
python -m unittest discover -s workers/html-motion/tests -q
python -m unittest discover -s workers/google-video/tests -q
python -m unittest packs.creator.skills.video-shotcraft.assets.scripts.test_sfx_source -q
ssram check
```

`engines/studio/requirements.txt` pins OpenTimelineIO. `workers/comic/requirements.txt` pins Pillow, numpy, and img2pdf. `workers/motion-2d/requirements.txt` pins Pillow and numpy. Those files and commands match [`.github/workflows/ci.yml`](.github/workflows/ci.yml).

## Production knowledge base

A fresh clone already includes the Higgsfield Master KB playbooks, the Golden Google Vids Omni production setup, the current Grok Bot wiring, and reusable studio project templates.

- Playbooks: [`docs/playbooks/`](docs/playbooks/)
- Golden Omni setup: [`docs/playbooks/07-golden-omni-production-setup.md`](docs/playbooks/07-golden-omni-production-setup.md) — Google Vids + Google Flow (`Omni 1.2 Flash`) auto-fallback and Global 2026 zero-outro retention rules
- Reels post-launch diagnostics: [`docs/playbooks/08-reels-post-launch-diagnostics.md`](docs/playbooks/08-reels-post-launch-diagnostics.md) — 1h/3h/24h/48h decision tree, edit-only hook rescue, public `@lenarivieras` benchmark, and agent Insights handoff template
- Grok Bot wiring: [`docs/grokbot-wiring-blueprint.md`](docs/grokbot-wiring-blueprint.md) — Trend Scout, Persona Studio, Publisher, Stack Engineer, SIAB Engineer, dr eggbot; pipeline `/workspace/ai-influencer/{trends,persona,queue,approved,posted}`
- Grok Bot auto-update recipe: [`docs/grokbot-auto-update.md`](docs/grokbot-auto-update.md) — daily `--ff-only` pull + resync routine and copy-paste live-playbooks skill template
- Muse 3-session wiring: [`docs/muse-multi-session-wiring.md`](docs/muse-multi-session-wiring.md)
- Up.computer setup & sync: [`docs/upcomputer.md`](docs/upcomputer.md) — portable 4+4 workers (`ssram-*` + `lumi-*`), Strict Opt-In Guard, auto-resolved `~/.ssram/root`, drift-checked `ssram update`
- Studio starters: [`templates/studio/`](templates/studio/) (`BIBLE.template.md`, `STATE.template.json`)

## Six-command cheat sheet

| Command | Alias | Purpose |
| :--- | :--- | :--- |
| `ssram start` | `/mulai` | Step 0 + 2-level menu + Improve Presets |
| `ssram make <mode>` | `/buat` | `ugc\|komik\|kartun\|remake\|clip\|sosmed` |
| `ssram trend` | `/riset` | TrendRadar `6A`/`6B`/`6C` |
| `ssram check` | `/cek` | Doctor, budgets, catalog, formulas, motion-2d |
| `ssram ship` | `/kirim` | Export / deliver / backup |
| `ssram update` | `/update` | Pull, rebuild, re-sync installed harnesses, refresh brain |
| `ssram render` | | Official engine render + SQLite `render_receipt` |
| `ssram decompile` | | Shot-by-shot reference decompile + test-clip selector + rights guard |
| `ssram fetch-ref` | | Download or ingest a viral reference (`reference_audio.wav` + `--silent-motion-ref`) |
| `ssram story-plan` | | Audio-first story-commerce storyboard + ~30s twists + 3-point QA |
| `ssram preset` | | 5-layer look / camera / lighting / transition / combo library (55 entries) |
| `ssram setup <project_dir>` | `/setup` | Idempotent studio scaffold (`--archetype microdrama\|virtual-ip\|story-commerce`) |

```bash
ssram start --setup picture --menu 3A --gas
ssram make kartun --submode 3A --preview-only "stickman explainer"
ssram make kartun --submode 3A --render --from-trend <handoff_id>
ssram motion lint timeline.json
ssram render --mode komik --project ./my-komik --audio ./my-komik/mix.wav --output ./my-komik/render.mp4 --json
ssram render --engine ai-video --mode ugc --project ./ep1 --subtitles ./ep1/lines.srt --json
ssram decompile ./reference.mp4 --out ./decompile --mode remake
ssram fetch-ref ./reference.mp4 --silent-motion-ref --out ./ref
ssram story-plan --word-timings ./vo.srt --product "Ketel Stainless 2L" --subtheme drama-keluarga --out ./ep1 --json
ssram render --mode remake --project ./decompile --audio ./vo.wav --word-timings ./words.json --tighten-voice --procedural-bgm lofi --loudnorm --json
ssram render --mode ugc --project ./my-ugc --combo ccd-night-motion --upscale 2k --loudnorm --json
ssram setup ./my-vip --name my-vip --archetype virtual-ip --json
ssram render --mode remake --project ./decompile --audio-mode reference_audio --reference-audio ./ref/reference_audio.wav --json
ssram trend ide --niche tech --mode kartun --handoff --json
ssram check
ssram drama lint ./ep1/episode.json
ssram preset list --layer combos --genre microdrama
ssram preset show romcom-2000s-warm
ssram preset suggest --genre microdrama --avoid romcom-2000s-warm
ssram render --mode ugc --project ./my-ugc --combo ugc-clean-daylight --json
ssram setup ./my-studio --name my-studio --json
ssram comic build --project ./workers/comic/samples/hujan-surat --style color --json
```

Free-text Indonesian or English prompts auto-route when no slash command is typed.

System subcommands: `install`, `route`, `pstack`, `mcp`, `motion`, `comic`, `render`, `brain`, `drama`, `preset`, `setup`.

Creator renders must go through `ssram render`. `ssram pstack verify --output <mp4>` and `ssram ship --output <mp4>` fail closed without a SHA256-matched `render_receipt` whose `video_qa_ok` and `anti_rewind_ok` are true. Pose shots must progress `prep -> action -> peak -> settle` with holds `>= 0.55s`; `A-B-A-B` `0.22s` ping-pong is rejected by `MOTION-01` / `MOTION-02`.

## Domain Packs

`registry/catalog.json` is the single skill index. **109** unique skills:

| Pack | Skills | Scope |
| :--- | ---: | :--- |
| `creator` | 32 | SSRAM commands, UGC/komik/clip/remake, video, writing, office, visualize, ply2d, grokbot html-motion + ElevenLabs Creative + Google Video, synced Muse+Grok Bot browser Flow/Vids, `@studiozxz` microdrama |
| `dev` | 28 | Coding, TDD, review, security, architecture, Lumitome, UI loopdesign |
| `3d` | 44 | Blender, CAD, Godot, shaders, rigging, 3D viz, kartun 3A–3D |
| `trend` | 5 | TrendRadar modes `6A`/`6B`/`6C` and sosmed drafts |

Every `SKILL.md` is `<= 24,000 B`. Muse-eligible creator skills stay `< 6,144 B`.

```bash
ssram route "buat komik episode baru" --pack creator --top 5
ssram route "stickman explainer" --pack 3d --json
```

## Step 0 and the 2-level menu

`ssram start` asks Step 0 first:

1. **Setup with Picture** — writes lightweight SVG preview cards into `$SSRAM_DATA_DIR/cache/previews/`.
2. **Setup no Picture** — fast text-only setup.

Then the numbered menu:

1. UGC & Iklan Produk — `1A` Review/Demo, `1B` Problem-Solusi, `1C` Storytelling/Founder, `1D` Battle A vs B, `1E` Wild/Eksperimental
2. Komik Bergerak & Bersuara — `2A` Pilot, `2B` Lanjut Episode, `2C` Action/Battle, `2D` Slice-of-Life, `2E` Trailer/Teaser
3. Kartun 2D / 2.5D Studio — `3A` Stickman FK-rig, `3B` Storytime/Sketsa, `3C` Motion Infographic, `3D` 2.5D Showcase
4. Remake Video Viral — `4A` Bedah Formula, `4B` Ganti Karakter/Niche, `4C` Upgrade Sinematik, `4D` Dari Top Tren
5. Clipper — `5A` Auto-Cari Hook, `5B` Potong + Audio 3-Layer, `5C` Highlight/Montage
6. Riset Tren & Sosmed — `6A` Tren Hari Ini, `6B` Bedah F01-F12 + K01-K05, `6C` Ide & Jadwal

Improve Presets (defaults): Kontrol `Auto`, Intensitas `Brutal`, Transisi `Panel Halus`, Pacing `Adem & Kebaca (2.0-3.5s)`, Audio `3-Layer Lengkap`. Pre-render always shows script + shotlist; approve with `gas`.

## Multi-harness install matrix

```bash
ssram install --target <muse|antigravity|claude|cursor|codex|opencode|gemini|grokbot|upcomputer|all> \
  --pack <creator|dev|3d|trend|full> [--dir <path>] [--profiles-dir <path>] [--dry-run]
ssram install --harness grokbot --target <tempdir>
ssram install --target upcomputer --pack full
```

| Target | Layout | Guardrails |
| :--- | :--- | :--- |
| `muse` | `AGENTS.md`, `IDENTITY.md`, `custom-skills/` | `AGENTS.md <= 1600 B`, `IDENTITY.md <= 450 B`, combined config `< 4096 B`, `SKILL.md < 6144 B`, frontmatter `< 4800 B`, `assets/ < 450 KB`, 1-thread FFmpeg, zero `/tmp` writes, Persistence Ultrathink |
| `antigravity` | plugin + pack-filtered skills | `SKILL.md <= 24 KB`, pstack config, `ssram route` hook, multi-profile hardlink sync |
| `claude` `cursor` `codex` `opencode` `gemini` | lean `AGENTS.md` + skills | Points at `ssram route` and pstack roles |
| `grokbot` | full-box `AGENTS.md`, `grokbot.json`, `engines.json`, all pack skills | No Muse 1600 B / 235 MiB envelope. Unlocks `ai-video`, `html-motion`, `motion-2d`, `photo-motion`, ElevenLabs Creative MCP, brain + remake audio |
| `upcomputer` | portable `setup-prompt.md`, `upcomputer.json` (`prompt_sha256`), `AGENTS.md`, `skills/{ssram,lumitome}/`, `~/.ssram/root` | Zero hardcoded laptop paths, native `/` & `$` skills bridge in `~/.gemini/config/skills.json` (all pack skills + `$ssram` & `$lumitome`), Strict Opt-In Guard (`ssram-*` creator + `lumi-*` coding teams), drift-checked re-sync on `ssram update` |

### Antigravity multi-profile sync

```bash
ssram install --target antigravity --pack full
ssram install --target antigravity --pack 3d --dir ~/.gemini/config/plugins/ssram7a \
  --profiles-dir ~/.antigravity-accounts/profiles
```

### Up.computer portable setup

**Easiest — copy & paste this prompt directly into an Up.computer chat** (no terminal needed; always stays in sync because it runs the generated `setup-prompt.md`):

```text
Install SSRAM7A for Up.computer on this machine:
1. Clone https://github.com/fahmi0812/SSRAM7A.git into ~/.ssram/repo (or run `git pull --ff-only` if it already exists).
2. Build the CLI: `cd ~/.ssram/repo && CGO_ENABLED=0 go build -o "$HOME/.local/bin/ssram" ./cmd/ssram`.
3. Generate the portable Up.computer bundle: `SSRAM_UPCOMPUTER_NO_APPLY=1 "$HOME/.local/bin/ssram" install --target upcomputer --pack full`.
4. Read `~/.ssram/harness/upcomputer/setup-prompt.md` and execute all phases in this chat to create/sync the global workers and instructions, then report the verification tables.
```

Or install from terminal:

```bash
git clone https://github.com/fahmi0812/SSRAM7A.git ~/.ssram/repo
cd ~/.ssram/repo
CGO_ENABLED=0 go build -o "$HOME/.local/bin/ssram" ./cmd/ssram
ssram install --target upcomputer --pack full
```

When Up.computer is running and `up` is on `PATH`, `ssram install` automatically applies the workers and shared instructions via `up thread start` (if Up.computer is closed, paste `~/.ssram/harness/upcomputer/setup-prompt.md` into a chat manually; set `SSRAM_UPCOMPUTER_NO_APPLY=1` to skip auto-apply). It also syncs all installed pack skills, `$ssram`/`$lumitome`, and any enabled sibling plugins (`~/.gemini/config/plugins/*/skills`) across **all** Up.computer providers: Antigravity via `~/.gemini/config/skills.json`, Grok Build (Cursor)/Codex/OpenCode/Pi via `~/.agents/skills/`, and Claude Code via `~/.claude/skills/` — making every skill callable via both **`/`** and **`$`** after **Ctrl+K → Restart agent session**. `ssram install` saves `~/.ssram/root` so bare `ssram` works from any project without `SSRAM_ROOT=...`, and `ssram update` automatically re-syncs using the new binary whenever `prompt_sha256` changes. See [`docs/upcomputer.md`](docs/upcomputer.md).

## MCP binaries (on demand)

Pinned in `registry/mcp_manifest.json`:

- `codebase-memory-mcp` `v0.13.0`
- `rust-blender-mcp` `v0.5.7`

Optional, opt-in (never installed by `ssram mcp install all`, `commit_binaries: false`):

- `mcp-veo-go` and `mcp-lyria-go` from official `GoogleCloudPlatform/genmedia-creative-studio` (Vertex AI / GCP `$300` Free Trial). Unofficial Flow UI scrapers are not core dependencies.

```bash
ssram mcp list
ssram mcp status
ssram mcp install all
ssram mcp verify
```

Downloads go to `$SSRAM_DATA_DIR/bin/`. SHA256 is checked before install. No MCP binary is stored in git.

## pstack

- Multi-model harnesses: planner / builder / critic / verifier routing.
- Muse: Persistence Ultrathink `plan -> build -> critic -> verify`. Stop only on `DONE` with verification evidence or `BLOCKED` with a concrete blocker.

```bash
ssram pstack start --run demo --harness muse
ssram pstack advance --run demo --evidence "plan written"
```

## Riset tren (`/riset` 6A / 6B / 6C)

Canonical formulas live in `registry/formulas.json` (F01–F12 + K01–K05). Heavy ML stays in `workers/bedah-ml/`.

```bash
ssram trend today --niche tech --limit 10 --json
# JSON includes observed_on, age_days, stale, stale_after_days.
# source=live means the fetch succeeded; check stale before treating rows as today's board.
ssram trend bedah "Rahasia edit video viral dalam 3 detik"
ssram trend ide --niche tech --formula F04 --mode kartun --handoff --json
ssram make kartun --from-trend <handoff_id>
ssram trend serve --addr :8787
```

## Kartun 2D / 2.5D Studio (`/buat kartun` 3A–3D)

`workers/motion-2d/` is the isolated animation worker:

- Forward Kinematics rig (`rig.js` + `rig.py`) with fixed bone lengths
- Viseme lip-sync `A E I O U M rest` and keyframe easing
- 32 reusable SVG/vector props
- Declarative JSON/HTML timeline + fail-closed linter
- 5-gate harness: lint → FK continuity → audio/viseme → motion comfort → 1-thread FFmpeg MP4

```bash
python3 -m pip install pillow
ssram make kartun --submode 3A --preview-only "kenapa sendi tidak lepas"
ssram make kartun --submode 3B --render --improve Manual --intensity Cinematic
ssram motion render --submode 3C --out "$SSRAM_DATA_DIR/tmp/infographic"
ssram motion props
```

`--preview-only` prints the 1-step script + shotlist/angle summary. `--render` runs `workers/motion-2d/harness.py`. `--from-trend` pre-fills topic, formula, and shot brief from `/riset`. Granular Improve Presets: `--improve`, `--intensity`, `--transition`, `--pacing`, `--audio`.

Renders keep `TMPDIR=$SSRAM_DATA_DIR/tmp`, 1-thread FFmpeg, peak RSS `< 235 MiB`, and never use `zoompan`.

## Production engines

```bash
ssram start --setup text --engine html-motion --json
ssram render --engine html-motion --mode ugc --project ./html-motion --audio ./mix.wav --style vox --json
ssram render --engine motion-2d --mode kartun --project ./kartun --json
ssram render --engine photo-motion --mode komik --project ./komik --audio ./mix.wav --json
ssram render --engine ai-video --provider google-omni --mode ugc --project ./ai-video --audio ./mix.wav --json
ssram start --setup text --menu 1A --engine ai-video --provider google-browser --browser-app google-flow --browser-target extension --browser-finish hybrid
ssram render --engine ai-video --provider google-browser --browser-app google-flow --browser-target extension --browser-finish hybrid --mode ugc --project ./ai-video --audio ./mix.wav --json
python3 workers/html-motion/render_html_motion.py --preflight
python3 workers/google-video/generate.py --dry-run --provider google-omni --prompt "3s hook" --project ./ai-video
```

| Engine | Cost | Path |
| :--- | :--- | :--- |
| `ai-video` | `Kredit API` / `Gratis Kuota Harian/Promo` / `Gratis Kuota Harian/Promo (Browser)` | `--provider elevenlabs\|google-omni\|google-veo\|google-flow-free\|google-browser` |
| `html-motion` | Gratis Lokal | `workers/html-motion/` HTML/CSS/Canvas -> FFmpeg |
| `motion-2d` | Gratis Lokal | `workers/motion-2d/` FK stickman, onetake, whiteboard, ply2d |
| `photo-motion` | Gratis Lokal / Ultra-Ringan | `engines/studio/` still-pose / comic panels; optional on grokbot |

Cost classes, stated before any paid generation: `Gratis Lokal`, `Gratis Kuota Harian/Promo`, `Gratis Kuota Harian/Promo (Browser)`, `Kredit API`. Google clips land in `clips/` then go through `ssram render` (MOTION-01/02, `-16 LUFS`, SQLite `render_receipts`). `ssram render` records the engine on SQLite `render_receipts`. Grok Bot-only skills `elevenlabs-creative-ssram`, `html-motion-studio`, `google-video-studio`, and `microdrama-studio` are `muse_eligible: false`. `browser-video-studio` is `muse_eligible: true` so Muse and Grok Bot share the same synced browser path.

Synced `google-browser` funnel (no Menu `7`): Step 0 -> Sub-Menu `1A–5C` -> `Engine: ai-video` -> `Provider: google-browser` -> `1. Browser Laptop (Extension)` or `2. Browser VM` -> hybrid `ssram render`. `--browser-app google-flow` uses `https://labs.google/fx/tools/flow` (50 credits/day = 5x Veo 3.1 Lite). `--browser-app google-vids` uses `https://vids.new` (~500s promo). Google Vids split: `Buat gambar` is text-only (no model picker, no reference-image upload); `Klip video AI → Bahan (Omni)` accepts up to 6 reference images (`9:16`, `720p`/`1080p`, `10s`). Default `--browser-finish hybrid` downloads hero MP4s into `clips/` then finishes in `ssram render`. Use `--browser-finish full-vids` only when the user wants a full Google Vids template export. Gate serialized microdrama with `ssram drama lint episode.json` (`OPTICS-01..04`, `MICRODRAMA-01..03`, `LOC-01`, `ASSET-01`, `PROMPT-01`, `DRAMA-04`) before burning quota. Omni production contract: [`docs/playbooks/07-golden-omni-production-setup.md`](docs/playbooks/07-golden-omni-production-setup.md) (native Omni audio, borderless prompts, 2-person blocking, post QA before look grade).

## Studio engine

`engines/studio/` is the wrapped [Muse7-Agensi](https://github.com/fahmi0812/Muse7-Agensi) `main` tree.

Run the studio and worker suites from the [Tests](#tests) section. Those commands install the CI requirement files and cover `engines/studio`, `workers/motion-2d`, and the other worker suites.

## Completed phases

| Phase | Scope |
| :--- | :--- |
| **1** | Go core, 6 commands, Step 0 + menu, ledger, pstack, BM25 router, harness installer, Muse7 wrap |
| **2** | 100 skills / 4 Domain Packs, full-catalog BM25 router, Antigravity multi-profile sync, on-demand SHA256 MCP install |
| **3** | TrendRadar Go API + formulas F01–F12 / K01–K05, `/riset` → `/buat` handoff, isolated `workers/bedah-ml` |
| **4** | Motion-2D Studio `3A–3D`: FK rig, viseme lip-sync, 32 props, 5-gate harness, `ssram make kartun` |
| **5** | Brain (`internal/brain`), `visualize-explainer`, `ply2d-sprite-stack` |
| **6** | Grok Bot harness, 4 production engines, `workers/html-motion`, ElevenLabs Creative skills |
| **7** | Google AI Video multi-provider (`google-omni`, `google-veo`, `google-flow-free`) + `workers/google-video` |
| **8** | Synced Muse + Grok Bot `google-browser` (Flow/Vids via Extension or VM) after Sub-Menu `1A–5C` |

## Data directory

Default `$SSRAM_DATA_DIR` is `~/.ssram`. SQLite WAL + FTS5 ledger: `$SSRAM_DATA_DIR/ssram.db`. Motion frames and MP4s land in `$SSRAM_DATA_DIR/tmp`. MCP binaries: `$SSRAM_DATA_DIR/bin/`.
