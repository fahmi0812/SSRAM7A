# motion-2d worker

2D / 2.5D Animation Studio for SSRAM menu `3A`–`3D`.

- `3A` Stickman Explainer FK-rig
- `3B` Storytime / Sketsa 2D
- `3C` Motion Infographic
- `3D` 2.5D Showcase (parallax cards + optional Blender stub)

The Go core never rasterizes frames. `ssram make kartun --render` and `ssram motion render` invoke this worker.

## Requirements

```bash
python3 -m pip install pillow
sudo apt-get install -y ffmpeg
```

Keep `TMPDIR=$SSRAM_DATA_DIR/tmp`. Renders use 1-thread FFmpeg and must stay under 235 MiB RSS. `zoompan` is forbidden.

## Commands

```bash
python3 workers/motion-2d/harness.py --health
python3 workers/motion-2d/lint.py path/to/timeline.json
python3 workers/motion-2d/harness.py --preview --mode 3A --prompt "stickman explainer"
python3 workers/motion-2d/harness.py --demo --mode 3A --out "$SSRAM_DATA_DIR/tmp/motion-demo"
python3 -m unittest discover -s workers/motion-2d/tests -q
```

## 5 gates

1. Schema and declarative timeline lint
2. FK joint continuity (`|dist(parent, child) - bone_len| < 1e-4`) and viewport bounds
3. Audio / viseme alignment and silence floor
4. Motion-comfort pacing (dialogue `>= 2.0s`, no teleport, no shake on calm dialogue)
5. Frame sequence → 1-thread FFmpeg MP4 + contact sheet + ffprobe
