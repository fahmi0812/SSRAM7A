---
name: visualize-explainer
description: Interactive explainer, 3D cutaway, diagram, PR diff.
---

# visualize-explainer

MIT skill wrapping [Aaryan1524/Visualize](https://github.com/Aaryan1524/Visualize). Route with `ssram route "visualize explainer"`.

## Engine routing

- **Engine A** — Volumetric 3D CAD cutaway (WebGL). Use when the subject has a body: machine, product, organ, vehicle. Show the idea happening inside a recognizable object.
- **Engine C** — Braun/Rams tactile interactive diagram. Use for quantitative instruments, topology, or a process with labeled controls.
- **Visual PR/Diff** — `codebase.mjs` on an authorized local repo. Pin exact base/head. Never run the target. Menu `4` uses this path.
- Menu `6` `/riset` uses Interactive explainer mode.

## Evidence V2 hash-pinning

1. Save each source excerpt under `$SSRAM_DATA_DIR/tmp/visualize/.sources/<id>.txt`.
2. Pin `sha256` of those bytes before writing claims.
3. Every number lists origin: source passage, calculation, or "chosen".
4. Recheck hashes after any source edit. Changed bytes void the previous review.

## Runtime

```bash
workers/visualize/run.sh --preflight
workers/visualize/run.sh --topic "how a zipper works" --out "$SSRAM_DATA_DIR/tmp/visualize"
```

Full Mode needs Node `>= 24` and Chromium, then bootstraps Visualize into `$SSRAM_DATA_DIR/tools/visualize`. Otherwise Honest Lite Offline: `mode: lite_offline`, `chromium_qa: false`. Never fake a Chromium QA pass. Lite still writes a standalone HTML diagram that follows the same Evidence V2 hash-pinning contract. Zero `/tmp` writes. Zero committed `node_modules`.
