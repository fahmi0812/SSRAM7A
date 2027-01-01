# SSRAM7A on Up.computer

Up.computer is a first-class, portable harness target in SSRAM7A.

## Fresh Laptop Install

### Option 1: Copy-Paste Prompt in Up.computer Chat (Easiest)

```text
Install SSRAM7A for Up.computer on this machine:
1. Clone https://github.com/fahmi0812/SSRAM7A.git into ~/.ssram/repo (or run `git pull --ff-only` if it already exists).
2. Build the CLI: `cd ~/.ssram/repo && CGO_ENABLED=0 go build -o "$HOME/.local/bin/ssram" ./cmd/ssram`.
3. Generate the portable Up.computer bundle: `SSRAM_UPCOMPUTER_NO_APPLY=1 "$HOME/.local/bin/ssram" install --target upcomputer --pack full`.
4. Read `~/.ssram/harness/upcomputer/setup-prompt.md` and execute all phases in this chat to create/sync the global workers and instructions, then report the verification tables.
```

### Option 2: Terminal One-Shot

```bash
git clone https://github.com/fahmi0812/SSRAM7A.git ~/.ssram/repo
cd ~/.ssram/repo
CGO_ENABLED=0 go build -o "$HOME/.local/bin/ssram" ./cmd/ssram
ssram install --target upcomputer --pack full
```

Then `ssram install` automatically registers the repo and applies all workers + shared instructions via `up thread start` when Up.computer is running. If Up.computer is closed or `up` is not on `PATH`, paste `~/.ssram/harness/upcomputer/setup-prompt.md` into an Up.computer chat thread manually (set `SSRAM_UPCOMPUTER_NO_APPLY=1` to skip auto-apply).

## What It Configures
- **Creator team (`ssram-*`, Strict Opt-In)**: `ssram-planner`, `ssram-builder`, `ssram-critic`, `ssram-render` — only active on `/mulai`, `/buat`, `/riset`, `/cek`, `/kirim`, `ssram`, or modes `1A–6C`.
- **Coding team (`lumi-*`, separate from `ssram-*`)**: `lumi-thinking`, `lumi-search`, `lumi-builder`, `lumi-reviewer` — normal coding stays directly in chat; delegate to `lumi-*` only when asked.
- **Native `/` & `$` skills bridge (all Up.computer providers)**:
  - **Antigravity**: Registers `~/.ssram/harness/upcomputer/skills` (`$ssram`, `$lumitome`), installed `packs/<pack>/skills` (excluding IDE-only `lumitome-low..ultra` from `packs/dev/skills`), and any enabled sibling Antigravity plugins (`~/.gemini/config/plugins/*/skills`, e.g. `egm`, `canva`) into `~/.gemini/config/skills.json`.
  - **Grok Build (Cursor), Codex, OpenCode, Pi, ACP**: Syncs clean per-skill symlinks into `~/.agents/skills/`.
  - **Claude Code**: Syncs clean per-skill symlinks into `~/.claude/skills/`.
  - Never overwrites real user directories or unmanaged symlinks; automatically prunes stale symlinks on pack switch, repo move, or plugin removal. Run **Ctrl+K → Restart agent session** (or open a new thread) after install to refresh `/` and `$` menus.
- **Model selection**: Change any worker's provider/model directly in Up.computer's **Workers** UI (no separate preset config tables).
- **Self-resolving root**: `ssram install` and `ssram update` persist `~/.ssram/root`, so bare `ssram` works from any project directory without `SSRAM_ROOT=...`.

## Updates

```bash
ssram update
```

`ssram update` pulls, rebuilds, and re-syncs `~/.ssram/harness/upcomputer/` using the new binary. It prints a sync notice only when `prompt_sha256` changes.
