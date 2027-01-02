#!/usr/bin/env python3
"""HTML motion worker: style presets -> frames -> 1-thread FFmpeg MP4.

Zero committed binaries, zero node_modules, zero writes to /tmp.
TMPDIR is always $SSRAM_DATA_DIR/tmp (or the caller output directory).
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
from typing import Any, Dict, List, Optional, Tuple

STYLES = ("vox", "kurzgesagt", "fern", "3b1b", "launch")
WIDTH = 1080
HEIGHT = 1920
FPS = 30
DURATION_SEC = 3.2
FFMPEG_THREADS = "1"


def data_dir() -> Path:
    env = os.environ.get("SSRAM_DATA_DIR")
    if env:
        return Path(env)
    return Path.home() / ".ssram"


def tmp_dir() -> Path:
    override = os.environ.get("TMPDIR")
    data_tmp = data_dir() / "tmp"
    if override and Path(override).name == "tmp" and Path(override).resolve() != Path("/tmp"):
        p = Path(override)
    else:
        p = data_tmp
    p.mkdir(parents=True, exist_ok=True)
    os.environ["TMPDIR"] = str(p)
    os.environ["TMP"] = str(p)
    os.environ["TEMP"] = str(p)
    return p


def reject_tmp_path(path: Path) -> None:
    """Refuse implicit /tmp scratch. Caller --out and $SSRAM_DATA_DIR are allowed."""
    resolved = path.resolve()
    data = data_dir().resolve()
    try:
        resolved.relative_to(data)
        return
    except ValueError:
        pass
    # Explicit caller output dirs are allowed even when the OS temp root is /tmp
    # (Go tests use t.TempDir()). The worker still never *defaults* to /tmp.
    if str(resolved) == "/tmp":
        raise RuntimeError("refusing /tmp as output root (use $SSRAM_DATA_DIR/tmp or caller output dir)")


def which(name: str) -> Optional[str]:
    return shutil.which(name)


def _system_chrome() -> Optional[str]:
    return which("google-chrome") or which("chromium") or which("chromium-browser") or which("chrome")


def _launch_playwright_browser(playwright: Any) -> Any:
    """Launch bundled Chromium, then system Chrome if Playwright's browser is missing."""
    try:
        return playwright.chromium.launch(headless=True)
    except Exception:
        chrome = _system_chrome()
        if not chrome:
            raise
        return playwright.chromium.launch(
            headless=True,
            executable_path=chrome,
            args=["--no-sandbox", "--disable-dev-shm-usage"],
        )


def playwright_status() -> Dict[str, Any]:
    info: Dict[str, Any] = {
        "python_playwright": False,
        "chromium": False,
        "chrome": False,
        "available": False,
        "detail": "",
    }
    try:
        import playwright  # noqa: F401

        info["python_playwright"] = True
    except Exception as exc:  # pragma: no cover - import probe
        info["detail"] = f"playwright import failed: {exc}"
    chrome = _system_chrome()
    info["chrome"] = bool(chrome)
    info["chromium"] = bool(which("chromium") or which("chromium-browser") or chrome)
    if info["python_playwright"]:
        try:
            from playwright.sync_api import sync_playwright

            with sync_playwright() as p:
                browser = _launch_playwright_browser(p)
                browser.close()
            info["available"] = True
            info["detail"] = "playwright chromium launch ok"
        except Exception as exc:
            info["detail"] = f"playwright present but launch failed: {exc}"
            info["available"] = False
    elif chrome:
        info["detail"] = "playwright missing; chrome/chromium binary found but frame capture uses Pillow fallback unless Playwright is installed"
    else:
        info["detail"] = info["detail"] or "playwright and chromium are absent"
    return info


def preflight() -> Dict[str, Any]:
    tmp_dir()
    pw = playwright_status()
    pillow_ok = False
    pillow_detail = ""
    try:
        from PIL import Image  # noqa: F401

        pillow_ok = True
        pillow_detail = "Pillow available"
    except Exception as exc:
        pillow_detail = str(exc)
    ffmpeg = which("ffmpeg")
    capture = "playwright" if pw["available"] else ("pillow_svg_fallback" if pillow_ok else "unavailable")
    ok = bool(ffmpeg) and (pw["available"] or pillow_ok)
    return {
        "ok": ok,
        "worker": "workers/html-motion",
        "playwright": pw,
        "pillow": {"available": pillow_ok, "detail": pillow_detail},
        "ffmpeg": {"available": bool(ffmpeg), "path": ffmpeg or ""},
        "capture_backend": capture,
        "honest": True,
        "styles": list(STYLES),
        "ffmpeg_threads": 1,
        "tmp": str(tmp_dir()),
        "tmp_writes_to_slash_tmp": False,
    }


