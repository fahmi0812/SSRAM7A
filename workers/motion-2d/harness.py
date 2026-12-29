#!/usr/bin/env python3
"""5-gate render harness for the SSRAM 2D / 2.5D Animation Studio."""

from __future__ import annotations

import argparse
import json
import os
import resource
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from audio import analyze_wav, synthesize  # noqa: E402
from lint import lint_timeline, load_timeline  # noqa: E402
from modes import build_timeline, shotlist  # noqa: E402
from props import health as props_health  # noqa: E402
from render import render_sequence, write_contact_sheet, write_html_timeline  # noqa: E402
from rig import continuity_errors, sample_motion, self_test as rig_self_test, solve  # noqa: E402

RSS_LIMIT_MIB = 235.0
DIALOGUE_MIN_GATE4 = 2.0
TELEPORT_PX = 80.0


def data_tmp() -> Path:
    env = os.environ.get("TMPDIR") or os.environ.get("SSRAM_DATA_DIR")
    if env:
        p = Path(env)
        if p.name != "tmp":
            p = p / "tmp"
        p.mkdir(parents=True, exist_ok=True)
        return p
    home = Path.home() / ".ssram" / "tmp"
    home.mkdir(parents=True, exist_ok=True)
    return home


def peak_rss_mib() -> float:
    self_kb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    child_kb = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    # Linux reports KiB.
    return max(self_kb, child_kb) / 1024.0


def blender_handoff_stub(timeline: dict) -> dict:
    return {
        "ok": True,
        "engine": "blender-stub",
        "status": "optional",
        "mode": timeline.get("mode"),
        "note": "2.5D cards render in-process; Blender export is an optional stub.",
    }


def gate1(timeline: dict) -> dict:
    result = lint_timeline(timeline)
    return {"gate": 1, "name": "schema_lint", "ok": bool(result.get("ok")), "detail": result}


def gate2(timeline: dict) -> dict:
    width = int(timeline.get("width") or 1080)
    height = int(timeline.get("height") or 1920)
    fps = int(timeline.get("fps") or 30)
    duration = float(timeline.get("duration") or 6)
    issues = []
    samples = 0
    t = 0.0
    while t <= duration + 1e-9:
        for scene in timeline.get("scenes") or []:
            for beat in scene.get("beats") or []:
                if not (float(beat["start"]) <= t <= float(beat["end"]) + 1e-9):
                    continue
                for actor in beat.get("actors") or []:
                    x = float(actor.get("x") or 0)
                    y = float(actor.get("y") or 0)
                    scale = float(actor.get("scale") or 1)
                    pose = actor.get("pose") or "idle"
                    motion = {"point": "point", "sit": "sit", "gesture": "gesture", "wave": "wave"}.get(pose, "talk")
                    local = t - float(beat["start"])
                    angles = sample_motion(motion, local, max(float(beat["end"]) - float(beat["start"]), 0.001))
                    joints = solve(angles, root=(x, y), scale=scale)
                    samples += 1
                    errs = continuity_errors(joints, scale=scale)
                    if errs:
                        issues.append({"t": t, "actor": actor.get("id"), "errors": errs})
                    for name, (jx, jy) in joints.items():
                        if jx < -40 or jy < -40 or jx > width + 40 or jy > height + 40:
                            issues.append({"t": t, "joint": name, "oob": [jx, jy]})
                    if x < 0 or y < 0 or x > width or y > height:
                        issues.append({"t": t, "actor": actor.get("id"), "oob_root": [x, y]})
        t += 1.0 / max(fps, 1)
    return {
        "gate": 2,
        "name": "fk_continuity_viewport",
        "ok": len(issues) == 0,
        "samples": samples,
        "issues": issues[:12],
    }


