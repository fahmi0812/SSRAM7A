---
name: SSRAM Make
description: Make ugc komik kartun remake clip sosmed. Kartun uses motion-2d.
---

# SSRAM Make

Official workflow: `ssram make` (`new`) -> storyboard/cels -> `ssram render --mode <komik|ugc|remake|clip|kartun> --project <dir>` -> video_qa + ANTI_REWIND (`MOTION-01`/`MOTION-02`) -> `ssram pstack verify --output <mp4>` -> `ssram ship --output <mp4>`.

`komik|ugc|remake|clip` render through `engines/studio/`. `kartun` renders through `workers/motion-2d/`. Both emit a SQLite `render_receipt` only after `video_qa` and anti-rewind pass. `--pipeline --pick <id>` writes `persona/<id>/` and queues `queue/<id>/` only when those gates pass.

Never write ad-hoc render scripts (`render_*.py`, `build_video.py`, raw `ffmpeg` bypass). Never ping-pong poses `A-B-A-B` (`0.22s`). Every shot uses monotonic forward progression `prep -> action -> peak -> settle`, pose hold `>= 0.55s`, and smooth forward cross-dissolve `0.22-0.30s`.

## Remake audio

Always try `ssram fetch-ref <url>` first for IG/TikTok/YT links. If the URL is blocked, private, or login-walled, tell the user honestly and ask for the MP4. Never silently swap, invent, or replace the viral soundtrack.

Then offer the 3 Remake audio options and honor the user's pick. Do not unilaterally refuse trending/viral reference audio.

When the reference audio came from a third-party URL, the default is `sync_for_platform`: muted upload plus `sound_link.txt` so the sound can be picked in-app. Embedding that URL audio requires `--audio-rights own`, `--audio-rights licensed`, or `--audio-rights reuse_accept_risk`. `reuse_accept_risk` embeds the source audio and prints one warning: Content ID / copyright mute or claim risk, and adding the sound in-app at upload is safer.

1. `reference_audio` — Pakai Sound Viral Referensi (`ssram render --audio-mode reference_audio --reference-audio <wav> --audio-rights own|licensed|reuse_accept_risk`)
2. `sync_for_platform` — Sinkron Beat + Use Audio IG/TikTok (`--audio-mode sync_for_platform --reference-audio <wav>`; emits preview + upload master + `sound_link.txt`)
3. `original_3layer` — Audio Baru 3-Layer Original (existing multi-track / procedural BGM)

Local MP4s use the same `ssram fetch-ref <local_video_path>` contract (`reference_audio.wav` + `ref_meta.json`). `ssram decompile` also writes `reference_audio.wav` beside `VIDEO.md` when the source has audio.

Persistence Ultrathink: plan -> build -> critic -> verify.
Pack: creator. Tags: buat ugc komik remake clip sosmed.