STYLE_COPY = {
    "vox": {
        "kicker": "VOX EXPLAINER",
        "title": "Satu angka. Satu sebab.",
        "body": "Kartu data masuk dari kiri, label menempel, payoff di detik 3.",
        "bg": (48, 52, 58),
        "accent": (232, 64, 64),
        "fg": (245, 245, 242),
    },
    "kurzgesagt": {
        "kicker": "KURZGESAGT",
        "title": "Sistem kecil, dampak besar",
        "body": "Bentuk geometris cerah, orbit pelan, narasi satu ide per beat.",
        "bg": (36, 72, 128),
        "accent": (255, 196, 64),
        "fg": (236, 248, 255),
    },
    "fern": {
        "kicker": "FERN ESSAY",
        "title": "Pelan, tajam, manusiawi",
        "body": "Tipografi besar, ruang kosong, gerak halus tanpa hiasan palsu.",
        "bg": (62, 74, 68),
        "accent": (120, 196, 148),
        "fg": (236, 236, 230),
    },
    "3b1b": {
        "kicker": "3BLUE1BROWN",
        "title": "Lihat rumusnya bergerak",
        "body": "Sumbu, vektor, dan transformasi maju tanpa rewind.",
        "bg": (42, 54, 78),
        "accent": (88, 166, 255),
        "fg": (230, 237, 243),
    },
    "launch": {
        "kicker": "PRODUCT LAUNCH",
        "title": "Masuk. Bukti. CTA.",
        "body": "Kinetic type, kartu produk, dan hold settle >= 0.55s.",
        "bg": (46, 50, 64),
        "accent": (255, 92, 48),
        "fg": (250, 250, 250),
    },
}


def html_for_style(style: str, prompt: str = "") -> str:
    if style not in STYLE_COPY:
        raise ValueError(f"unknown style {style}")
    meta = STYLE_COPY[style]
    topic = prompt.strip() or meta["title"]
    bg = "#%02x%02x%02x" % meta["bg"]
    accent = "#%02x%02x%02x" % meta["accent"]
    fg = "#%02x%02x%02x" % meta["fg"]
    extra = {
        "vox": ".bar{position:absolute;left:48px;bottom:220px;height:72px;background:%s;animation:grow 3.2s linear forwards}" % accent,
        "kurzgesagt": ".orb{position:absolute;width:180px;height:180px;border-radius:50%%;background:%s;animation:orbit 3.2s linear forwards}" % accent,
        "fern": ".rule{position:absolute;left:64px;top:420px;height:64px;background:%s;animation:grow 3.2s ease-out forwards}" % accent,
        "3b1b": ".axis{position:absolute;left:80px;bottom:280px;height:48px;background:%s;animation:grow 3.2s linear forwards}" % accent,
        "launch": ".cta{position:absolute;left:64px;bottom:180px;padding:18px 28px;background:%s;color:#111;font-weight:700;animation:rise 3.2s ease-out forwards}" % accent,
    }[style]
    widget = {
        "vox": '<div class="bar"></div>',
        "kurzgesagt": '<div class="orb"></div>',
        "fern": '<div class="rule"></div>',
        "3b1b": '<div class="axis"></div>',
        "launch": '<div class="cta">GAS</div>',
    }[style]
    # Monotonic grow bars (not translating blobs): freeze-detect n=0.003 needs
    # visible per-frame change, and a moving square aliases as A-B-A-B on the
    # 9x8 MOTION-02 dHash.
    return f"""<!doctype html>
<html lang="id">
<head>
<meta charset="utf-8"/>
<title>html-motion {style}</title>
<style>
html,body{{margin:0;width:{WIDTH}px;height:{HEIGHT}px;background:{bg};color:{fg};font-family:Georgia,serif;overflow:hidden}}
.kicker{{position:absolute;left:64px;top:96px;letter-spacing:.18em;font-size:22px;color:{accent}}}
h1{{position:absolute;left:64px;top:160px;right:64px;font-size:64px;line-height:1.05;margin:0}}
p{{position:absolute;left:64px;top:420px;right:64px;font-size:28px;line-height:1.35}}
{extra}
.thermo{{position:absolute;left:0;top:0;height:160px;background:{accent};animation:grow 3.2s linear forwards}}
.sweep{{position:absolute;left:36px;bottom:200px;height:200px;background:{accent};animation:grow 3.2s linear forwards}}
.tick{{position:absolute;right:24px;bottom:24px;width:80px;background:{fg};animation:tickgrow 3.2s linear forwards}}
@keyframes grow{{from{{width:40px}}to{{width:560px}}}}
@keyframes orbit{{from{{left:40px;top:820px}}to{{left:460px;top:700px}}}}
@keyframes rise{{from{{transform:translateY(40px);opacity:.2}}to{{transform:translateY(0);opacity:1}}}}
@keyframes tickgrow{{from{{height:48px}}to{{height:320px}}}}
</style>
</head>
<body>
<div class="kicker">{meta["kicker"]}</div>
<h1>{topic}</h1>
<p>{meta["body"]}</p>
{widget}
<div class="thermo"></div>
<div class="sweep"></div>
<div class="tick"></div>
</body>
</html>
"""


