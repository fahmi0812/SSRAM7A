# html-motion worker

Gratis Lokal HTML/CSS/Canvas motion graphics for SSRAM7A.

```bash
python3 workers/html-motion/render_html_motion.py --preflight
python3 workers/html-motion/render_html_motion.py --style launch --prompt "produk" --out "$SSRAM_DATA_DIR/tmp/html-motion" --json
python3 workers/html-motion/reanimate_curve.py ./reference.mp4 --out ./decompile --json
ssram render --engine html-motion --mode ugc --project ./html-motion --audio ./mix.wav --json
```

Styles: `vox`, `kurzgesagt`, `fern`, `3b1b`, `launch`.

Playwright/Chromium is used when available. If Playwright is absent the worker reports `capture_backend: pillow_svg_fallback` honestly and still encodes a 1-thread FFmpeg MP4. Frames and temp files stay in `$SSRAM_DATA_DIR/tmp` or the caller `--out` directory. Never write `/tmp`. Never commit `node_modules` or binaries.
