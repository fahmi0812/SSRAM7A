---
name: elevenlabs-creative-ssram
description: Grok Bot ElevenLabs Creative Studio + SSRAM render. Credit-transparent.
---

# elevenlabs-creative-ssram

Grok Bot only. Combine SSRAM7A (`internal/brain`, `ssram fetch-ref`, `ssram decompile`, `ssram render`) with the `user-Elevenlabs` Creative Studio MCP.

## Credit transparency

Before any paid generation, state the cost class:

- `Gratis Lokal` — html-motion, motion-2d, photo-motion, local FFmpeg, fetch-ref, decompile, brain.
- `Pakai Kredit ElevenLabs` — Creative Flows, Templates, Video, Image, Voice, Music, SFX.

Never launch `GenerateVideo`, `GenerateImage`, Eleven Music, Sound Effects, or talking-avatar / lip-sync jobs without saying `Pakai Kredit ElevenLabs` first. If the user did not approve credits, stay on `Gratis Lokal`.

## MCP map (`user-Elevenlabs`)

- Flows: `creative_add_flow_node`, `creative_connect_flow_nodes`, `creative_create_flow`
- Brand: `creative_create_brand_kit`
- Voice: `voices_list_mine`, TTS
- Audio: Eleven Music, Sound Effects
- Picture / motion: Video, Image, Templates
- Native Grok Bot: `GenerateImage`, `GenerateVideo` (also `Pakai Kredit ElevenLabs`)

## SSRAM path

1. `ssram brain seed` then avoid the default pick.
2. Viral remake: `ssram fetch-ref <url|mp4>` then offer `reference_audio` / `sync_for_platform` / `original_3layer`.
3. Optional `ssram decompile`.
4. Engine `ai-video` for real clips, hooks, templates, avatars, UGC. Put generated clips in the project `clips/` dir.
5. Always finish with `ssram render --engine ai-video`. All `clips/*.mp4` are assembled in order. Pass `--audio` only when replacing native clip audio. `--subtitles` and `--bgm` are honored. Fail closed without real or native audio. Anti-rewind `MOTION-01` / `MOTION-02`. Receipt required.

Do not write ad-hoc `render_*.py` or raw ffmpeg bypasses. TMPDIR=`$SSRAM_DATA_DIR/tmp`. 0 B to `/tmp`.