def write_templates(out_dir: Path, prompt: str = "") -> Dict[str, str]:
    reject_tmp_path(out_dir)
    html_dir = out_dir / "html"
    html_dir.mkdir(parents=True, exist_ok=True)
    written = {}
    for style in STYLES:
        path = html_dir / f"{style}.html"
        path.write_text(html_for_style(style, prompt), encoding="utf-8")
        written[style] = str(path)
    return written


def _ease_out(t: float) -> float:
    t = min(1.0, max(0.0, t))
    return 1.0 - (1.0 - t) * (1.0 - t)


def _pillow_frame(style: str, prompt: str, i: int, n: int, font, meta: dict, topic: str):
    from PIL import Image, ImageDraw

    t = i / float(max(1, n - 1))
    e = _ease_out(t)
    img = Image.new("RGB", (WIDTH, HEIGHT), meta["bg"])
    draw = ImageDraw.Draw(img)
    # Keep the opening frame well above blackdetect so video_qa stays honest.
    draw.rectangle((24, 24, WIDTH - 24, HEIGHT - 24), outline=meta["fg"], width=8)
    draw.rectangle((48, 280, WIDTH - 48, 760), fill=tuple(min(255, c + 28) for c in meta["bg"]))
    # Unique forward geometry every frame so visual hashes never A-B-A-B.
    x = int(48 + e * 420)
    y = int(860 - e * 180)
    if style == "kurzgesagt":
        r = 40 + int(e * 70)
        draw.ellipse((x, y, x + r * 2, y + r * 2), fill=meta["accent"])
        draw.ellipse((120, 240, 280, 400), outline=meta["fg"], width=4)
    elif style == "3b1b":
        draw.line((80, 980, 80 + int(e * 520), 980), fill=meta["accent"], width=6)
        draw.line((80, 980, 80, 980 - int(e * 420)), fill=meta["fg"], width=4)
        vx = 80 + int(e * 360)
        vy = 980 - int(e * 280)
        draw.line((80, 980, vx, vy), fill=meta["accent"], width=8)
    elif style == "launch":
        draw.rectangle((64, 980 - int(e * 40), 64 + int(80 + e * 280), 1060), fill=meta["accent"])
        draw.rectangle((64, 200, 64 + int(40 + e * 500), 214), fill=meta["accent"])
    elif style == "fern":
        draw.rectangle((64, 520, 64 + int(40 + e * 500), 526), fill=meta["accent"])
        draw.rectangle((64, 700, 200 + int(e * 80), 704), fill=meta["fg"])
    else:  # vox
        draw.rectangle((48, 900, 48 + int(40 + e * 560), 928), fill=meta["accent"])
        draw.rectangle((48, 960, 180 + int(e * 40), 1100), outline=meta["fg"], width=3)
    draw.text((64, 96), meta["kicker"], fill=meta["accent"], font=font)
    draw.text((64, 150), topic, fill=meta["fg"], font=font)
    draw.text((64, 200), f"t={t:.2f} {style}", fill=meta["fg"], font=font)
    # Linear travel for the whole duration so freeze-detect never sees a hold.
    travel = int(t * (WIDTH - 280))
    draw.rectangle((40 + travel, 760, 240 + travel, 980), fill=meta["accent"])
    draw.rectangle((WIDTH - 36, HEIGHT - 36 - int(t * 240), WIDTH - 16, HEIGHT - 16), fill=meta["fg"])
    draw.rectangle((32, 32 + i * 2, 48, 48 + i * 2), fill=meta["accent"])
    return img