def gate3(timeline: dict, wav_path: Path) -> dict:
    audio_info = synthesize(timeline, wav_path)
    issues = []
    if not audio_info.get("non_silent"):
        issues.append("audio bed is silent")
    if not audio_info.get("breathing_pauses"):
        issues.append("missing clean breathing pauses")
    for scene in timeline.get("scenes") or []:
        for beat in scene.get("beats") or []:
            dialogue = (beat.get("dialogue") or "").strip()
            if not dialogue:
                continue
            visemes = beat.get("visemes") or []
            if not visemes:
                issues.append(f"{beat.get('id')} missing visemes")
                continue
            start, end = float(beat["start"]), float(beat["end"])
            times = [float(c.get("t") or 0) for c in visemes]
            if min(times) < start - 0.05 or max(times) > end + 0.05:
                issues.append(f"{beat.get('id')} visemes outside beat window")
    analyzed = analyze_wav(wav_path)
    if abs(analyzed["duration"] - float(timeline.get("duration") or 0)) > 0.08:
        issues.append("audio duration drift")
    return {
        "gate": 3,
        "name": "audio_viseme_silence",
        "ok": len(issues) == 0,
        "issues": issues,
        "audio": audio_info,
    }


def gate4(timeline: dict) -> dict:
    issues = []
    prev_roots = {}
    for scene in timeline.get("scenes") or []:
        for beat in scene.get("beats") or []:
            dialogue = (beat.get("dialogue") or "").strip()
            dur = float(beat["end"]) - float(beat["start"])
            if dialogue and dur < DIALOGUE_MIN_GATE4:
                issues.append(f"{beat.get('id')} dialogue {dur:.2f}s < {DIALOGUE_MIN_GATE4}s")
            shake = float(beat.get("shake") or 0)
            cam = beat.get("camera") or {}
            shake = max(shake, float(cam.get("shake") or 0))
            if beat.get("calm", True) and dialogue and shake > 0.0:
                issues.append(f"{beat.get('id')} shake on calm dialogue")
            for actor in beat.get("actors") or []:
                aid = actor.get("id") or "actor"
                root = (float(actor.get("x") or 0), float(actor.get("y") or 0))
                if aid in prev_roots:
                    dx = abs(root[0] - prev_roots[aid][0])
                    dy = abs(root[1] - prev_roots[aid][1])
                    if dx > TELEPORT_PX or dy > TELEPORT_PX:
                        issues.append(f"{aid} teleport {dx:.1f},{dy:.1f}")
                prev_roots[aid] = root
    return {"gate": 4, "name": "motion_comfort", "ok": len(issues) == 0, "issues": issues}


def _ffmpeg_render(frames_dir: Path, wav_path: Path, mp4_path: Path, fps: int) -> dict:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return {"ok": False, "error": "ffmpeg missing"}
    cmd = [
        ffmpeg,
        "-y",
        "-threads",
        "1",
        "-framerate",
        str(fps),
        "-i",
        str(frames_dir / "f%04d.png"),
        "-i",
        str(wav_path),
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-threads",
        "1",
        "-c:a",
        "aac",
        "-ar",
        "48000",
        "-shortest",
        str(mp4_path),
    ]
    joined = " ".join(cmd)
    if "zoompan" in joined:
        return {"ok": False, "error": "zoompan is forbidden"}
    env = os.environ.copy()
    tmp = data_tmp()
    env["TMPDIR"] = str(tmp)
    env["TMP"] = str(tmp)
    env["TEMP"] = str(tmp)
    proc = subprocess.run(cmd, capture_output=True, text=True, env=env)
    return {
        "ok": proc.returncode == 0 and mp4_path.exists(),
        "cmd": cmd,
        "returncode": proc.returncode,
        "stderr": proc.stderr[-800:],
        "zoompan": False,
        "threads": 1,
    }


