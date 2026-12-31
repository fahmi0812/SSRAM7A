# Auto-updating Grok Bots with SSRAM7A

Grok Bots do not watch this Git repository while idle. If you only run `ssram install` once, future playbook fixes, lint rules, and skills stay in GitHub until you manually pull and re-sync.

Two lightweight layers keep every Grok Bot on your machine current automatically — without ever editing bot profiles:

1. **Daily pull + resync routine** — pulls upstream commits, rebuilds `ssram` only when Go sources changed, re-syncs the Grok Bot harness, and verifies with `ssram check`.
2. **Live playbooks skill** — tells your bots to route and read the synced harness and playbooks at run time instead of relying on stale memory or hardcoded profile text.

Current bots: Trend Scout, Persona Studio, Publisher, Stack Engineer, SIAB Engineer, and dr eggbot. Shared content pipeline: `/workspace/ai-influencer/{trends,persona,queue,approved,posted}`. Opt in with `SSRAM_PIPELINE_DIR=/workspace/ai-influencer` or `--pipeline`. Wiring: [`docs/grokbot-wiring-blueprint.md`](grokbot-wiring-blueprint.md).

---

## 1. One-time setup

Clone the repo into any folder you choose (`<your-dir>`), build the `ssram` CLI, install the Grok Bot harness, and verify:

```bash
git clone https://github.com/fahmi0812/SSRAM7A.git <your-dir>/SSRAM7A
cd <your-dir>/SSRAM7A
CGO_ENABLED=0 go build -o "$HOME/.local/bin/ssram" ./cmd/ssram
ssram install --target grokbot --pack full
ssram check
```

Make sure `$HOME/.local/bin` is on your `PATH` (or call `$HOME/.local/bin/ssram` explicitly).

### Where `ssram install --target grokbot` writes files

By default, `ssram install --target grokbot --pack full` writes the synced harness to:

```text
$HOME/.ssram/harness/grokbot/
  AGENTS.md
  grokbot.json
  pstack.json
  engines.json
  skills/<skill-id>/SKILL.md
```

Pass `--dir <custom-path>` if you want to install to another location. The numbered production playbooks remain in `<your-dir>/SSRAM7A/docs/playbooks/`.

---

## 2. Daily auto-update routine (copy-paste)

Create a scheduled Grok Bot routine (for example, daily at 05:00 local time using cron `0 5 * * *`). Replace `<your-dir>` with your actual clone parent directory before saving.

```text
Daily SSRAM7A sync routine (cron: 0 5 * * * local time).

Goal: Keep <your-dir>/SSRAM7A and the local Grok Bot harness up to date. Stay silent when nothing changed.

Steps:
1. Record the current commit:
   BEFORE=$(git -C <your-dir>/SSRAM7A rev-parse HEAD)
2. Pull upstream changes safely without overwriting local work:
   git -C <your-dir>/SSRAM7A pull --ff-only
   If the pull fails, STOP immediately and report the exact git error and `git -C <your-dir>/SSRAM7A status -sb` so the user can recover safely.
3. Record the new commit:
   AFTER=$(git -C <your-dir>/SSRAM7A rev-parse HEAD)
4. If BEFORE equals AFTER, stop now and send NO message.
5. Check whether Go sources changed between BEFORE and AFTER:
   git -C <your-dir>/SSRAM7A diff --name-only "$BEFORE..$AFTER" | grep -E '(^cmd/|^internal/|^go\.(mod|sum)$|\.go$)'
   If any Go files changed, rebuild the CLI:
   (cd <your-dir>/SSRAM7A && CGO_ENABLED=0 go build -o "$HOME/.local/bin/ssram" ./cmd/ssram)
6. Re-sync the Grok Bot harness (use `--target all` instead of `--target grokbot` if you also use Muse or other harnesses):
   ssram install --target grokbot --pack full
7. Run verification:
   ssram check
8. Report ONLY because something changed or a step failed. Include:
   - New commits: `git -C <your-dir>/SSRAM7A log --oneline ORIG_HEAD..HEAD`
   - Whether the `ssram` binary was rebuilt
   - Result of `ssram install` and `ssram check` (flag any non-ok check)
```

---

## 3. Live playbooks skill template (copy-paste)

