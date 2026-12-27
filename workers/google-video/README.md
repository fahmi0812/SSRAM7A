# google-video worker

Official `google-genai` Python SDK worker for SSRAM7A `--engine ai-video`.

Zero vendored binaries. Install the SDK only when you generate:

```bash
python3 -m pip install google-genai
```

## Cost classes

State one of these before any paid generation:

- `Gratis Lokal` — html-motion / motion-2d / photo-motion
- `Gratis Kuota Harian/Promo` — `--provider google-flow-free` (Flow 50 credits/day, Vids 25 promo through 2027-01-31)
- `Kredit API` — `--provider google-omni` (`$0.07/s` 720p) or `--provider google-veo` (`$0.05–$0.40/s`)

## Dry-run (CI / offline)

```bash
python3 workers/google-video/generate.py --dry-run --provider google-omni \
  --prompt "3s hook of a ceramic cup on oak, slow push-in, morning window light" \
  --duration 8 --resolution 360p --aspect-ratio 9:16 --project ./ai-video
python3 workers/google-video/generate.py --dry-run --provider google-veo \
  --prompt "cinematic product orbit" --duration 8 --aspect-ratio 16:9 --lite
python3 workers/google-video/generate.py --health
```

`--dry-run` prints the validated payload, model, estimated USD, and target `clips/` path. It never calls the network.

## Live generate, then always `ssram render`

```bash
export GEMINI_API_KEY=...   # google-omni
python3 workers/google-video/generate.py --provider google-omni --prompt "..." --project ./ai-video
ssram render --engine ai-video --provider google-omni --mode ugc --project ./ai-video --audio ./mix.wav --json
```

Vertex AI (`--provider google-veo`) needs `GOOGLE_CLOUD_PROJECT` (and usually `GOOGLE_CLOUD_LOCATION=global`). GCP `$300` Free Trial can cover early Veo spend.

Google Flow / Vids: download the MP4 yourself into `clips/`. This worker does not scrape Flow or Vids UIs.

## Dead-endpoint guardrail

Veo preview IDs (`veo-2.0-*`, `veo-3.0-*`, `veo-3.1-generate-preview`) were shut down on the Gemini Developer API on 2026-10-22. The worker rejects them and redirects to `gemini-omni-1.2-flash` or Vertex `--provider google-veo`.

Missing `google-genai` or `GEMINI_API_KEY` reports `optional_missing_sdk` and does not fail `ssram check`.

TMPDIR=`$SSRAM_DATA_DIR/tmp`. Never write `/tmp`. Never commit MP4s or binaries.
