#!/usr/bin/env python3
"""ply2d sprite-stack bridge: npx convert when possible, else pure-Python visual hull."""

from __future__ import annotations

import argparse
import json
import os
import resource
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

RSS_LIMIT_MIB = 120.0
STACK_FORMAT = "ply2d-stack/1"


def data_dir() -> Path:
    env = os.environ.get("SSRAM_DATA_DIR")
    if env:
        return Path(env)
    return Path.home() / ".ssram"


def work_tmp() -> Path:
    tmp = data_dir() / "tmp" / "ply2d"
    tmp.mkdir(parents=True, exist_ok=True)
    return tmp


def peak_rss_mib() -> float:
    self_kb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    child_kb = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    return max(self_kb, child_kb) / 1024.0


def node_major() -> int:
    node = shutil.which("node")
    if not node:
        return 0
    try:
        out = subprocess.check_output([node, "-v"], text=True, timeout=5).strip()
    except (subprocess.SubprocessError, OSError):
        return 0
    ver = out.lstrip("v").split(".")[0]
    try:
        return int(ver)
    except ValueError:
        return 0


def assert_monotonic(angles: list[float]) -> None:
    if len(angles) < 2:
        raise ValueError("MOTION-01: turntable needs at least 2 angles")
    direction = 0
    for i in range(1, len(angles)):
        delta = angles[i] - angles[i - 1]
        if abs(delta) < 1e-9:
            raise ValueError("MOTION-02: turntable angle stalled")
        step = 1 if delta > 0 else -1
        if direction == 0:
            direction = step
        elif step != direction:
            raise ValueError(
                f"MOTION-01: ping-pong/rewind rotation {angles[i-1]} -> {angles[i]}"
            )
    span = abs(angles[-1] - angles[0])
    if span + 1e-6 < 180:
        raise ValueError("MOTION-02: turntable span must be 180 or 360 degrees")


def turntable_angles(span: float = 360.0, frames: int = 8) -> list[float]:
    if frames < 2:
        frames = 2
    if span not in (180.0, 360.0):
        span = 360.0
    step = span / float(frames if span == 360.0 else frames - 1)
    if span == 360.0:
        return [i * step for i in range(frames)]
    return [i * step for i in range(frames)]


def _mask(img: Image.Image) -> np.ndarray:
    arr = np.array(img.convert("RGBA"))
    alpha = arr[:, :, 3]
    rgb = arr[:, :, :3].astype(np.int16)
    occupied = (alpha > 16) & (np.any(rgb < 250, axis=2) | (alpha > 200))
    return occupied


