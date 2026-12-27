---
name: ply2d-sprite-stack
description: 2.5D sprite-stack turntable from glb obj vox.
---

# ply2d-sprite-stack

MIT skill wrapping [danielwh2/ply2d](https://github.com/danielwh2/ply2d). Zero-WebGL 2.5D pixel-art sprite stacks for Menu `3D`, `3C`, `2C`, and `1C`.

## Convert

```bash
python3 workers/motion-2d/ply2d_bridge.py --demo --out "$SSRAM_DATA_DIR/tmp/ply2d"
python3 workers/motion-2d/ply2d_bridge.py --input model.glb --out "$SSRAM_DATA_DIR/tmp/ply2d"
```

When Node `>= 20` is present the bridge may call `npx ply2d convert` for `.glb` / `.obj` / `.vox` / `.aseprite`. Otherwise it runs the pure-Python 4-view orthographic visual-hull carver (`Pillow` + `NumPy`, peak RSS `< 120 MiB`, `0 B` to `/tmp`).

Outputs: horizontal slice-strip PNG, `ply2d-stack/1` JSON manifest, N-direction turntable frames.

## Anti-Rewind

Turntables rotate in one direction only (`0° -> 360°` or `0° -> 180°`). Ping-pong reversals fail `MOTION-01` / `MOTION-02`. Feed frames into `ssram render` so the run writes a SQLite `render_receipt` with real multi-track audio.

Blender / CAD `.glb` `.obj` `.vox` exports from pack `3d` (`blender-pro`) go straight into this zero-WebGL turntable. Improve Preset Visual Layer: `2.5D Sprite-Stack (ply2d)`.