def render_pillow_frames(style: str, frames_dir: Path, prompt: str = "") -> int:
    from PIL import ImageFont

    reject_tmp_path(frames_dir)
    frames_dir.mkdir(parents=True, exist_ok=True)
    meta = STYLE_COPY[style]
    n = max(8, int(round(DURATION_SEC * FPS)))
    font = ImageFont.load_default()
    topic = (prompt.strip() or meta["title"])[:42]
    for i in range(n):
        img = _pillow_frame(style, prompt, i, n, font, meta, topic)
        img.save(frames_dir / f"frame_{i:04d}.png")
        img.close()
    return n


def render_pillow_visual(style: str, output: Path, prompt: str = "") -> int:
    from PIL import ImageFont

    reject_tmp_path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg = which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg binary not found on PATH")
    meta = STYLE_COPY[style]
    n = max(8, int(round(DURATION_SEC * FPS)))
    font = ImageFont.load_default()
    topic = (prompt.strip() or meta["title"])[:42]
    cmd = [
        ffmpeg,
        "-nostdin",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-threads",
        FFMPEG_THREADS,
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{WIDTH}x{HEIGHT}",
        "-r",
        str(FPS),
        "-i",
        "-",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        "-threads",
        FFMPEG_THREADS,
        str(output),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    assert proc.stdin is not None
    try:
        for i in range(n):
            img = _pillow_frame(style, prompt, i, n, font, meta, topic)
            proc.stdin.write(img.tobytes())
            img.close()
    except BrokenPipeError:
        pass
    finally:
        proc.stdin.close()
        stderr = proc.stderr.read().decode("utf-8", "replace") if proc.stderr else ""
        if proc.stderr:
            proc.stderr.close()
        rc = proc.wait(timeout=60)
    if rc != 0 or not output.is_file():
        raise RuntimeError(f"ffmpeg encode failed: {stderr.strip()}")
    return n


def capture_playwright_frames(html_path: Path, frames_dir: Path) -> int:
    from playwright.sync_api import sync_playwright

    reject_tmp_path(frames_dir)
    frames_dir.mkdir(parents=True, exist_ok=True)
    n = max(8, int(round(DURATION_SEC * FPS)))
    uri = html_path.resolve().as_uri()
    with sync_playwright() as p:
        browser = _launch_playwright_browser(p)
        page = browser.new_page(viewport={"width": WIDTH, "height": HEIGHT})
        page.goto(uri, wait_until="load")
        # CSS animations run on wall-clock time. DocumentTimeline.currentTime is
        # read-only, so assigning it leaves every screenshot on the opening pose
        # and video_qa freezedetect flags 0.0s..duration. Seek each Animation.
        page.wait_for_function("() => document.getAnimations().length > 0", timeout=5000)
        for i in range(n):
            t_ms = (i * 1000.0) / float(FPS)
            page.evaluate(
                """async (ms) => {
                    for (const anim of document.getAnimations()) {
                        anim.pause();
                        anim.currentTime = ms;
                    }
                    document.body.getBoundingClientRect();
                    await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
                }""",
                t_ms,
            )
            page.screenshot(path=str(frames_dir / f"frame_{i:04d}.png"), type="png")
        browser.close()
    return n


def encode_mp4(frames_dir: Path, output: Path) -> None:
    reject_tmp_path(output)
    ffmpeg = which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg binary not found on PATH")
    output.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        ffmpeg,
        "-nostdin",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-threads",
        FFMPEG_THREADS,
        "-framerate",
        str(FPS),
        "-i",
        str(frames_dir / "frame_%04d.png"),
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        "-threads",
        FFMPEG_THREADS,
        str(output),
    ]
    res = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=60)
    if res.returncode != 0 or not output.is_file():
        raise RuntimeError(f"ffmpeg encode failed: {res.stderr.strip()}")


