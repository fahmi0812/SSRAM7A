---
name: microdrama-studio
description: Grok Bot @studiozxz 9:16 photorealistic microdrama, Omni Bahan, anti-slop optics.
---

# microdrama-studio

Grok Bot full-box only (`muse_eligible: false`). Serialized live-action photorealistic microdrama for `@studiozxz`. Global Full English. Catalog stays `1–6` / `1A–6C`. Do not add Menu `7`.

Deep tables: `references/camera-and-prompt-vault.md`, `references/ugc-ads-and-second-brain.md`, `references/long-video.md`, `references/shorts-rules.md`.

## Format lock

- Aspect `9:16`. Target `60–90s` (hard-fail `>=180s`).
- `0–3s` hook card. Clean English-only subtitles (`clean_en_only`). No dual Indo/EN or yellow clipper captions.
- 3-character 2+1 triangle cast bible: `lead` / `foil` / `rival`, each with a wardrobe anchor and face-locked ref.
- Max **2 characters per Omni shot**. Keep **75–80%** solo close-up / medium (hard floor 70%).
- Scaffold with `ssram drama init <dir> --brand studiozxz`. New scaffolds are `strict_v2`.

## 6-step Higgsfield production pipeline

1. **Script** — 4-part `drama_arc`: hook_peak, context_trope, escalation_twist, cliffhanger.
2. **Assets** — Location 4-check still; Character 3-panel + neck-crop full-body + 10s Video/Voice ID; lock any prop that appears in **>2 shots** (`@prop` + owner).
3. **@Elements** — bind `@character`, `@location`, `@prop` before any clip prompt.
4. **Shot list** — Line-1 `Size + Angle + Lens` plus timing budget. Direct with `emotional_subtext`, never facial-muscle coordinates.
5. **480p draft takes + prompt repair loop** — diagnose, rewrite, regenerate. Do not upscale a broken take.
6. **Post** — SFX, then music with a K-drama **dead-stop** on the climax shot, then **1 film LUT**, then selective 1080p/4K upscale.

## 3-level slop diagnostic (fix bottom-up)

1. **Integrity** — physics, morphing, extra fingers, melting faces.
2. **Logic** — continuity, injuries, eyelines, props, wardrobe, 180-degree reverse.
3. **Cinema** — acting, framing, lighting, lens. Never start at Cinema while Integrity or Logic is broken.

## Stills sourcing (never Vids Buat gambar)

Google Vids **`Buat gambar`** is text-to-image only: no model picker and no reference-image upload. Do not generate face-locked character sheets or 4-season lookbooks there.

Source stills externally:

1. CC0 AI Pose Gallery: `/portraits` for female leads, `/characters` for rare male leads.
2. Face-locked 4-season lookbooks (spring/summer/autumn/winter) with wardrobe anchors.
3. Keep architecture off the torso. Prefer organic backgrounds or distant bokeh pillars.
4. ~70% of video quality comes from the location still. Lock motivated light, one anchor object, three-quarter angle, and a 180 reverse.

## Google Vids Omni Bahan

Use **`Klip video AI → Bahan (Omni)`** only:

- Max **6** reference images.
- `9:16`, `720p`/`1080p`, `10s` clips, ~500s promo quota.
- Upload the face-locked stills. Restate character, wardrobe, lens, light, and location in every clip prompt.

`--provider google-browser --browser-app google-vids`. Cost class: `Gratis Kuota Harian/Promo (Browser)`.

## 11-gate lint (fail closed)

Run **`ssram drama lint episode.json`** BEFORE burning quota.

1. **OPTICS-01** Single-lens vanishing point: `35mm film, 50mm or 85mm prime, f/1.8–f/2.8, eye-level, single-point perspective, level horizon`. No `<28mm` / wide-angle / fisheye on interiors or portraits. No balcony railing, iron railing, stone staircase, checkered tile, tile grid, or large mirror cutting the subject unless `shallow_dof_override` plus `f/1.8–f/2.0` bokeh.
2. **OPTICS-02** Golden ratio / Fibonacci / rule of thirds / off-center / foreground-midground-background. No centered mugshot.
3. **OPTICS-03** One key-light direction (e.g. upper-left) plus matching shadow vector and the same catchlight clock-position in both eyes. No “lighting from all sides”.
4. **OPTICS-04** Omni clips: slow-in / slow-out easing and **max 1 camera axis** (`locked tripod`, `straight dolly-in`, `gentle pan`, `subtle handheld micro-breathe`). No 360 orbit, swooping drone, free 3D camera, constant speed, or linear pan.
5. **MICRODRAMA-01..03** 9:16 / 60–90s / hook / `clean_en_only`; max 2 chars per Omni shot + >=70% solo; Instagram AI Info.
6. **LOC-01** 4-check location: `ref_image`, `motivated_light`, `anchor_object`, `three_quarter_angle`, `reverse_180_ref`.
7. **ASSET-01** Props in >2 shots need locked `ref_image` + `owner`. Prefer 3-panel dark-gray sheets with neck-crop + 10s Video/Voice ID.
8. **PROMPT-01** Line-1 Size + Angle + Lens. Ban facial-muscle micromanagement and the 6 image slop tells.
9. **DRAMA-04** 4-part `drama_arc` plus `music_dead_stop_shot` pointing at a real shot id.

Legacy pre-v2 manifests still lint: missing v2 locks warn. `strict_v2: true` fail-closes those locks. Muscle cues and slop tells always fail.

## 30-second visual QC (every still + key video frame)

1. Vanishing-point line test (10s): 2–3 parallel lines must meet at one point on one horizon. Split railings/stairs = REJECT.
2. Horizon-to-eye-line (5s): eye-level horizon sits on the eyes. Ocean vs table split = REJECT.
3. Shadow vector (8s): nose, chin, collar, floor shadows share one opposite vector from the key.
4. Eye catchlight (7s): same clock position in both eyes. No ghost reflections.

## Finish and ship

Download Omni MP4s into `clips/`, then `ssram render --engine ai-video`. The assembler uses every clip in order, honors `edit.json` trims, keeps native clip audio unless `--audio`/`mix.wav` is set, and burns `--subtitles`. Delivery is `1080x1920` `30 fps` AAC `48 kHz`. Fail closed without real or native audio.

Mandatory since Dec 2, 2026: set `ai_disclosure_required: true` and toggle Instagram **AI Info** on photorealistic AI uploads or the episode loses Explore/Reels non-follower reach.

```bash
ssram drama init ./ep1 --brand studiozxz
ssram drama lint ./ep1/episode.json
ssram render --engine ai-video --provider google-browser --browser-app google-vids --browser-finish hybrid --mode ugc --project ./ep1 --audio ./ep1/mix.wav --json
```
