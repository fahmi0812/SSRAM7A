#!/usr/bin/env python3
"""Lightweight motion-curve extractor: centroid / luma / edge deltas, no optical flow.

Pairs with `ssram decompile`. Writes motion_curves.json. Zero /tmp writes.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

EASINGS = ("ease-out", "spring", "linear", "snap")


def data_dir() -> Path:
    env = os.environ.get("SSRAM_DATA_DIR")
    if env:
        return Path(env)
    return Path.home() / ".ssram"


def tmp_dir() -> Path:
    p = data_dir() / "tmp"
    p.mkdir(parents=True, exist_ok=True)
    os.environ["TMPDIR"] = str(p)
    os.environ["TMP"] = str(p)
    os.environ["TEMP"] = str(p)
    return p


def reject_tmp_path(path: Path) -> None:
    resolved = path.resolve()
    data = data_dir().resolve()
    try:
        resolved.relative_to(data)
        return
    except ValueError:
        pass
    if str(resolved) == "/tmp":
        raise RuntimeError("refusing /tmp as output root")


def _ffmpeg() -> str:
    path = shutil.which("ffmpeg")
    if not path:
        raise RuntimeError("ffmpeg binary not found on PATH")
    return path


def extract_frames(video: Path, frames_dir: Path, fps: float = 8.0) -> List[Path]:
    reject_tmp_path(frames_dir)
    frames_dir.mkdir(parents=True, exist_ok=True)
    cmd = [
        _ffmpeg(),
        "-nostdin",
        "-hide_banner",
        "-loglevel",
        "error",
        "-threads",
        "1",
        "-i",
        str(video),
        "-vf",
        f"fps={fps}",
        "-threads",
        "1",
        str(frames_dir / "f_%04d.png"),
    ]
    res = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=60)
    if res.returncode != 0:
        raise RuntimeError(f"frame extract failed: {res.stderr.strip()}")
    frames = sorted(frames_dir.glob("f_*.png"))
    if not frames:
        raise RuntimeError("no frames extracted")
    return frames


def frame_features(path: Path) -> Dict[str, float]:
    import numpy as np
    from PIL import Image

    img = Image.open(path).convert("L")
    arr = np.asarray(img, dtype=np.float32)
    luma = float(arr.mean())
    # centroid of pixels brighter than median
    mask = arr > max(8.0, float(np.median(arr)))
    ys, xs = np.nonzero(mask)
    if len(xs) == 0:
        cx, cy = arr.shape[1] / 2.0, arr.shape[0] / 2.0
    else:
        cx, cy = float(xs.mean()), float(ys.mean())
    gx = np.abs(np.diff(arr, axis=1)).mean() if arr.shape[1] > 1 else 0.0
    gy = np.abs(np.diff(arr, axis=0)).mean() if arr.shape[0] > 1 else 0.0
    edge = float(gx + gy)
    return {"luma": luma, "cx": cx, "cy": cy, "edge": edge}


def _classify(progress: Sequence[float]) -> str:
    if len(progress) < 3:
        return "linear"
    n = len(progress)
    xs = [i / float(n - 1) for i in range(n)]
    ys = list(progress)
    # normalize to 0..1
    lo, hi = min(ys), max(ys)
    span = hi - lo if hi - lo > 1e-6 else 1.0
    yn = [(y - lo) / span for y in ys]
    # velocities
    vel = [yn[i] - yn[i - 1] for i in range(1, n)]
    if not vel:
        return "linear"
    # snap: most motion in a short burst
    total = sum(abs(v) for v in vel) or 1.0
    peak = max(abs(v) for v in vel)
    if peak / total >= 0.55:
        return "snap"
    # spring: overshoot then settle (progress goes past 1 then back) using raw yn
    if max(yn) > 0.98 and yn[-1] < max(yn) - 0.08:
        return "spring"
    # sign change in velocity after mid-point also spring-like
    signs = [1 if v > 0.01 else (-1 if v < -0.01 else 0) for v in vel]
    nonzero = [s for s in signs if s]
    if nonzero and nonzero[0] != nonzero[-1] and any(s != nonzero[0] for s in nonzero):
        return "spring"
    # ease-out: early velocity higher than late velocity
    mid = max(1, len(vel) // 2)
    early = sum(abs(v) for v in vel[:mid]) / mid
    late = sum(abs(v) for v in vel[mid:]) / max(1, len(vel) - mid)
    if early > late * 1.25:
        return "ease-out"
    # linear: correlation with time
    mean_x = sum(xs) / n
    mean_y = sum(yn) / n
    num = sum((xs[i] - mean_x) * (yn[i] - mean_y) for i in range(n))
    denx = math.sqrt(sum((x - mean_x) ** 2 for x in xs)) or 1.0
    deny = math.sqrt(sum((y - mean_y) ** 2 for y in yn)) or 1.0
    corr = num / (denx * deny)
    if corr >= 0.92:
        return "linear"
    return "ease-out" if early >= late else "linear"


def analyze_frames(frames: Sequence[Path]) -> Dict[str, Any]:
    feats = [frame_features(p) for p in frames]
    deltas = []
    travel = [0.0]
    for i in range(1, len(feats)):
        dx = feats[i]["cx"] - feats[i - 1]["cx"]
        dy = feats[i]["cy"] - feats[i - 1]["cy"]
        dist = math.hypot(dx, dy)
        luma_d = feats[i]["luma"] - feats[i - 1]["luma"]
        edge_d = feats[i]["edge"] - feats[i - 1]["edge"]
        deltas.append(
            {
                "i": i,
                "centroid_delta": dist,
                "luma_delta": luma_d,
                "edge_delta": edge_d,
            }
        )
        travel.append(travel[-1] + dist)
    easing = _classify(travel)
    transitions = []
    if deltas:
        thresh = (sum(d["centroid_delta"] for d in deltas) / len(deltas)) * 1.8
        for d in deltas:
            if d["centroid_delta"] >= max(thresh, 4.0) or abs(d["luma_delta"]) >= 8.0:
                transitions.append({"frame": d["i"], "kind": "cut_or_move", "centroid_delta": d["centroid_delta"]})
    return {
        "ok": True,
        "easing": easing,
        "easings_supported": list(EASINGS),
        "frames": len(frames),
        "features": feats,
        "deltas": deltas,
        "travel": travel,
        "transitions": transitions,
        "method": "centroid_luma_edge_delta",
        "optical_flow": False,
    }


def analyze_video(video: Path, out_dir: Path) -> Dict[str, Any]:
    tmp_dir()
    reject_tmp_path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    frames_dir = out_dir / "reanimate_frames"
    frames = extract_frames(video, frames_dir)
    payload = analyze_frames(frames)
    payload["video"] = str(video)
    dest = out_dir / "motion_curves.json"
    dest.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    payload["motion_curves"] = str(dest)
    return payload


def analyze_progress_series(values: Sequence[float]) -> str:
    """Test helper: classify a known progress curve."""
    return _classify(values)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Extract motion curves for html-motion remakes")
    parser.add_argument("video")
    parser.add_argument("--out", default="")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    tmp_dir()
    video = Path(args.video)
    out = Path(args.out) if args.out else (data_dir() / "tmp" / "reanimate")
    try:
        payload = analyze_video(video, out)
    except Exception as exc:
        print(json.dumps({"ok": False, "errors": [str(exc)]}))
        return 1
    print(json.dumps(payload if args.json else {"ok": True, "easing": payload["easing"], "motion_curves": payload["motion_curves"]}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
