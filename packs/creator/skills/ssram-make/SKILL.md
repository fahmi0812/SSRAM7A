---
name: SSRAM Make
description: Make ugc komik kartun remake clip sosmed. Kartun uses motion-2d.
---

# SSRAM Make

Official workflow: `ssram make` (`new`) -> storyboard/cels -> `ssram render --mode <komik|ugc|remake|clip|kartun> --project <dir>` -> video_qa + ANTI_REWIND (`MOTION-01`/`MOTION-02`) -> `ssram pstack verify --output <mp4>` -> `ssram ship --output <mp4>`.

`komik|ugc|remake|clip` render through `engines/studio/`. `kartun` renders through `workers/motion-2d/`. Both emit a SQLite `render_receipt` only after `video_qa` and anti-rewind pass.

Never write ad-hoc render scripts (`render_*.py`, `build_video.py`, raw `ffmpeg` bypass). Never ping-pong poses `A-B-A-B` (`0.22s`). Every shot uses monotonic forward progression `prep -> action -> peak -> settle`, pose hold `>= 0.55s`, and smooth forward cross-dissolve `0.22-0.30s`.

Persistence Ultrathink: plan -> build -> critic -> verify.
Pack: creator. Tags: buat ugc komik remake clip sosmed.
