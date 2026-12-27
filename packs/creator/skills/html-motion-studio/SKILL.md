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
