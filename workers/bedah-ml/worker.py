#!/usr/bin/env python3
"""JSON stdin/stdout bridge for optional deep-ML bedah.

Contract:
  stdin  {"action":"probe"|"bedah","input":"..."}
  stdout {"ok":true,...} or {"ok":false,"error":"...","hint":"..."}

`--probe` reports available packages and never crashes when torch/demucs
are missing. Core `ssram` stays independent of this worker.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

PACKAGES = (
    "torch",
    "torchaudio",
    "demucs",
    "faster_whisper",
    "librosa",
    "cv2",
    "onnxruntime",
    "yt_dlp",
    "edge_tts",
    "numpy",
    "PIL",
    "soundfile",
    "jsonschema",
)

INSTALL_HINT = (
    "opt-in ML worker is not installed. Create a venv and install "
    "workers/bedah-ml/requirements.txt (see workers/bedah-ml/README.md). "
    "Deterministic Go bedah (`ssram trend bedah`) does not need this worker."
)


def _available(name: str) -> bool:
    return importlib.util.find_spec(name) is not None


def probe() -> dict:
    packages = {name: _available(name) for name in PACKAGES}
    heavy = ("torch", "torchaudio", "demucs", "faster_whisper", "librosa", "cv2", "onnxruntime")
    ml_ready = all(packages[name] for name in heavy)
    return {
        "ok": True,
        "action": "probe",
        "worker": "bedah-ml",
        "ml_ready": ml_ready,
        "packages": packages,
        "python": sys.version.split()[0],
        "hint": None if ml_ready else INSTALL_HINT,
    }


def _looks_like_url(value: str) -> bool:
    return value.startswith("http://") or value.startswith("https://")


def _looks_like_file(value: str) -> bool:
    path = Path(value)
    return path.exists() and path.is_file()


def _text_bedah(text: str) -> dict:
    lowered = text.lower()
    tokens = [tok for tok in lowered.replace("/", " ").split() if tok]
    return {
        "input_kind": "text",
        "chars": len(text),
        "tokens": len(tokens),
        "has_number": any(ch.isdigit() for ch in text),
        "has_question": "?" in text or "？" in text,
        "hook_window": "0-3s",
        "cta_guess": "follow" if any(w in lowered for w in ("follow", "subscribe", "komen", "comment")) else "watch",
        "note": "lightweight worker text probe; Go formula matcher remains canonical",
    }


def _ml_bedah_file(path: Path) -> dict:
    status = probe()
    if not status["ml_ready"]:
        return {
            "ok": False,
            "action": "bedah",
            "error": "ML packages missing",
            "hint": INSTALL_HINT,
            "packages": status["packages"],
        }
    from bedah.analyze import process_stage_a, title_features

    row = {
        "platform": "local",
        "country": "ID",
        "url": str(path),
        "id": path.stem,
        "title": path.stem,
        "creator": "",
        "upload_date": "",
        "duration": "",
        "views": "",
        "likes": "",
        "comments": "",
        "shares": "",
        "aspect": "",
        "label": "adhoc",
        "source_query": "ssram-trend-bedah",
        "file_path": str(path),
        "download_status": "ok",
    }
    with tempfile.TemporaryDirectory(prefix="bedah-ml-") as tmp:
        library = Path(tmp)
        stage_a = process_stage_a(row, library, library / "tmp")
    feats = title_features(row["title"], row["upload_date"])
    return {
        "ok": True,
        "action": "bedah",
        "input_kind": "file",
        "path": str(path),
        "stage_a": stage_a,
        "title_features": feats,
        "ml_ready": True,
    }


def bedah(value: str) -> dict:
    value = (value or "").strip()
    if not value:
        return {"ok": False, "action": "bedah", "error": "input required", "hint": INSTALL_HINT}
    if _looks_like_file(value):
        return _ml_bedah_file(Path(value))
    if _looks_like_url(value):
        status = probe()
        if not status["packages"].get("yt_dlp"):
            return {
                "ok": False,
                "action": "bedah",
                "input_kind": "url",
                "error": "yt-dlp missing for URL download",
                "hint": INSTALL_HINT,
                "packages": status["packages"],
            }
        return {
            "ok": False,
            "action": "bedah",
            "input_kind": "url",
            "error": "URL download is opt-in and not auto-run without an explicit local cache dir",
            "hint": "Download the clip yourself, then pass the local file path to --deep-ml.",
            "packages": status["packages"],
        }
    payload = _text_bedah(value)
    payload.update({"ok": True, "action": "bedah", "ml_ready": probe()["ml_ready"]})
    return payload


def handle(req: dict) -> dict:
    action = str(req.get("action") or "probe").strip().lower()
    if action == "probe":
        return probe()
    if action == "bedah":
        return bedah(str(req.get("input") or ""))
    return {"ok": False, "error": f"unknown action {action!r}", "hint": "use probe or bedah"}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="SSRAM7A isolated bedah-ml worker")
    parser.add_argument("--probe", action="store_true", help="print package availability JSON")
    args = parser.parse_args(argv)
    if args.probe:
        json.dump(probe(), sys.stdout, ensure_ascii=False)
        sys.stdout.write("\n")
        return 0
    raw = sys.stdin.read()
    if not raw.strip():
        json.dump({"ok": False, "error": "empty stdin", "hint": INSTALL_HINT}, sys.stdout)
        sys.stdout.write("\n")
        return 1
    try:
        req = json.loads(raw)
    except json.JSONDecodeError as exc:
        json.dump({"ok": False, "error": f"invalid json: {exc}"}, sys.stdout)
        sys.stdout.write("\n")
        return 1
    if not isinstance(req, dict):
        json.dump({"ok": False, "error": "request must be a JSON object"}, sys.stdout)
        sys.stdout.write("\n")
        return 1
    out = handle(req)
    json.dump(out, sys.stdout, ensure_ascii=False)
    sys.stdout.write("\n")
    return 0 if out.get("ok") else 1


if __name__ == "__main__":
    os.environ.setdefault("PYTHONUNBUFFERED", "1")
    raise SystemExit(main())
