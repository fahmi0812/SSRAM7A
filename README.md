# SSRAM7A

Unified multi-harness creator, trend, and agentic studio. Phase 1 ships a single static Go binary (`ssram`) and wraps the verified Muse7-Agensi engine in `engines/studio/`.

Targets: Muse, Antigravity, Claude Code, Cursor, Codex, OpenCode, Gemini CLI.

## Install

```bash
git clone https://github.com/fahmi0812/SSRAM7A.git
cd SSRAM7A
CGO_ENABLED=0 go build -o "$HOME/.local/bin/ssram" ./cmd/ssram
ssram install --target muse --pack creator
ssram check
```

Zero prebuilt binaries are committed. Build locally with `CGO_ENABLED=0` (`modernc.org/sqlite`, no CGO).

## Update

```bash
ssram update
```

`ssram update` pulls, rebuilds the binary into `$SSRAM_DATA_DIR/bin/ssram`, and is the hook for re-syncing installed harnesses.

## Six unified commands

The same verbs work in the terminal and in Muse chat.

| Command | Alias | Purpose |
| :--- | :--- | :--- |
| `start` | `/mulai` | Step 0 + 2-level menu + Improve Presets |
| `make` | `/buat <ugc\|komik\|kartun\|remake\|clip\|sosmed>` | Creator modes via `engines/studio/` (`kartun` is the Phase 5 scaffold) |
| `trend` | `/riset <tren\|bedah\|ide>` | Phase 4 TrendRadar interface |
| `check` | `/cek` | Go doctor, Muse budgets, pstack gate, studio verification |
| `ship` | `/kirim` | Export / deliver / backup |
| `update` | `/update` | Pull, rebuild, re-sync |

Free-text Indonesian or English prompts auto-route when no slash command is typed.

System subcommands: `install`, `route`, `pstack`.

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
6. Riset Tren & Sosmed — `6A` Tren Hari Ini, `6B` Bedah F01-F12, `6C` Ide & Jadwal

Improve Presets (defaults): Kontrol `Auto`, Intensitas `Brutal`, Transisi `Panel Halus`, Pacing `Adem & Kebaca (2.0-3.5s)`, Audio `3-Layer Lengkap`. Pre-render always shows script + shotlist; approve with `gas`.

```bash
ssram start --setup picture --menu 1A --gas
```

## Multi-harness install matrix

```bash
ssram install --target <muse|antigravity|claude|cursor|codex|opencode|gemini|all> \
  --pack <creator|dev|3d|trend|full> [--dir <path>] [--dry-run]
ssram route "buat video ugc review" --pack creator --top 5
```

| Target | Layout | Guardrails |
| :--- | :--- | :--- |
| `muse` | `AGENTS.md`, `IDENTITY.md`, `custom-skills/` | `AGENTS.md <= 1600 B`, `IDENTITY.md <= 450 B`, combined config `< 4096 B`, `SKILL.md < 6144 B`, frontmatter `< 4800 B`, `assets/ < 450 KB`, 1-thread FFmpeg, zero `/tmp` writes, Persistence Ultrathink |
| `antigravity` | plugin + pack-filtered skills | `SKILL.md <= 24 KB`, pstack config, on-demand MCP SHA256 manifest (no binaries in git) |
| `claude` `cursor` `codex` `opencode` `gemini` | lean `AGENTS.md` + skills | Points at `ssram route` and pstack roles |

## pstack

- Multi-model harnesses: planner / builder / critic / verifier routing.
- Muse: Persistence Ultrathink `plan -> build -> critic -> verify`. Stop only on `DONE` with verification evidence or `BLOCKED` with a concrete blocker.

```bash
ssram pstack start --run demo --harness muse
ssram pstack advance --run demo --evidence "plan written"
```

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
| **2** | Richer `make` pipelines and improve-preset application inside studio renders |
| **3** | Multi-harness live sync, MCP download-on-install, pack expansion |
| **4** | TrendRadar integration behind `ssram trend` |
| **5** | Kartun 2D / 2.5D studio (`3A`–`3D`) |

## Data directory

Default `$SSRAM_DATA_DIR` is `~/.ssram`. SQLite WAL + FTS5 ledger: `$SSRAM_DATA_DIR/ssram.db`.
