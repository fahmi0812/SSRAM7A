---
name: browser-video-studio
description: Synced Flow/Vids browser video for Muse and Grok Bot.
---

# browser-video-studio

Muse + Grok Bot. Activate only after Step 0 and Sub-Menu `1A–5C` when the user picks `Engine: ai-video` then `Provider: google-browser`. Catalog stays `1–6` / `1A–6C`. Do not add Menu `7`.

## 1-line target choice

Ask: `1. Browser Laptop (Extension)` vs `2. Browser VM`. Default to Extension when a personal `@gmail.com` is already signed in on the laptop. VM is background execution.

```bash
ssram start --setup text --menu 1A --engine ai-video --provider google-browser --browser-app google-flow --browser-target extension --browser-finish hybrid
```

## Apps

- `--browser-app google-flow` — `https://labs.google/fx/tools/flow`. 50 free credits/day = 5x Veo 3.1 Lite 8s 720p.
- `--browser-app google-vids` — `https://vids.new` / `https://docs.google.com/videos/`. ~500s promo quota plus templates/avatars/captions.

Cost class: `Gratis Kuota Harian/Promo (Browser)`. State it before generating.

## Google Vids Reality Split (verified)

- **`Buat gambar`**: text-to-image only. No model picker and no reference-image upload. Do not make face-locked character sheets or lookbooks here; generate those stills externally.
- **`Klip video AI → Bahan (Omni)`**: up to **6** reference images, `9:16`, `720p`/`1080p`, `10s` clips, ~500s promo quota. Upload external face-locked stills. Max 2 characters per Omni shot.

## Account and lock guardrail

If Google Vids shows `Upgrade to use now` on AI Video/Avatar (common on campus/managed Workspace such as `@mahasiswa.pcr.ac.id`), stop. Tell the user immediately to switch to a personal `@gmail.com`, or fall back to `google-flow` / local `html-motion` / `motion-2d`. Do not click dead buttons in a loop.

## Flow peak-hour guardrail

If running `google-flow` on a free account during `21:00–00:00 WIB` (`14:00–17:00 UTC`), warn about peak throttling before generating.

## Hybrid finishing rule (default)

`--browser-finish hybrid`: generate and download hero MP4 clips into `clips/`, then close with `ssram render --engine ai-video --provider google-browser --browser-finish hybrid`. The assembler concatenates every clip, keeps native audio unless a mix is passed, and honors `--subtitles` / `--bgm`. Preserve anti-rewind `MOTION-01` / `MOTION-02`, `-16 LUFS`, and SQLite `render_receipt`. Fail closed without real or native audio. Delivery `1080x1920` `30 fps` `48 kHz`. TMPDIR=`$SSRAM_DATA_DIR/tmp`. 0 B to `/tmp`. Forbidden SFX: whoosh, glitch, bass_drop.

`--browser-finish full-vids` only when the user explicitly wants full Google Vids template editing. Export MP4/GIF from Vids, still record receipt/checks cleanly.

Do not write ad-hoc `render_*.py` or raw ffmpeg bypasses.
