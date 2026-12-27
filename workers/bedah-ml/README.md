# bedah-ml worker (opt-in)

Heavy audio/video bedah lives here so the Go core `ssram` and Muse stay under the 40 MiB RSS budget and never import `torch`, `demucs`, `faster-whisper`, `librosa`, OpenCV, ONNX Runtime, `yt-dlp`, or `edge-tts`.

The default `ssram trend bedah` path is a deterministic Go formula matcher (`F01–F12` + `K01–K05`). Pass `--deep-ml` only after this worker venv is installed.

## Setup

```bash
python3 -m venv workers/bedah-ml/.venv
. workers/bedah-ml/.venv/bin/activate
pip install torch torchaudio --index-url https://download.pytorch.org/whl/cpu
pip install -r workers/bedah-ml/requirements.txt
sudo apt-get install -y ffmpeg tesseract-ocr tesseract-ocr-ind libsndfile1
```

Point the core at that interpreter if needed:

```bash
export SSRAM_BEDAH_PYTHON="$PWD/workers/bedah-ml/.venv/bin/python"
```

## Probe (safe without ML libs)

```bash
python3 workers/bedah-ml/worker.py --probe
```

Missing packages are reported as `false`. The process exits 0.

## JSON contract

```bash
echo '{"action":"probe"}' | python3 workers/bedah-ml/worker.py
echo '{"action":"bedah","input":"Rahasia edit video viral dalam 3 detik"}' | python3 workers/bedah-ml/worker.py
```

Response shape: `{"ok":true,...}` or `{"ok":false,"error":"...","hint":"..."}`.

## What stays out of git

Do not commit `.venv/`, downloaded models, stem caches, mp4 libraries, or SQLite files.