Add this skill to your Grok Bot skill library so all of your bots read the freshly synced harness at run time. Because the skill points to files on disk rather than duplicating playbook text, bot profiles never need to be edited when SSRAM7A updates.

Replace `<your-dir>` with your clone parent directory (and update the harness path if you used `--dir`).

```markdown
---
name: ssram7a-live-playbooks
description: Use before any video production, microdrama, hook rescue, Reels/TikTok Insights review, trend research, or rendering task to load the latest synced SSRAM7A skills and playbooks from disk.
---

# SSRAM7A Live Playbooks

Always read live synced SSRAM7A files from disk instead of relying on older memory or profile text.

## Default paths

- Synced Grok Bot harness (default from `ssram install --target grokbot --pack full`): `$HOME/.ssram/harness/grokbot`
- Cloned repository playbooks: `<your-dir>/SSRAM7A/docs/playbooks/`
- Current bot wiring: `<your-dir>/SSRAM7A/docs/grokbot-wiring-blueprint.md`
- Shared content pipeline: `/workspace/ai-influencer/{trends,persona,queue,approved,posted}`

## Workflow

1. Route the task to the top matching skills:
   ```bash
   ssram route "<topic>" --top 3
   ```
   (Optionally add `--harness grokbot` to filter to Grok Bot skills.)
2. Read the routed skill's `SKILL.md` from the installed harness:
   `$HOME/.ssram/harness/grokbot/skills/<skill-id>/SKILL.md`
   Then read any playbook it references under `<your-dir>/SSRAM7A/docs/playbooks/`.
3. Read `<your-dir>/SSRAM7A/docs/grokbot-wiring-blueprint.md` for the current bot roles and the `/workspace/ai-influencer/` folder contract.
4. **Mandatory post-upload diagnostics rule:** For any question about post-upload Instagram Reels/TikTok Insights, skip rate, watch-time retention, hook rescue, or re-upload timing, ALWAYS open:
   - `<your-dir>/SSRAM7A/docs/playbooks/08-reels-post-launch-diagnostics.md`
   - `$HOME/.ssram/harness/grokbot/skills/reels-postmortem/SKILL.md`
5. **Precedence:** If a live playbook or synced skill conflicts with older memory, chat summaries, or profile notes, follow the live playbook.

## Fallback if the harness is missing

If `ssram` is not on `PATH` or `$HOME/.ssram/harness/grokbot` does not exist:
1. Read directly from `<your-dir>/SSRAM7A/docs/playbooks/` and `<your-dir>/SSRAM7A/packs/`.
2. Tell the user the harness is missing and needs the one-time install:
   `ssram install --target grokbot --pack full`
```

---

## 4. Safety and recovery (`--ff-only`)

The routine uses `git pull --ff-only` on purpose: it only fast-forwards when your local `main` has no conflicting edits or diverged commits, so local changes are never silently overwritten.

If a daily pull fails, inspect what is in the working tree first:

```bash
git -C <your-dir>/SSRAM7A status -sb
```

### Case A: Uncommitted local edits

Stash your edits, fast-forward, and re-apply:

```bash
git -C <your-dir>/SSRAM7A stash push -m "local-edits"
git -C <your-dir>/SSRAM7A pull --ff-only
git -C <your-dir>/SSRAM7A stash pop
```

### Case B: Local commits diverged from `origin/main`

Check the difference first:

```bash
git -C <your-dir>/SSRAM7A log --oneline HEAD..origin/main
git -C <your-dir>/SSRAM7A log --oneline origin/main..HEAD
```

Then either rebase your local commits on top of `origin/main`:

```bash
git -C <your-dir>/SSRAM7A rebase origin/main
```

Or save your local commits on a separate branch and reset `main` to match upstream:

```bash
git -C <your-dir>/SSRAM7A checkout -b local-work
git -C <your-dir>/SSRAM7A checkout main
git -C <your-dir>/SSRAM7A reset --hard origin/main
```

After recovering, rebuild if Go files changed, then re-sync and verify:

```bash
cd <your-dir>/SSRAM7A
CGO_ENABLED=0 go build -o "$HOME/.local/bin/ssram" ./cmd/ssram
ssram install --target grokbot --pack full
ssram check
```
