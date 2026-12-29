# comic worker

Readable comics: script + panel images in, publishable pages out. Headless, CPU-only, no image API.

Comic-video (MP4+SRT) stays on the existing `ssram render --mode komik` path.

## Install

```bash
python3 -m pip install -r workers/comic/requirements.txt
```

Licenses: `LICENSES.md`. Fonts in `fonts/` are SIL OFL 1.1.

## Commands

```bash
python3 workers/comic/comic.py placeholders --project workers/comic/samples/hujan-surat --json
python3 workers/comic/comic.py validate --project workers/comic/samples/hujan-surat --json
python3 workers/comic/comic.py prompts --project workers/comic/samples/hujan-surat --json
python3 workers/comic/comic.py build --project workers/comic/samples/hujan-surat --style color --json
python3 workers/comic/comic.py build --project workers/comic/samples/hujan-surat --style bw_line --json
python3 workers/comic/comic.py build --project workers/comic/samples/hujan-surat --style manga_tone --json
python3 workers/comic/comic.py convert --project workers/comic/samples/hujan-surat --to manga_tone --json
python3 workers/comic/comic.py check --path workers/comic/samples/hujan-surat/export/color --target all --json
```

Or: `ssram comic build --project <dir> --style color --json`

## Project layout

- `comic.json` — title, style, reading order, pages, panels, dialogue
- `library/characters.json` — reusable character looks and refs
- `art/*.png` — panel images from the bot image tool (or `placeholders`)
- Lettering is written to `export/<style>/lettering/` and can be rebuilt after a text edit without touching art

## Styles

- `color` — full color, pixels unchanged except RGB convert
- `bw_line` — clean black-and-white line art
- `manga_tone` — B&W manga with screentone from grayscale

## Exports

Each build writes carousel slides, WEBTOON slices, B6 manga pages, PDF, and CBZ, then runs spec checks. Out-of-spec files fail the command.
