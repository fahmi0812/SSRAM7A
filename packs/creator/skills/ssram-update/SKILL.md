---
name: SSRAM Update
description: Pull, rebuild ssram, re-sync installed harnesses, refresh the trend brain.
---

# SSRAM Update

Run `ssram update`. It pulls, rebuilds `$SSRAM_DATA_DIR/bin/ssram`, updates `$HOME/.local/bin/ssram` when that file already exists, re-syncs harnesses that are already installed, and runs `ssram brain refresh`. If no harness is installed, update skips re-sync. First-time install stays `ssram install --target <harness> --pack <pack>`. Persistence Ultrathink: plan -> build -> critic -> verify.
Pack: creator. Tags: update perbarui.