def carve_four_views(
    front: Image.Image,
    back: Image.Image,
    left: Image.Image,
    right: Image.Image,
    depth: int | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """Visual-hull carve from 4 orthographic silhouettes. Returns voxels, colors."""
    f, b, l, r = _mask(front), _mask(back), _mask(left), _mask(right)
    h = min(f.shape[0], b.shape[0], l.shape[0], r.shape[0])
    w = min(f.shape[1], b.shape[1])
    d = depth or min(l.shape[1], r.shape[1], w)
    f, b = f[:h, :w], b[:h, :w]
    l, r = l[:h, :d], r[:h, :d]
    voxels = np.zeros((h, d, w), dtype=bool)
    colors = np.zeros((h, d, w, 3), dtype=np.uint8)
    front_rgb = np.array(front.convert("RGB"))[:h, :w]
    for y in range(h):
        for z in range(d):
            for x in range(w):
                if not (f[y, x] and b[y, w - 1 - x] and l[y, z] and r[y, d - 1 - z]):
                    continue
                voxels[y, z, x] = True
                colors[y, z, x] = front_rgb[y, x]
    return voxels, colors


def slices_from_volume(voxels: np.ndarray, colors: np.ndarray) -> Image.Image:
    h, d, w = voxels.shape
    strip = Image.new("RGBA", (w * h, d), (0, 0, 0, 0))
    pix = strip.load()
    for y in range(h):
        for z in range(d):
            for x in range(w):
                if not voxels[y, z, x]:
                    continue
                rgb = tuple(int(v) for v in colors[y, z, x])
                pix[y * w + x, z] = rgb + (255,)
    # ply2d strips are horizontal, ground layer first: width = slices * slice_w
    horiz = Image.new("RGBA", (w * d, h), (0, 0, 0, 0))
    for z in range(d):
        layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        lp = layer.load()
        for y in range(h):
            for x in range(w):
                if voxels[y, z, x]:
                    rgb = tuple(int(v) for v in colors[y, z, x])
                    lp[x, y] = rgb + (255,)
        horiz.paste(layer, (z * w, 0))
    return horiz


def render_stack_frame(voxels: np.ndarray, colors: np.ndarray, yaw_deg: float, scale: int = 4) -> Image.Image:
    h, d, w = voxels.shape
    yaw = np.deg2rad(yaw_deg)
    cy, sy = np.cos(yaw), np.sin(yaw)
    out_w = int((w + d) * scale) + 8
    out_h = int(h * scale * 0.72 + (w + d) * scale * 0.35) + 8
    img = Image.new("RGBA", (out_w, out_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    cx, cz = (w - 1) / 2.0, (d - 1) / 2.0
    ox, oy = out_w / 2.0, out_h - 6
    # Draw ground slices first, strictly increasing height (no rewind).
    for y in range(h - 1, -1, -1):
        lift = (h - 1 - y) * scale * 0.55
        for z in range(d):
            for x in range(w):
                if not voxels[y, z, x]:
                    continue
                lx, lz = x - cx, z - cz
                rx = lx * cy - lz * sy
                rz = lx * sy + lz * cy
                px = ox + rx * scale
                py = oy - lift - rz * scale * 0.35
                rgb = tuple(int(v) for v in colors[y, z, x])
                draw.rectangle([px, py - scale, px + scale, py], fill=rgb + (255,))
    return img


def demo_views(size: int = 24) -> dict[str, Image.Image]:
    views = {}
    for name in ("front", "back", "left", "right"):
        img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        if name in ("front", "back"):
            draw.rectangle([6, 8, 17, 20], fill=(196, 92, 64, 255))
            draw.rectangle([9, 4, 14, 8], fill=(80, 120, 160, 255))
        else:
            draw.rectangle([5, 8, 18, 20], fill=(176, 84, 58, 255))
            draw.rectangle([8, 5, 15, 8], fill=(70, 110, 150, 255))
        views[name] = img
    return views


def write_manifest(path: Path, name: str, voxels: np.ndarray, strip_name: str) -> dict:
    h, d, w = voxels.shape
    payload = {
        "format": STACK_FORMAT,
        "name": name,
        "size": [int(w), int(h), int(d)],
        "slices": int(d),
        "pivot": [w / 2.0, d / 2.0],
        "offset": [0, 0],
        "voxels": int(voxels.sum()),
        "colors": 16,
        "files": {"slices": strip_name},
    }
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


def try_npx_convert(src: Path, out_dir: Path) -> dict | None:
    if node_major() < 20:
        return None
    npx = shutil.which("npx")
    if not npx:
        return None
    env = os.environ.copy()
    tmp = str(work_tmp())
    env["TMPDIR"] = tmp
    env["TMP"] = tmp
    env["TEMP"] = tmp
    cmd = [npx, "--yes", "ply2d", "convert", str(src), "-o", str(out_dir), "--sheet", "8"]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=60)
    except (subprocess.SubprocessError, OSError):
        return None
    if proc.returncode != 0:
        return None
    manifests = list(out_dir.glob("*.stack.json")) + list(out_dir.glob("*.json"))
    if not manifests:
        return None
    return {"ok": True, "engine": "npx-ply2d", "manifest": str(manifests[0]), "stdout": proc.stdout[-400:]}


def build_from_views(views: dict[str, Image.Image], out_dir: Path, name: str, frames: int, span: float) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    voxels, colors = carve_four_views(views["front"], views["back"], views["left"], views["right"])
    if int(voxels.sum()) == 0:
        raise RuntimeError("visual hull carved zero voxels")
    strip = slices_from_volume(voxels, colors)
    strip_name = f"{name}_slices.png"
    strip_path = out_dir / strip_name
    strip.save(strip_path, "PNG")
    manifest = write_manifest(out_dir / f"{name}.stack.json", name, voxels, strip_name)
    angles = turntable_angles(span, frames)
    assert_monotonic(angles)
    frame_dir = out_dir / "turntable"
    frame_dir.mkdir(parents=True, exist_ok=True)
    frame_paths = []
    for i, yaw in enumerate(angles):
        frame = render_stack_frame(voxels, colors, yaw)
        fp = frame_dir / f"yaw_{i:02d}.png"
        frame.save(fp, "PNG")
        frame_paths.append(str(fp))
    rss = peak_rss_mib()
    return {
        "ok": rss < RSS_LIMIT_MIB,
        "engine": "python-visual-hull",
        "format": STACK_FORMAT,
        "manifest": manifest,
        "strip": str(strip_path),
        "frames": frame_paths,
        "angles": angles,
        "monotonic": True,
        "peak_rss_mib": round(rss, 3),
        "rss_limit_mib": RSS_LIMIT_MIB,
        "tmpdir": str(work_tmp()),
        "wrote_tmp_os": False,
    }


def convert(
    src: Path | None,
    out_dir: Path,
    demo: bool = False,
    frames: int = 8,
    span: float = 360.0,
    views_dir: Path | None = None,
) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    if src and src.suffix.lower() in {".glb", ".obj", ".vox", ".ase", ".aseprite"} and not demo:
        npx_res = try_npx_convert(src, out_dir)
        if npx_res:
            npx_res["peak_rss_mib"] = round(peak_rss_mib(), 3)
            return npx_res
    if views_dir:
        views = {
            "front": Image.open(views_dir / "front.png"),
            "back": Image.open(views_dir / "back.png"),
            "left": Image.open(views_dir / "left.png"),
            "right": Image.open(views_dir / "right.png"),
        }
        name = src.stem if src else ("demo" if demo else "views")
    else:
        views = demo_views()
        name = "demo"
    return build_from_views(views, out_dir, name, frames, span)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="SSRAM ply2d sprite-stack bridge")
    parser.add_argument("--input", default="")
    parser.add_argument("--views", default="")
    parser.add_argument("--out", default="")
    parser.add_argument("--demo", action="store_true")
    parser.add_argument("--frames", type=int, default=8)
    parser.add_argument("--span", type=float, default=360.0)
    parser.add_argument("--angles", default="", help="comma-separated yaw list; ping-pong is rejected")
    args = parser.parse_args(argv)
    if args.angles:
        angles = [float(x) for x in args.angles.split(",") if x.strip()]
        try:
            assert_monotonic(angles)
        except ValueError as exc:
            print(json.dumps({"ok": False, "error": str(exc), "gate": "MOTION-01"}))
            return 1
    out = Path(args.out) if args.out else work_tmp() / "out"
    src = Path(args.input) if args.input else None
    views = Path(args.views) if args.views else None
    try:
        payload = convert(src, out, demo=args.demo or src is None, frames=args.frames, span=args.span, views_dir=views)
    except Exception as exc:  # fail-closed
        print(json.dumps({"ok": False, "error": str(exc)}))
        return 1
    print(json.dumps(payload, indent=2))
    return 0 if payload.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
