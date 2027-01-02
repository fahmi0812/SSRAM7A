---
name: html-motion-studio
description: Grok Bot html-motion launch films and Vox/Kurzgesagt/Fern/3b1b explainers.
---

# html-motion-studio

Grok Bot only. `Gratis Lokal` HTML/CSS/GSAP/Canvas motion graphics via `workers/html-motion/`.

## When to use

- Kinetic product launch films (`--style launch`)
- Explainers: `vox`, `kurzgesagt`, `fern`, `3b1b`
- Motion-curve cloning with `reanimate_curve.py` after `ssram decompile`

Not the default photo slideshow. On grokbot, pick an engine explicitly: `ai-video` | `html-motion` | `motion-2d` | `photo-motion`.

## Film path

Quick mode: promo, explainer, data viz under about 3 minutes. Film mode: roadmap, script, style frame, animatic, then render.

Approve the style frame at final quality before later frames. Approve the animatic before the full render. Every frame is a pure function of time. Motion starts in the first 2 s. Review on a contact sheet. Export 16:9, 9:16, and 1:1. Extra looks: claymation, paper collage, ink, pastel picture book. Named UI transitions live in `references/film-path.md`. Silent draft with caption timing before voice.

Sources: `references/sources.md`.

## Render

```bash
python3 workers/html-motion/render_html_motion.py --preflight
python3 workers/html-motion/render_html_motion.py --style vox --prompt "<topic>" --out "$SSRAM_DATA_DIR/tmp/html-motion" --json
ssram render --engine html-motion --mode ugc --project <dir> --audio <wav> --json
```

`--preflight` reports Playwright/Chromium honestly. If Playwright is missing, the worker uses the Pillow/SVG fallback and says so. Never claim a Chromium capture that did not run.

## Reanimate

```bash
ssram decompile ./reference.mp4 --out ./decompile --mode remake
python3 workers/html-motion/reanimate_curve.py ./reference.mp4 --out ./decompile --json
```

`motion_curves.json` records easing (`ease-out`, `spring`, `linear`, `snap`) from centroid/luma/edge deltas. No optical flow.

## Gates

Mux real audio through `ssram render`. Fail closed without audio. Anti-rewind `MOTION-01` / `MOTION-02`. 1-thread FFmpeg. SQLite `render_receipt`. TMPDIR=`$SSRAM_DATA_DIR/tmp`. 0 B to `/tmp`. No `node_modules` in git.
