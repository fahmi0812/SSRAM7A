# SSRAM7A

Unified multi-harness creator, trend, and agentic studio. Phase 3 ports TrendRadar into the Go core: viral formulas, SQLite trend ledger, `/riset` → `/buat` handoff, and an isolated optional ML worker.

Targets: Muse, Antigravity, Claude Code, Cursor, Codex, OpenCode, Gemini CLI.

## Install

```bash
git clone https://github.com/fahmi0812/SSRAM7A.git
cd SSRAM7A
CGO_ENABLED=0 go build -o "$HOME/.local/bin/ssram" ./cmd/ssram
ssram install --target muse --pack creator
ssram check
```

Zero prebuilt binaries are committed. Build locally with `CGO_ENABLED=0` (`modernc.org/sqlite`, no CGO). MCP servers are downloaded later with `ssram mcp install`.

## Update

```bash
ssram update
```

`ssram update` pulls, rebuilds the binary into `$SSRAM_DATA_DIR/bin/ssram`, and is the hook for re-syncing installed harnesses.

## Domain Packs

`registry/catalog.json` is the single skill index. Phase 2 ships **100** unique skills:

| Pack | Skills | Scope |
| :--- | ---: | :--- |
| `creator` | 24 | SSRAM commands, UGC/komik/clip/remake, video, writing, office |
| `dev` | 28 | Coding, TDD, review, security, architecture, Lumitome, UI loopdesign |
| `3d` | 44 | Blender, CAD, Godot, shaders, rigging, 3D viz |
| `trend` | 4 | TrendRadar modes `6A`/`6B`/`6C` and sosmed drafts |

Every `SKILL.md` is `<= 24,000 B`. Muse-eligible creator skills stay `< 6,144 B` with compact YAML frontmatter.

```bash
ssram route "buat komik episode baru" --pack creator --top 5
ssram route "debug blender rigging" --pack 3d --harness antigravity --json
```

The router is offline BM25 with Indonesian and English synonym maps. Query latency stays under 10 ms.

## Six unified commands

The same verbs work in the terminal and in Muse chat.

| Command | Alias | Purpose |
| :--- | :--- | :--- |
| `start` | `/mulai` | Step 0 + 2-level menu + Improve Presets |
| `make` | `/buat <ugc\|komik\|kartun\|remake\|clip\|sosmed>` | Creator modes via `engines/studio/` (`kartun` is the Phase 5 scaffold) |
| `trend` | `/riset <tren\|bedah\|ide>` | TrendRadar `6A`/`6B`/`6C` in the Go core |
| `check` | `/cek` | Go doctor, Muse budgets, catalog integrity, no-binaries, pstack gate, studio verification |
| `ship` | `/kirim` | Export / deliver / backup |
| `update` | `/update` | Pull, rebuild, re-sync |

Free-text Indonesian or English prompts auto-route when no slash command is typed.

System subcommands: `install`, `route`, `pstack`, `mcp`.

## Step 0 and the 2-level menu

`ssram start` asks Step 0 first:

1. **Setup with Picture** — writes lightweight SVG preview cards into `$SSRAM_DATA_DIR/cache/previews/` (nothing added to git `assets/`).
2. **Setup no Picture** — fast text-only setup.

Then the numbered menu:

1. UGC & Iklan Produk — `1A` Review/Demo, `1B` Problem-Solusi, `1C` Storytelling/Founder, `1D` Battle A vs B, `1E` Wild/Eksperimental
2. Komik Bergerak & Bersuara — `2A` Pilot, `2B` Lanjut Episode, `2C` Action/Battle, `2D` Slice-of-Life, `2E` Trailer/Teaser
3. Kartun 2D / 2.5D Studio — `3A` Stickman FK-rig, `3B` Storytime/Sketsa, `3C` Motion Infographic, `3D` 2.5D Showcase
4. Remake Video Viral — `4A` Bedah Formula, `4B` Ganti Karakter/Niche, `4C` Upgrade Sinematik, `4D` Dari Top Tren
5. Clipper — `5A` Auto-Cari Hook, `5B` Potong + Audio 3-Layer, `5C` Highlight/Montage
6. Riset Tren & Sosmed — `6A` Tren Hari Ini, `6B` Bedah F01-F12 + K01-K05, `6C` Ide & Jadwal

Improve Presets (defaults): Kontrol `Auto`, Intensitas `Brutal`, Transisi `Panel Halus`, Pacing `Adem & Kebaca (2.0-3.5s)`, Audio `3-Layer Lengkap`. Pre-render always shows script + shotlist; approve with `gas`.

```bash
ssram start --setup picture --menu 1A --gas
```

## Multi-harness install matrix

```bash
ssram install --target <muse|antigravity|claude|cursor|codex|opencode|gemini|all> \
  --pack <creator|dev|3d|trend|full> [--dir <path>] [--profiles-dir <path>] [--dry-run]
```

