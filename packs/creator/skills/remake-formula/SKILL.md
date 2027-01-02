---
name: Remake Formula
description: Mode 4A bedah formula then remake.
---

# Remake Formula

Run `ssram make`. Persistence Ultrathink: plan -> build -> critic -> verify.
Pack: creator. Tags: remake viral formula 4A.

Use public videos as structure and camera reference. Do not clone a real person's face or voice. Fictional or original characters only.

## 1:1 replicate

1. Measure source resolution, fps, exact duration, and cut points (`ssram decompile`).
2. Read composition on a 10% grid.
3. Lock the first frame: hair, outfit, composition. When swapping a person, keep the source outfit; swap face and hair only.
4. Align action phase per second. Keep the same duration; retime if the take runs fast.
5. Split clips longer than 10 s at cuts. Continue the next segment from the previous tail frame.
6. Mux source audio only with the remake audio rights path in `ssram-make`.
7. Deliver the final plus a side-by-side compare. Acceptance: face, outfit, action phase, music. Rework only the failing dimension at the named second.

Don't try: long dialogue, complex group dance over 20 s, large mirrors plus hand magic, native 4K60 commercial. Model ceiling is about 720p/24 fps; upscale in post. ASCII-only upload filenames.

Template path: break the source into scene, composition, lighting, action rhythm. Swap character. Generate from the locked first frame. Concatenate in order.

## Dance one-take

Standing full-body anchor (same face, same outfit) plus the original portrait. Side/back refs help turns. Strip audio from the motion reference (`ssram fetch-ref --silent-motion-ref`). Prompt continuous rotation, physics, and a handheld follow path. Run a 3 s test before the full 15 s. Optional post: 2K upscale, then 24 to 60 fps interpolation.

Details: `references/replicate.md`, `references/dance.md`. Sources: `references/sources.md`.