def ffprobe_verify(mp4_path: Path) -> dict:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        return {"ok": False, "error": "ffprobe missing"}
    cmd = [
        ffprobe,
        "-v",
        "error",
        "-show_entries",
        "format=duration,format_name:stream=codec_type,codec_name,width,height",
        "-of",
        "json",
        str(mp4_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        return {"ok": False, "error": proc.stderr}
    payload = json.loads(proc.stdout or "{}")
    streams = payload.get("streams") or []
    has_video = any(s.get("codec_type") == "video" for s in streams)
    has_audio = any(s.get("codec_type") == "audio" for s in streams)
    duration = float((payload.get("format") or {}).get("duration") or 0)
    return {
        "ok": has_video and has_audio and duration > 1.0,
        "duration": duration,
        "streams": streams,
        "format": payload.get("format"),
    }


def gate5(timeline: dict, out_dir: Path, wav_path: Path) -> dict:
    frames_dir = out_dir / "frames"
    seq = render_sequence(timeline, frames_dir)
    mp4_path = out_dir / "explainer.mp4"
    ff = _ffmpeg_render(frames_dir, wav_path, mp4_path, int(timeline.get("fps") or 12))
    # contact sheet from beat midpoints
    fps = int(timeline.get("fps") or 12)
    picks = []
    for scene in timeline.get("scenes") or []:
        for beat in scene.get("beats") or []:
            mid = 0.5 * (float(beat["start"]) + float(beat["end"]))
            idx = min(seq["frames"] - 1, max(0, int(round(mid * fps))))
            picks.append(str(frames_dir / f"f{idx:04d}.png"))
    sheet = out_dir / "contact_sheet.png"
    write_contact_sheet(picks or seq["paths"][:3], sheet, cols=min(3, max(1, len(picks))))
    probe = ffprobe_verify(mp4_path) if ff.get("ok") else {"ok": False, "error": "render failed"}
    rss = peak_rss_mib()
    ok = bool(ff.get("ok") and probe.get("ok") and sheet.exists() and rss < RSS_LIMIT_MIB)
    return {
        "gate": 5,
        "name": "render_ffmpeg",
        "ok": ok,
        "ffmpeg": ff,
        "ffprobe": probe,
        "contact_sheet": str(sheet),
        "mp4": str(mp4_path),
        "frames": seq["frames"],
        "peak_rss_mib": round(rss, 3),
        "rss_limit_mib": RSS_LIMIT_MIB,
        "tmpdir": str(data_tmp()),
        "zoompan": False,
    }


def maybe_ply2d_stack(timeline: dict, out_dir: Path) -> dict | None:
    if not timeline.get("ply2d"):
        return None
    from ply2d_bridge import convert

    dest = out_dir / "ply2d"
    payload = convert(None, dest, demo=True, frames=8, span=360.0)
    if payload.get("angles"):
        timeline["ply2d_angles"] = payload["angles"]
    return payload


def run_harness(timeline: dict, out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    ply2d_payload = maybe_ply2d_stack(timeline, out_dir)
    (out_dir / "timeline.json").write_text(json.dumps(timeline, indent=2), encoding="utf-8")
    write_html_timeline(timeline, out_dir / "timeline.html")
    wav_path = out_dir / "bed.wav"
    gates = []
    g1 = gate1(timeline)
    gates.append(g1)
    if not g1["ok"]:
        return _report(timeline, gates, out_dir, ok=False)
    g2 = gate2(timeline)
    gates.append(g2)
    if not g2["ok"]:
        return _report(timeline, gates, out_dir, ok=False)
    g3 = gate3(timeline, wav_path)
    gates.append(g3)
    if not g3["ok"]:
        return _report(timeline, gates, out_dir, ok=False)
    g4 = gate4(timeline)
    gates.append(g4)
    if not g4["ok"]:
        return _report(timeline, gates, out_dir, ok=False)
    g5 = gate5(timeline, out_dir, wav_path)
    gates.append(g5)
    extra = {}
    if timeline.get("mode") == "3D":
        extra["blender_handoff"] = blender_handoff_stub(timeline)
    if ply2d_payload is not None:
        extra["ply2d"] = {
            "ok": bool(ply2d_payload.get("ok")),
            "engine": ply2d_payload.get("engine"),
            "format": ply2d_payload.get("format"),
            "strip": ply2d_payload.get("strip"),
            "frames": ply2d_payload.get("frames"),
            "angles": ply2d_payload.get("angles"),
            "monotonic": ply2d_payload.get("monotonic"),
        }
        if not ply2d_payload.get("ok"):
            return _report(timeline, gates, out_dir, ok=False, extra=extra)
    return _report(timeline, gates, out_dir, ok=all(g["ok"] for g in gates), extra=extra)


def _report(timeline, gates, out_dir, ok, extra=None) -> dict:
    payload = {
        "ok": ok,
        "mode": timeline.get("mode"),
        "title": timeline.get("title"),
        "duration": timeline.get("duration"),
        "gates": gates,
        "shotlist": shotlist(timeline),
        "out_dir": str(out_dir),
        "peak_rss_mib": round(peak_rss_mib(), 3),
    }
    if extra:
        payload.update(extra)
    (out_dir / "harness_report.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


def health() -> dict:
    rig = rig_self_test()
    props = props_health()
    linter_ok = (ROOT / "lint.py").exists() and (ROOT / "timeline_schema.json").exists()
    return {
        "ok": bool(rig.get("ok") and props.get("ok") and linter_ok),
        "worker": "motion-2d",
        "props": props.get("count"),
        "fk_self_test": rig,
        "linter": linter_ok,
        "modes": ["3A", "3B", "3C", "3D"],
    }


def preview(mode: str, prompt: str, improve: dict) -> dict:
    timeline = build_timeline(mode=mode, prompt=prompt, improve=improve)
    lint = lint_timeline(timeline)
    return {
        "ok": lint.get("ok"),
        "status": "PREVIEW",
        "mode": "kartun",
        "submode": timeline["mode"],
        "script": [b.get("dialogue") for s in timeline["scenes"] for b in s["beats"]],
        "shotlist": shotlist(timeline),
        "improve": improve,
        "lint": lint,
        "approval": "gas",
        "timeline": timeline,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="SSRAM motion-2d 5-gate harness")
    parser.add_argument("--health", action="store_true")
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--demo", action="store_true")
    parser.add_argument("--mode", default="3A")
    parser.add_argument("--prompt", default="")
    parser.add_argument("--timeline", default="")
    parser.add_argument("--out", default="")
    parser.add_argument("--improve", default="Auto")
    parser.add_argument("--intensity", default="Brutal")
    parser.add_argument("--transition", default="Panel Halus")
    parser.add_argument("--pacing", default="Adem & Kebaca (2.0-3.5s)")
    parser.add_argument("--audio", default="3-Layer Lengkap")
    parser.add_argument("--visual-layer", default="Standard")
    parser.add_argument("--visual-style", default="Clean Vector")
    parser.add_argument("--camera-style", default="Standard")
    args = parser.parse_args(argv)

    if args.health:
        payload = health()
        print(json.dumps(payload, indent=2))
        return 0 if payload.get("ok") else 1

    improve = {
        "improve": args.improve,
        "intensity": args.intensity,
        "transition": args.transition,
        "pacing": args.pacing,
        "audio": args.audio,
        "visual_layer": args.visual_layer,
        "visual_style": args.visual_style,
        "camera_style": args.camera_style,
    }

    if args.preview:
        payload = preview(args.mode, args.prompt, improve)
        print(json.dumps(payload, indent=2))
        return 0 if payload.get("ok") else 1

    if args.timeline:
        timeline = load_timeline(args.timeline)
    else:
        timeline = build_timeline(mode=args.mode, prompt=args.prompt, improve=improve)

    out = Path(args.out) if args.out else data_tmp() / f"motion-{int(time.time())}"
    report = run_harness(timeline, out)
    print(json.dumps(report, indent=2))
    return 0 if report.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
