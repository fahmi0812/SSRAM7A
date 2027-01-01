# SSRAM7A on Up.computer

Up.computer is a first-class, portable harness target in SSRAM7A.

## Fresh Laptop Install

```bash
git clone https://github.com/fahmi0812/SSRAM7A.git ~/.ssram/repo
cd ~/.ssram/repo
CGO_ENABLED=0 go build -o "$HOME/.local/bin/ssram" ./cmd/ssram
ssram install --target upcomputer --pack full
```

Then paste `~/.ssram/harness/upcomputer/setup-prompt.md` into any Up.computer chat thread (recommended provider: **Antigravity**).

## What It Configures
- **Creator team (`ssram-*`, Strict Opt-In)**: `ssram-planner`, `ssram-builder`, `ssram-critic`, `ssram-render` — only active on `/mulai`, `/buat`, `/riset`, `/cek`, `/kirim`, `ssram`, or modes `1A–6C`.
- **Coding team (`lumi-*`, separate from `ssram-*`)**: `lumi-thinking`, `lumi-search`, `lumi-builder`, `lumi-reviewer` — normal coding stays directly in chat; delegate to `lumi-*` only when asked.
- **Model selection**: Change any worker's provider/model directly in Up.computer's **Workers** UI (no separate preset config tables).
- **Self-resolving root**: `ssram install` and `ssram update` persist `~/.ssram/root`, so bare `ssram` works from any project directory without `SSRAM_ROOT=...`.

## Updates

```bash
ssram update
```

`ssram update` pulls, rebuilds, and re-syncs `~/.ssram/harness/upcomputer/` using the new binary. It prints a sync notice only when `prompt_sha256` changes.