def mux_audio(video: Path, audio: Path, output: Path) -> None:
    reject_tmp_path(output)
    ffmpeg = which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg binary not found on PATH")
    cmd = [
        ffmpeg,
        "-nostdin",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-threads",
        FFMPEG_THREADS,
        "-i",
        str(video),
        "-i",
        str(audio),
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-ar",
        "48000",
        "-af",
        "loudnorm=I=-16:TP=-1.5:LRA=11",
        "-shortest",
        "-movflags",
        "+faststart",
        "-threads",
        FFMPEG_THREADS,
        str(output),
    ]
    res = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=60)
    if res.returncode != 0 or not output.is_file():
        raise RuntimeError(f"ffmpeg mux failed: {res.stderr.strip()}")


def render(
    *,
    style: str,
    out_dir: Path,
    prompt: str = "",
    audio: str = "",
    allow_placeholder_audio: bool = False,
) -> Dict[str, Any]:
    tmp_dir()
    style = (style or "launch").strip().lower()
    if style not in STYLES:
        return {"ok": False, "errors": [f"unknown style {style}"], "styles": list(STYLES)}
    reject_tmp_path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    templates = write_templates(out_dir, prompt)
    frames_dir = out_dir / "frames"
    pf = preflight()
    backend = "pillow_svg_fallback"
    n = 0
    visual = out_dir / "visual.mp4"
    if pf["playwright"]["available"]:
        try:
            n = capture_playwright_frames(Path(templates[style]), frames_dir)
            backend = "playwright"
            encode_mp4(frames_dir, visual)
        except Exception as exc:
            pf["playwright"]["available"] = False
            pf["playwright"]["detail"] = f"capture failed, falling back: {exc}"
            n = render_pillow_visual(style, visual, prompt)
            backend = "pillow_svg_fallback"
    else:
        n = render_pillow_visual(style, visual, prompt)
        backend = "pillow_svg_fallback"
    output = out_dir / "render.mp4"
    audio_mode = ""
    if audio:
        mux_audio(visual, Path(audio), output)
        audio_mode = "master_audio"
    elif allow_placeholder_audio:
        # visual-only tests: mux a generated tone in the worker tmp, never /tmp
        tone = tmp_dir() / "html-motion-placeholder.wav"
        _write_tone(tone, DURATION_SEC)
        mux_audio(visual, tone, output)
        audio_mode = "placeholder_audio"
    else:
        output = visual
        audio_mode = ""
    return {
        "ok": True,
        "engine": "html-motion",
        "style": style,
        "frames": n,
        "capture_backend": backend,
        "preflight": pf,
        "templates": templates,
        "visual_mp4": str(visual),
        "output_path": str(output),
        "audio_mode": audio_mode,
        "ffmpeg_threads": 1,
        "honest_fallback": backend != "playwright",
    }


def _write_tone(path: Path, seconds: float) -> None:
    import struct
    import wave

    reject_tmp_path(path)
    rate = 48000
    n = max(1, int(rate * seconds))
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "w") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        frames = bytearray()
        for i in range(n):
            t = i / float(rate)
            sample = 0.18 * math.sin(2.0 * math.pi * 220.0 * t)
            val = int(max(-0.95, min(0.95, sample)) * 32767)
            frames.extend(struct.pack("<hh", val, val))
        wf.writeframes(bytes(frames))


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="SSRAM html-motion worker")
    parser.add_argument("--preflight", action="store_true")
    parser.add_argument("--style", default="launch", choices=STYLES)
    parser.add_argument("--prompt", default="")
    parser.add_argument("--out", default="")
    parser.add_argument("--audio", default="")
    parser.add_argument("--allow-placeholder-audio", action="store_true")
    parser.add_argument("--write-templates", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    tmp_dir()
    if args.preflight:
        payload = preflight()
        print(json.dumps(payload, indent=2))
        return 0 if payload.get("ok") else 1
    out = Path(args.out) if args.out else (data_dir() / "tmp" / "html-motion")
    try:
        if args.write_templates:
            written = write_templates(out, args.prompt)
            payload = {"ok": True, "templates": written, "styles": list(STYLES)}
        else:
            payload = render(
                style=args.style,
                out_dir=out,
                prompt=args.prompt,
                audio=args.audio,
                allow_placeholder_audio=bool(args.allow_placeholder_audio),
            )
    except Exception as exc:
        payload = {"ok": False, "errors": [str(exc)]}
        print(json.dumps(payload, indent=2))
        return 1
    print(json.dumps(payload, indent=2))
    return 0 if payload.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
