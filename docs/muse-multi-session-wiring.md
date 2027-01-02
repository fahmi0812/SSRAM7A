# Muse multi-session wiring — portable 3-session studio

This document is the portable architecture for spinning up the same 3-session Muse studio on a fresh machine after cloning the SSRAM7A repo. Muse project folders still use `BIBLE.md`, `STATE.json`, `briefs/`, `episodes/`, and `exports/`. Grok Bot content work uses the separate pipeline in [`docs/grokbot-wiring-blueprint.md`](grokbot-wiring-blueprint.md): `/workspace/ai-influencer/{trends,persona,queue,approved,posted}`.

The three sessions stay isolated. Daily production never shares a context window with repo upgrades or trend scraping.

```
User
  │
  ├─ Session 0  Setup / Builder     /setup, repo, KB, skills, session spawn
  │
  ├─ Session 1  Studio              shots, lint, render, STATE.json
  │
  └─ Session 2  Scout               trend briefs only
```

Handoff between Scout and Studio is a file path, never a pasted brand bible and never a shared chat summary.

---

## Shared-disk folder contract

Every project is a self-contained folder. Brand rules live only inside that folder. A second project never inherits the first project's cast, market lock, or quota ledger.

```
<project>/
  BIBLE.md                 human-readable brand, cast, quota, and folder lock
  STATE.json               machine-readable shot + quota ledger + session IDs
  briefs/
    YYYY-MM-DD.md          Scout daily trend brief
  episodes/
    ep01/
      episode.json         ssram drama lint input
      refs/                locked stills, sheets, 10s Video/Voice IDs
      clips/               downloaded takes
  exports/                 finished MP4s + render receipts
```

Scaffold (idempotent) with:

```bash
ssram setup ./my-studio --name my-studio --json
```

`ssram setup` creates missing directories and copies `templates/studio/BIBLE.template.md` and `templates/studio/STATE.template.json` only when those files are absent. Repeat runs never overwrite an existing `BIBLE.md` or `STATE.json`. Templates are resolved from the repo root when present, otherwise from copies embedded in the `ssram` binary, so setup works from any working directory.

`STATE.json` includes an optional session ledger:

```json
"sessions": { "scout": "", "studio": "" }
```

| Path | Writer | Reader | Rule |
| :--- | :--- | :--- | :--- |
| `BIBLE.md` | User, or Session 0 during project setup | Studio | Studio reads only the active project's `BIBLE.md`. |
| `STATE.json` | Studio after every completed shot or render; Session 0 writes `sessions.*` after spawn | Studio, Scout, User | Update immediately. Do not keep shot status or session IDs only in chat memory. |
| `briefs/YYYY-MM-DD.md` | Scout | User, then Studio after the user picks an idea | Scout never starts production. Studio never scrapes trends. |
| `episodes/` | Studio | Studio | One episode folder per drop. Lint `episode.json` before burning quota. |
| `exports/` | Studio | User | Ship-ready files only. Draft takes stay in `episodes/`. |

Secrets stay in the environment. They never go into `BIBLE.md`, `STATE.json`, briefs, or session prompts.

This Muse contract is independent of the current Grok Bot roster (Trend Scout, Persona Studio, Publisher, Stack Engineer, dr eggbot).

---

## Session 0 — Setup / Builder

**Job:** run `/setup <project_dir>`, keep the repo and knowledge base healthy, and spawn or reuse Studio + Scout.

**Wake:** on-demand. `/setup` is the project entrypoint.

**How `/setup <project_dir>` works:**

1. Invoke `ssram setup <project_dir> --json`.
2. Read `sessions[]` from the JSON payload. Then show `menu_text`: level 0 is `BUAT KONTEN` and `SIAPKAN & CEK`, then deeper codes. Existing `1A-6C` stay valid.
3. For each of `studio` and `scout`:
   - `action: "spawn"` when `existing_id` is empty — start a new Muse session with that role's `bootstrap_prompt`.
   - `action: "reuse"` when `existing_id` is already recorded — attach to that session and do not spawn a duplicate.
4. After a successful spawn, write the new session IDs into `<project_dir>/STATE.json` under `sessions.studio` and `sessions.scout`.
5. On a later `/setup` of the same folder, `ssram setup --json` returns `reuse` plus the recorded IDs, so the runtime stays idempotent.

Session 0 does not render video, write daily briefs, or keep production state only in chat.

### Anti-jobs

- Never mix into daily shot generation or quota burn.
- Never scrape trends or write `briefs/`.
- Never overwrite an existing project `BIBLE.md` or `STATE.json` during setup.
- Never paste one project's brand lock into another project's session memory.

---

## Session 1 — Studio (Pure Production Engine)

**Job:** turn an approved brief into a lint-clean episode, render, and update the ledger.

**Wake:** the bootstrap prompt returned by `ssram setup`. Stay quiet when there is no approved production task.

**Reads (per project):**

1. `<project>/BIBLE.md`
2. `<project>/STATE.json`
3. the user-picked brief path under `<project>/briefs/`
4. `docs/playbooks/` as needed

**Tools:** `ssram preset list|show|suggest`, `ssram drama lint` (11 gates + `format_mode` + `PRESET-01`), `ssram render --combo|--look`.

**After every milestone:** rewrite `<project>/STATE.json`. Chat memory is not the ledger.

### Anti-ping-pong

- Send a cross-session message ONLY when a deliverable is ready or blocked (`<= 2` lines with file path).
- Never reply with "ok" or "thanks".
- Never trigger Scout unless the user asks.

### Anti-jobs

- Never scrape trends or write daily briefs.
- Never read another project's `BIBLE.md` or `STATE.json`.
- Never burn video quota before `ssram drama lint` passes.
- Never skip the `STATE.json` update after a completed shot or render.

---

## Session 2 — Scout (Trend Radar, Research & Hook Strategy)

**Job:** trend sensing, hook strategy, and structured briefs. Stops at the brief.

**Wake:** the bootstrap prompt returned by `ssram setup`, plus on-demand research.

**Reads:** `<project>/BIBLE.md` and `<project>/STATE.json`.

**Tools:** `ssram trend`, `ssram preset suggest`.

**Writes:** `<project>/briefs/YYYY-MM-DD.md`.

**Handoff:** when a new brief file is ready, send Studio the brief **file path only**.

### Anti-ping-pong

- Send a cross-session message to Studio ONLY when a new brief file is written and ready for production (`<= 2` lines with exact brief path).
- Never reply with "ok" or "thanks".

### Anti-jobs

- Never render video or drive Google Vids / Flow production.
- Never update `STATE.json` shot status.
- Never generate episode shots or burn video quota.

---

## Spin-up checklist (new machine)

1. Clone the SSRAM7A repo, build `ssram`, run `ssram check`.
2. In Muse Session 0, run `/setup <project_dir>` (which calls `ssram setup <project_dir> --json`).
3. Spawn or reuse Studio and Scout from the JSON `sessions` plan.
4. Write the resulting session IDs into `<project_dir>/STATE.json`.
5. Scout writes `briefs/`. User picks. Studio receives the path.
6. Grok Bot content handoff uses `/workspace/ai-influencer/`, not this Muse project folder.

Playbooks for the actual craft: [`docs/playbooks/`](playbooks/). Grok Bot counterpart: [`docs/grokbot-wiring-blueprint.md`](grokbot-wiring-blueprint.md).
