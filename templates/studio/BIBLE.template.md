# BIBLE — `<project-slug>`

Generic studio lock for one project. Copy this file to `<project>/BIBLE.md` and fill the placeholders. Keep secrets and personal data out of git.

Playbooks: `docs/playbooks/`. Muse sessions: `docs/muse-multi-session-wiring.md`. Grok Bot content pipeline: `/workspace/ai-influencer/` as described in `docs/grokbot-wiring-blueprint.md`. Ledger: `STATE.json` (from `templates/studio/STATE.template.json`).

---

## Brand Identity & Market Lock

| Field | Value |
| :--- | :--- |
| Project slug | `<project-slug>` |
| Brand / handle | `<brand-handle>` |
| Language | `<en \| id>` |
| Subtitle mode | `<clean_en_only \| clean_id_only>` |
| Aspect | `9:16` |
| Target duration | `60–90s` (hard-fail `>=180s`) |
| Market lock | `<primary market, e.g. US English short drama>` |
| Platforms | `<IG Reels, TikTok, YT Shorts>` |
| Visual lock | photoreal microdrama; one film LUT in post |
| Disclosure | `ai_disclosure_required: true` on photoreal uploads |

Rules:

- One project, one brand lock. Do not reuse another project's cast, wardrobe, or market notes.
- Muse Studio reads this file for the active project only.
- Change a lock here first, then update `STATE.json`. Do not keep the live lock only in chat.

---

## Locked Cast 2+1 Triangle paths

Three roles only: `lead` / `foil` / `rival`. Each role needs a wardrobe anchor, a face-locked still, a 3-panel sheet, and a 10s Video/Voice ID.

| Role | Character id | Display name | Wardrobe anchor | Face ref | 3-panel sheet | Neck-crop full body | 10s Video/Voice ID |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| lead | `<lead-id>` | `<Lead Name>` | `<wardrobe>` | `episodes/ep01/refs/<lead-id>-face.png` | `episodes/ep01/refs/<lead-id>-sheet-3panel.png` | `true` | `episodes/ep01/refs/<lead-id>-video-id.mp4` |
| foil | `<foil-id>` | `<Foil Name>` | `<wardrobe>` | `episodes/ep01/refs/<foil-id>-face.png` | `episodes/ep01/refs/<foil-id>-sheet-3panel.png` | `true` | `episodes/ep01/refs/<foil-id>-video-id.mp4` |
| rival | `<rival-id>` | `<Rival Name>` | `<wardrobe>` | `episodes/ep01/refs/<rival-id>-face.png` | `episodes/ep01/refs/<rival-id>-sheet-3panel.png` | `true` | `episodes/ep01/refs/<rival-id>-video-id.mp4` |

Location lock (4 checks) lives beside the cast:

| Location id | 3/4 still | 180° reverse | Motivated light | Anchor object |
| :--- | :--- | :--- | :--- | :--- |
| `<location-id>` | `episodes/ep01/refs/<location-id>-three-quarter.png` | `episodes/ep01/refs/<location-id>-reverse-180.png` | `<window / practical key>` | `<table / sofa / desk>` |

Any prop that appears in more than 2 shots gets a locked still and an owner (`lead` / `foil` / `rival`).

---

## Verified Render Split & Quotas

Google Vids split (do not mix the two tools):

- `Buat gambar` is text-only. No model picker. No reference-image upload. Do not use it for face-locked sheets.
- `Klip video AI → Bahan (Omni)` accepts up to 6 reference images, `9:16`, `720p`/`1080p`, `10s` clips.

| Field | Value |
| :--- | :--- |
| Google account | `<your-google-account@gmail.com>` |
| Vids URL | `https://vids.new` |
| Flow URL | `https://labs.google/fx/tools/flow` |
| Omni clip | `10s`, max `6` refs, `9:16` |
| Vids promo quota | `~480–500s` (confirm on the signed-in account) |
| Flow daily credits | `50` (= 5x Veo 3.1 Lite) |
| Default finish | hybrid: download hero MP4s into `episodes/ep01/clips/`, then `ssram render` |
| Lint gate | `ssram drama lint episodes/ep01/episode.json` before any quota burn |

Cost class before paid generation: `Gratis Lokal` | `Gratis Kuota Harian/Promo` | `Gratis Kuota Harian/Promo (Browser)` | `Kredit API`.

Record remaining quota in `STATE.json` after every completed shot or render. Never store passwords, cookies, or API tokens in this bible.

---

## Shared Folder Contract

```
<project>/
  BIBLE.md
  STATE.json
  briefs/YYYY-MM-DD.md
  episodes/ep01/episode.json
  episodes/ep01/refs/
  episodes/ep01/clips/
  exports/
```

| Path | Owner |
| :--- | :--- |
| `BIBLE.md` | project lock |
| `STATE.json` | Muse Studio shot + quota ledger |
| `briefs/` | Muse Scout daily briefs |
| `episodes/` | Muse Studio production |
| `exports/` | finished deliverables |

Handoff from scout to studio is the brief file path. Production never starts from a pasted trend dump.
