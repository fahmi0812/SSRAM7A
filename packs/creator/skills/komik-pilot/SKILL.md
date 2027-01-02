---
name: Komik Pilot
description: Mode 2A voiced comic pilot 8-12 shots.
---

# Komik Pilot

Official workflow: `ssram make komik` -> storyboard/cels -> `ssram render --mode komik --project <dir> --audio <mix.wav> --output <out.mp4>` -> video_qa + ANTI_REWIND (`MOTION-01`/`MOTION-02`) -> `ssram pstack verify --output <mp4>` -> `ssram ship --output <mp4>`.

Story-commerce comic: plan panels from the VO timeline (`ssram story-plan`). One product, woven into the story.

Never write ad-hoc render scripts (`render_*.py`, `build_video.py`, raw `ffmpeg` bypass). Always render via `ssram render` (`engines/studio/`), which writes a SQLite `render_receipt` required by verify and ship.

Real audio is required. `storyboard.json` fields: `audio`/`master_audio`, per-shot `dialogue_audio`/`tts`/`audio`, `ambience`, `bgm`, `sfx` (`path`,`at_sec`/`offset_sec`,`volume`), `subtitles`. CLI: `--audio` `--ambience` `--bgm` `--subtitles`. Forbidden SFX: whoosh/glitch/bass_drop. `--allow-placeholder-audio` is visual-only tests.

Never ping-pong poses `A-B-A-B` (`0.22s`). Every shot uses monotonic forward progression `prep -> action -> peak -> settle`, pose hold `>= 0.55s`, and smooth forward cross-dissolve `0.22-0.30s`. `allow_cyclic: true` is only for non-dialogue action loops.

Persistence Ultrathink: plan -> build -> critic -> verify.
Pack: creator. Tags: komik pilot episode 2A.
