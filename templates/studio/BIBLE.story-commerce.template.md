# BIBLE — `<project-slug>` (Audio-First Story-Commerce)

Portable studio lock for a **2–3 minute narrated story-commerce** channel (folk tales, family/moral twists, evergreen affiliate & showcase commerce). Copy to `<project>/BIBLE.md` and replace placeholders.

Playbooks: `docs/playbooks/03-ads-ugc-product-placement.md` (Section 4.1), `docs/playbooks/07-golden-omni-production-setup.md`. Ledger: `STATE.json`.

---

## Format & Commerce Lock

| Field | Value |
| :--- | :--- |
| Project slug | `<project-slug>` |
| Brand / handle | `<brand-handle>` |
| Archetype | `story-commerce` |
| Language | `<id \| en>` |
| Aspect | `9:16` |
| Target runtime | `120–180s` (2–3 min narrated story) |
| Hero SKU rule | **Strictly 1 hero product per video**, woven into character life |
| Disclosure | Mandatory bilingual AI label + affiliate/showcase disclosure; zero exaggerated health/medical claims |
| Platforms | FB Pro Reels, TikTok Showcase, Shopee Affiliate, IG Reels, YT Shorts |

---

## Audio-First Production Pipeline (Commercial-Safe Native SSRAM7A)

1. **Script:** `0–3s` sharp suspense hook + **conflict/twist every `~30s`** + poetic justice payoff + organic hero SKU moment.
2. **Voice first:** Generate narration WAV and export word timings (`.json` / `.srt` / `.vtt`).
3. **Time-locked storyboard:** Run:
   ```bash
   ssram story-plan --word-timings ./episodes/ep01/vo.srt \
     --product "<Hero SKU>" --subtheme "<subtheme>" --out ./episodes/ep01 --json
   ```
4. **Render & NLE handoff:** Run `ssram render --mode ugc --project ./episodes/ep01 --audio ./episodes/ep01/vo.wav --word-timings ./episodes/ep01/vo.srt --loudnorm --json` (writes `render.otio` for Kdenlive / DaVinci Resolve).

---

## 3-Point Human QA Gate (Before Export)

Every episode must pass all three checks before publishing:
1. **Story logic:** zero plot holes or broken cause-and-effect.
2. **Character continuity:** zero cross-shot face or wardrobe drift.
3. **Commerce fit:** product feels earned inside the character's life, not a bolted-on ad read.

---

## 7-Day Sub-Theme Matrix & Reverse-SKU Scaling

Publish **2–3 videos/day for 7 days** across 4–5 sub-themes (e.g., family conflict, rural legend, historical mystery, moral karma, everyday wisdom). Track completion rate, comments, profile visits, showcase CTR, and orders:
- Expand the top sub-theme into a **30-episode series**.
- Reverse-design new stories around the highest-converting hero SKU.
