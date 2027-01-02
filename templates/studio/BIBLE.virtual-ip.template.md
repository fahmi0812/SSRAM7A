# BIBLE — `<project-slug>` (Virtual IP Persona)

Portable studio lock for a serialized **Virtual IP** lifestyle & outfit creator channel. Copy to `<project>/BIBLE.md` and replace placeholders. Keep secrets and personal data out of git.

Playbooks: `docs/playbooks/02-character-location-antislop.md` (Section 2.5 & 4.4), `docs/playbooks/03-ads-ugc-product-placement.md` (Section 4), `docs/playbooks/07-golden-omni-production-setup.md`. Ledger: `STATE.json`.

---

## Virtual IP Identity & Ethics Lock

| Field | Value |
| :--- | :--- |
| Project slug | `<project-slug>` |
| Persona handle | `<brand-handle>` |
| Archetype | `virtual-ip` (original adult virtual character) |
| Language | `<en \| id>` |
| Aspect | `9:16` (vertical Reels / TikTok / Shorts / FB Pro) |
| Default presets | `candid-dv-persona` (daily life) / `ccd-night-motion` (night movement) |
| Disclosure | `ai_disclosure_required: true` + affiliate disclosure when selling an item |

Hard rules:
- **Original adult virtual character only.** Never scrape, clone, or deepfake a real third-party person's face or voice without written permission.
- **Test-clip-first recast:** start only from self-shot, 3D white-mannequin (`ssram fetch-ref --silent-motion-ref`), or licensed footage; run `ssram decompile` and test `recommended_test_clip` before full generation.
- **Appearance stops the scroll; persona + ongoing life arc keeps followers.**

---

## Persona Card, Color Swatches & 5-View Turnaround

| Field | Lock |
| :--- | :--- |
| Display name & adult age | `<Name>, <24>` |
| Occupation & vibe | `<architect / coffee roaster / designer>` |
| Signature palette (4–6 hex) | `#E2B79E`, `#1D1B1A`, `#F4EFEA`, `#3C4F4A`, `#B98B56` |
| Recurring locations | `refs/loc-apartment-3q.png`, `refs/loc-cafe-3q.png`, `refs/loc-corridor-3q.png` |
| Pose spec skill | `packs/creator/skills/portrait-pose-spec/SKILL.md` |

5-view turnaround + close-up face anchor (neutral medium gray, strip incidental handheld props unless selfie):

| Asset | Path |
| :--- | :--- |
| 4K face close-up | `episodes/ep01/refs/persona-face-cu.png` |
| Full-body standing anchor (in location) | `episodes/ep01/refs/persona-standing-anchor.png` |
| 5-view turnaround (`front / 3/4 L / 3/4 R / side / back`) | `episodes/ep01/refs/persona-sheet-5view.png` |
| 10s Video/Voice ID | `episodes/ep01/refs/persona-video-id.mp4` |
| Modular outfit slot (swap clothes only) | `episodes/ep01/refs/outfit-slot-01.png` |

---

## Weekly Life-Arc & 7-Day Validation Rotation

| Day Slot | Content Pillar | Preset Combo | Goal |
| :--- | :--- | :--- | :--- |
| Mon / Thu | After-work solo lifestyle diary | `candid-dv-persona` | Save + follow depth |
| Tue / Fri | 1-item OOTD outfit showcase (3–5 poses) | `ugc-clean-daylight` | Affiliate CTR + brand proof |
| Wed | High-motion / dance / continuous-turn reel | `ccd-night-motion` | Reach + non-follower push |
| Weekend | Mini-story / weekend hobby continuity | `candid-dv-persona` | Comment & profile revisit |

Finish high-motion takes with `ssram render --combo ccd-night-motion --upscale 2k --loudnorm`.