| Target | Layout | Guardrails |
| :--- | :--- | :--- |
| `muse` | `AGENTS.md`, `IDENTITY.md`, `custom-skills/` | `AGENTS.md <= 1600 B`, `IDENTITY.md <= 450 B`, combined config `< 4096 B`, `SKILL.md < 6144 B`, frontmatter `< 4800 B`, `assets/ < 450 KB`, 1-thread FFmpeg, zero `/tmp` writes, Persistence Ultrathink |
| `antigravity` | plugin + pack-filtered skills | `SKILL.md <= 24 KB`, pstack config, `ssram route` hook, multi-profile hardlink sync |
| `claude` `cursor` `codex` `opencode` `gemini` | lean `AGENTS.md` + skills | Points at `ssram route` and pstack roles |

### Antigravity multi-profile sync

```bash
ssram install --target antigravity --pack full
ssram install --target antigravity --pack 3d --dir ~/.gemini/config/plugins/ssram7a \
  --profiles-dir ~/.antigravity-accounts/profiles
```

The installer writes the primary plugin tree, then hardlinks the same files into every `~/.antigravity-accounts/profiles/*/.gemini/config/plugins/ssram7a`. If a profile lives on another device, it falls back to a copy. `--profiles-dir` keeps tests hermetic.

## MCP binaries (on demand)

Pinned in `registry/mcp_manifest.json`:

- `codebase-memory-mcp` `v0.13.0`
- `rust-blender-mcp` `v0.5.7`

```bash
ssram mcp list
ssram mcp status
ssram mcp install all
ssram mcp verify
```

Downloads go to `$SSRAM_DATA_DIR/bin/` (default `~/.ssram/bin`). SHA256 is checked before install. A mismatch fails closed and deletes the temp file. No MCP binary is stored in git.

## pstack

- Multi-model harnesses: planner / builder / critic / verifier routing.
- Muse: Persistence Ultrathink `plan -> build -> critic -> verify`. Stop only on `DONE` with verification evidence or `BLOCKED` with a concrete blocker.

```bash
ssram pstack start --run demo --harness muse
ssram pstack advance --run demo --evidence "plan written"
```

## Riset tren (`/riset` 6A / 6B / 6C)

Canonical formulas live in `registry/formulas.json` (F01–F12 viral recipes + K01–K05 findings). The Go core owns the SQLite WAL + FTS5 trend ledger, deterministic bedah matcher, idea handoff, and `net/http` dashboard. Heavy ML never loads in `ssram`.

```bash
ssram trend today --niche tech --limit 10 --json     # 6A
ssram trend bedah "Rahasia edit video viral dalam 3 detik"   # 6B, 0 ML deps
ssram trend bedah ./clip.mp4 --deep-ml               # optional workers/bedah-ml
ssram trend ide --niche tech --formula F04 --mode 1 --handoff --json   # 6C
ssram make ugc --from-trend <handoff_id>
ssram trend serve --addr :8787
```

`ssram trend serve` exposes `/`, `/api/health`, `/api/trends`, `/api/formulas`, `/api/bedah`, `/api/ide`, and `/api/handoffs`. `--from-trend` pre-fills topic, hook formula, preset, and shot brief for `/buat` modes `1–5`.

Live fetch is optional. If the public TrendRadar board is unreachable, `ssram trend today` uses the seeded offline store. Set `SSRAM_TREND_OFFLINE=1` to skip the network.

### Isolated ML worker

`workers/bedah-ml/` holds the optional torch / demucs / whisper / librosa / OpenCV / ONNX / yt-dlp / edge-tts pipeline behind a JSON stdin/stdout contract. Probe without installing anything:

```bash
python3 workers/bedah-ml/worker.py --probe
```

Setup notes: `workers/bedah-ml/README.md`. If `--deep-ml` is passed and the venv is missing, `ssram` returns a clear install hint and still prints the Go formula match.

## Studio engine

`engines/studio/` is the wrapped [Muse7-Agensi](https://github.com/fahmi0812/Muse7-Agensi) `main` tree. Existing studio tests stay runnable:

```bash
python3 -m pip install pillow
python3 -m unittest discover -s engines/studio/tests -q
```

Studio tests keep the Muse7 layout. A thin `cli/` shim lets `python3 -m cli.muse7_ctl` resolve from the monorepo root. Pillow is required by the frame-sequence tests.

## Roadmap

| Phase | Scope |
| :--- | :--- |
| **1** | Go core, 6 commands, Step 0 + menu, ledger, pstack, BM25 router, harness installer, Muse7 wrap |
| **2** | Agikit-Wonder skill migration, full-catalog BM25 router, Antigravity multi-profile sync, on-demand SHA256 MCP install |
| **3** | TrendRadar Go core: formulas F01–F12 + K01–K05, `/riset` 6A/6B/6C, `--from-trend` handoff, isolated `workers/bedah-ml` |
| **4** | Richer `make` pipelines and improve-preset application inside studio renders |
| **5** | Kartun 2D / 2.5D studio (`3A`–`3D`) |

## Data directory

Default `$SSRAM_DATA_DIR` is `~/.ssram`. SQLite WAL + FTS5 ledger: `$SSRAM_DATA_DIR/ssram.db` (includes `trend_items`, `trend_bedah`, `trend_ideas`, `trend_handoffs`). MCP binaries: `$SSRAM_DATA_DIR/bin/`.
