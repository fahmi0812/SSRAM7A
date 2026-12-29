---
name: google-video-studio
description: Grok Bot Google Omni/Veo/Flow hybrid video + SSRAM render. Cost-transparent.
---

# google-video-studio

Grok Bot only. Multi-provider `ai-video` for Google clips. Always finish with `ssram render`. Muse budgets stay untouched.

## Cost classes (say one before generating)

- `Gratis Lokal` — html-motion, motion-2d, photo-motion, local FFmpeg.
- `Gratis Kuota Harian/Promo` — `--provider google-flow-free`. Google Flow 50 credits/day (about 5 Veo 3.1 Lite clips) plus Google Vids 25 free AI videos promo through 2027-01-31.
- `Kredit API` — `--provider google-omni` (`gemini-omni-1.2-flash`, `$0.07/s` 720p, `GEMINI_API_KEY`) or `--provider google-veo` (Vertex `veo-3.1-generate-001` / lite, `$0.05–$0.40/s` or GCP `$300` Free Trial). ElevenLabs remains `--provider elevenlabs`.

Never launch Omni/Veo/ElevenLabs generation without naming the cost class. If the user did not approve spend, stay on `Gratis Lokal` or `Gratis Kuota Harian/Promo`.

## Hybrid Hero Shot + Local Studio

Rival paid studios by spending Google quota or API credit only on 2–3 cinematic hero shots / 3s hooks (for the 0–3s beat map, 7 hook archetypes, timing/safe-zone specs, 8-point QA gate, and 0-credit rescue, see `docs/playbooks/08-reels-post-launch-diagnostics.md` §4.1–§4.2). Stitch the rest with local `html-motion`, `motion-2d`, kinetic captions, and Remake Viral Audio.

1. `ssram brain seed` and avoid the default pick.
2. Draft hero shots at 360p (`google-omni`) or import Flow/Vids MP4s into `clips/`.
3. Fill B-roll, diagrams, captions, and product UI with `html-motion` / `motion-2d`.
4. Viral remake: `ssram fetch-ref` then `reference_audio` / `sync_for_platform` / `original_3layer`.
5. `ssram render --engine ai-video --provider <id>`. Uses every `clips/*.mp4` in name order, or `edit.json` trims. Native clip audio is kept when no mix/`--audio` is passed. `--subtitles` and `--bgm` are applied. Fail closed without real or native audio. Delivery `1080x1920` `30 fps` `48 kHz`. Anti-rewind `MOTION-01` / `MOTION-02`. `-16 LUFS`. SQLite `render_receipt`. Writes `render.otio`.

## Prompting discipline

- Every clip prompt restates character, wardrobe, lighting, and location. Do not rely on the previous shot.
- Exactly 1 explicit camera move per clip (`slow push-in`, `locked-off`, `orbit left`). No stacked moves.
- Continuity: First+Last Frame and up to 3 Reference Asset Images on Veo; Omni reference images / multi-turn edit (`Keep everything else the same`).
- Draft 360p first. Upscale to 1080p/4K only after the take is approved.
- Cost-per-shot math before generate: Omni 720p ≈ `$0.07 × seconds`; Veo from `$0.05/s` lite to `$0.40/s` cinematic.

```bash
python3 workers/google-video/generate.py --dry-run --provider google-omni --prompt "..." --duration 8 --resolution 360p --project ./spot
python3 workers/google-video/generate.py --provider google-omni --prompt "..." --project ./spot
ssram render --engine ai-video --provider google-omni --mode ugc --project ./spot --audio ./mix.wav --json
```

Dead Veo preview IDs (`veo-2.0-*`, `veo-3.0-*`, `veo-3.1-generate-preview`) are rejected on the Gemini Developer API. Use `gemini-omni-1.2-flash` or `--provider google-veo`.

## Free-tier notes

- Google Flow: 50 credits/day, refresh 24h after first generation, unused credits expire. Non-subscribers may be throttled 21:00–00:00 WIB / 14:00–17:00 UTC.
- Google Vids: 25 free AI videos promo through 2027-01-31. If a campus/Workspace domain locks AI Video/Avatar, use a personal `@gmail.com`.
- Download Flow/Vids MP4s yourself into `clips/`. Do not scrape Flow/Vids UIs. Optional official MCP: `mcp-veo-go` / `mcp-lyria-go` (opt-in, Vertex AI).

Do not write ad-hoc `render_*.py` or raw ffmpeg bypasses. TMPDIR=`$SSRAM_DATA_DIR/tmp`. 0 B to `/tmp`.
