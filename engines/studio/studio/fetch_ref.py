"""Fetch a viral reference video and extract the shared audio contract.

Downloads with yt-dlp when the source is a URL. Local MP4s skip the network
and go through the same reference_audio.wav + ref_meta.json extraction.
Writes only to --out or $SSRAM_DATA_DIR/tmp/ref/<slug> — never /tmp.
Never fabricates or swaps audio when a URL is private, login-walled, or missing.
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence
from urllib.parse import urlparse

_HOME = Path(__file__).resolve().parent.parent
if str(_HOME) not in sys.path:
    sys.path.insert(0, str(_HOME))

AUDIO_RATE = 48000
AUDIO_CHANNELS = 2
_URL_RE = re.compile(r"^https?://", re.I)
_SLUG_RE = re.compile(r"[^a-zA-Z0-9._-]+")
_PRIVATE_MARKERS = (
    "private video",
    "this video is private",
    "login required",
    "sign in",
    "signin",
    "members-only",
    "members only",
    "confirm your age",
    "http error 401",
    "http error 403",
    "requested format is not available",
    "video unavailable",
    "this video is not available",
    "login to",
    "please log in",
    "cookies",
)


def _ensure_tmpdir() -> Path:
    data = os.environ.get("SSRAM_DATA_DIR") or os.environ.get("MUSE7_DATA_DIR")
    tmp = Path(data) / "tmp" if data else Path.home() / ".ssram" / "tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    os.environ["TMPDIR"] = str(tmp)
    os.environ["TMP"] = str(tmp)
    os.environ["TEMP"] = str(tmp)
    return tmp


def _data_dir() -> Path:
    raw = os.environ.get("SSRAM_DATA_DIR") or os.environ.get("MUSE7_DATA_DIR")
    root = Path(raw) if raw else Path.home() / ".ssram"
    root.mkdir(parents=True, exist_ok=True)
    return root


def _ffmpeg() -> str:
    path = shutil.which("ffmpeg")
    if not path:
        raise RuntimeError("ffmpeg binary not found on PATH")
    return path


def _ffprobe() -> str:
    path = shutil.which("ffprobe")
    if not path:
        raise RuntimeError("ffprobe binary not found on PATH")
    return path


def _run(cmd: Sequence[str], *, timeout: int = 120) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    tmp = _ensure_tmpdir()
    env["TMPDIR"] = str(tmp)
    env["TMP"] = str(tmp)
    env["TEMP"] = str(tmp)
    return subprocess.run(
        list(cmd),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=timeout,
        env=env,
    )


def _fail(error: str, *, code: str, hint: str = "", extra: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    payload: Dict[str, Any] = {
        "ok": False,
        "error": error,
        "code": code,
        "hint": hint,
        "has_audio": False,
        "audio_path": "",
        "tmpdir": str(_ensure_tmpdir()),
    }
    if extra:
        payload.update(extra)
    return payload


def _is_under_tmp(path: Path) -> bool:
    try:
        resolved = path.resolve()
    except OSError:
        resolved = path
    text = str(resolved)
    return text == "/tmp" or text.startswith("/tmp/")


def slugify(raw: str) -> str:
    text = str(raw or "").strip()
    if _URL_RE.match(text):
        parsed = urlparse(text)
        text = (parsed.netloc + parsed.path).strip("/") or "ref"
    else:
        text = Path(text).stem or "ref"
    slug = _SLUG_RE.sub("-", text).strip("-._").lower()
    return (slug or "ref")[:80]


def default_out_dir(source: str) -> Path:
    return _data_dir() / "tmp" / "ref" / slugify(source)


def _looks_like_url(source: str) -> bool:
    return bool(_URL_RE.match(str(source or "").strip()))


def probe_media(path: Path) -> Dict[str, Any]:
    cmd = [
        _ffprobe(),
        "-v",
        "error",
        "-show_entries",
        "stream=codec_type,codec_name,sample_rate,channels",
        "-show_entries",
        "format=duration,size",
        "-show_entries",
        "format_tags=title,artist,comment",
        "-of",
        "json",
        str(path),
    ]
    res = _run(cmd, timeout=20)
    if res.returncode != 0:
        raise RuntimeError(f"ffprobe failed: {(res.stderr or b'').decode('utf-8', 'replace')}")
    data = json.loads((res.stdout or b"{}").decode("utf-8", "replace") or "{}")
    has_audio = False
    sample_rate = 0
    channels = 0
    for stream in data.get("streams") or []:
        if stream.get("codec_type") == "audio":
            has_audio = True
            try:
                sample_rate = int(stream.get("sample_rate") or 0)
            except (TypeError, ValueError):
                sample_rate = 0
            try:
                channels = int(stream.get("channels") or 0)
            except (TypeError, ValueError):
                channels = 0
            break
    fmt = data.get("format") or {}
    tags = fmt.get("tags") or {}
    duration = float(fmt.get("duration") or 0.0)
    return {
        "has_audio": has_audio,
        "sample_rate": sample_rate,
        "channels": channels,
        "duration_s": duration,
        "size": int(fmt.get("size") or 0),
        "title": str(tags.get("title") or ""),
        "artist": str(tags.get("artist") or ""),
    }


def extract_reference_wav(video: Path, dest: Path) -> Path:
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        _ffmpeg(),
        "-nostdin",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-threads",
        "1",
        "-i",
        str(video),
        "-vn",
        "-ac",
        str(AUDIO_CHANNELS),
        "-ar",
        str(AUDIO_RATE),
        "-c:a",
        "pcm_s16le",
        str(dest),
    ]
    res = _run(cmd, timeout=90)
    if res.returncode != 0 or not dest.is_file() or dest.stat().st_size <= 44:
        err = (res.stderr or res.stdout or b"").decode("utf-8", "replace").strip()
        raise RuntimeError(f"reference audio extract failed: {err or 'empty wav'}")
    return dest


def extract_silent_motion_ref(video: Path, dest: Path) -> Path:
    """Strip audio from a motion-reference clip using 1-thread stream copy."""
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        _ffmpeg(),
        "-nostdin",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-threads",
        "1",
        "-i",
        str(video),
        "-an",
        "-c:v",
        "copy",
        "-movflags",
        "+faststart",
        str(dest),
    ]
    res = _run(cmd, timeout=90)
    if res.returncode != 0 or not dest.is_file() or dest.stat().st_size <= 0:
        err = (res.stderr or res.stdout or b"").decode("utf-8", "replace").strip()
        raise RuntimeError(f"silent motion-ref extract failed: {err or 'empty mp4'}")
    return dest


def _yt_dlp() -> Optional[str]:
    return shutil.which("yt-dlp") or shutil.which("yt_dlp")


def _classify_download_error(blob: str) -> Dict[str, str]:
    low = blob.lower()
    if any(marker in low for marker in _PRIVATE_MARKERS):
        return {
            "code": "private_or_login",
            "error": "reference URL is private, login-walled, or unavailable",
            "hint": "Download is blocked. Provide the MP4 file instead of swapping in other audio.",
        }
    if "not found" in low or "404" in low or "unable to download" in low or "no video" in low:
        return {
            "code": "unreachable_url",
            "error": "reference URL could not be fetched",
            "hint": "Check the URL or provide a local MP4. Audio was not fabricated.",
        }
    return {
        "code": "download_failed",
        "error": "yt-dlp failed to download the reference",
        "hint": "Retry with a public URL or pass a local MP4. Audio was not fabricated.",
    }


def _download_url(url: str, dest_dir: Path) -> Dict[str, Any]:
    binary = _yt_dlp()
    if not binary:
        return _fail(
            "yt-dlp is not installed on PATH",
            code="yt_dlp_missing",
            hint="Install yt-dlp, or download the MP4 yourself and run ssram fetch-ref <local_video_path>.",
            extra={"source_url": url},
        )
    dest_dir.mkdir(parents=True, exist_ok=True)
    out_tmpl = str(dest_dir / "ref.%(ext)s")
    meta_cmd = [
        binary,
        "--no-playlist",
        "--skip-download",
        "--dump-json",
        "--no-warnings",
        url,
    ]
    meta_res = _run(meta_cmd, timeout=60)
    info: Dict[str, Any] = {}
    if meta_res.returncode == 0 and meta_res.stdout:
        try:
            info = json.loads(meta_res.stdout.decode("utf-8", "replace").splitlines()[0])
        except (json.JSONDecodeError, IndexError, ValueError):
            info = {}
    elif meta_res.returncode != 0:
        blob = ((meta_res.stderr or b"") + b"\n" + (meta_res.stdout or b"")).decode("utf-8", "replace")
        classified = _classify_download_error(blob)
        return _fail(
            classified["error"],
            code=classified["code"],
            hint=classified["hint"],
            extra={"source_url": url, "yt_dlp_stderr": blob.strip()[-800:]},
        )

    dl_cmd = [
        binary,
        "--no-playlist",
        "-f",
        "bv*+ba/b",
        "--merge-output-format",
        "mp4",
        "-o",
        out_tmpl,
        "--no-warnings",
        url,
    ]
    dl_res = _run(dl_cmd, timeout=180)
    video = dest_dir / "ref.mp4"
    if not video.is_file():
        candidates = sorted(dest_dir.glob("ref.*"))
        video_candidates = [p for p in candidates if p.suffix.lower() in {".mp4", ".mkv", ".webm", ".mov"}]
        if video_candidates:
            src = video_candidates[0]
            if src.suffix.lower() != ".mp4":
                remux = [
                    _ffmpeg(),
                    "-nostdin",
                    "-y",
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-threads",
                    "1",
                    "-i",
                    str(src),
                    "-c",
                    "copy",
                    str(video),
                ]
                remux_res = _run(remux, timeout=60)
                if remux_res.returncode != 0 or not video.is_file():
                    video = src
            else:
                video = src
    if dl_res.returncode != 0 or not video.is_file():
        blob = ((dl_res.stderr or b"") + b"\n" + (dl_res.stdout or b"")).decode("utf-8", "replace")
        classified = _classify_download_error(blob)
        return _fail(
            classified["error"],
            code=classified["code"],
            hint=classified["hint"],
            extra={"source_url": url, "yt_dlp_stderr": blob.strip()[-800:]},
        )
    if video.name != "ref.mp4":
        target = dest_dir / "ref.mp4"
        if video.resolve() != target.resolve():
            shutil.copy2(video, target)
        video = target
    return {"ok": True, "video": str(video), "info": info}


def fetch_reference(
    source: str,
    out_dir: Optional[Path] = None,
    *,
    silent_motion_ref: bool = False,
) -> Dict[str, Any]:
    _ensure_tmpdir()
    source = str(source or "").strip()
    if not source:
        return _fail("source URL or local video path required", code="missing_source")

    dest = Path(out_dir) if out_dir else default_out_dir(source)
    if _is_under_tmp(dest):
        return _fail(
            "refusing to write reference files under /tmp",
            code="tmp_forbidden",
            hint="Pass --out under $SSRAM_DATA_DIR/tmp/ref or another caller directory.",
        )
    dest.mkdir(parents=True, exist_ok=True)

    info: Dict[str, Any] = {}
    source_url = source if _looks_like_url(source) else ""
    if _looks_like_url(source):
        downloaded = _download_url(source, dest)
        if not downloaded.get("ok"):
            return downloaded
        video = Path(str(downloaded["video"]))
        info = downloaded.get("info") or {}
    else:
        local = Path(source).expanduser()
        if not local.is_file():
            return _fail(
                f"local video missing: {local}",
                code="local_missing",
                hint="Pass an existing MP4 path or a public http(s) URL.",
            )
        video = dest / "ref.mp4"
        if local.resolve() != video.resolve():
            shutil.copy2(local, video)

    try:
        media = probe_media(video)
    except Exception as exc:
        return _fail(str(exc), code="probe_failed", extra={"source_url": source_url, "video": str(video)})

    audio_path = dest / "reference_audio.wav"
    has_audio = bool(media.get("has_audio"))
    if has_audio:
        try:
            extract_reference_wav(video, audio_path)
        except Exception as exc:
            return _fail(
                str(exc),
                code="extract_failed",
                hint="The video has an audio stream but extraction failed. Audio was not fabricated.",
                extra={"source_url": source_url, "video": str(video)},
            )
    elif audio_path.exists():
        try:
            audio_path.unlink()
        except OSError:
            pass

    silent_motion_ref_path = ""
    if silent_motion_ref:
        silent_dest = dest / "motion_ref_silent.mp4"
        try:
            extract_silent_motion_ref(video, silent_dest)
            silent_motion_ref_path = str(silent_dest)
        except Exception as exc:
            return _fail(
                str(exc),
                code="silent_motion_ref_failed",
                hint="Could not strip audio from motion reference video.",
                extra={"source_url": source_url, "video": str(video)},
            )

    title = str(info.get("track") or info.get("title") or media.get("title") or Path(source).stem)
    creator = str(info.get("uploader") or info.get("creator") or info.get("channel") or media.get("artist") or "")
    duration = float(info.get("duration") or media.get("duration_s") or 0.0)
    meta = {
        "source_url": source_url or str(Path(source).resolve()),
        "audio_title": title,
        "creator": creator,
        "duration_s": round(duration, 3),
        "has_audio": has_audio,
        "audio_path": str(audio_path) if has_audio else "",
        "video_path": str(video),
        "silent_motion_ref_path": silent_motion_ref_path,
        "sample_rate": AUDIO_RATE if has_audio else 0,
        "channels": AUDIO_CHANNELS if has_audio else 0,
    }
    meta_path = dest / "ref_meta.json"
    meta_path.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    payload = {
        "ok": True,
        "out_dir": str(dest),
        "video": str(video),
        "ref_meta": str(meta_path),
        "tmpdir": str(_ensure_tmpdir()),
        **meta,
    }
    if not has_audio and not silent_motion_ref:
        payload["ok"] = False
        payload["error"] = "reference video has no audio stream"
        payload["code"] = "no_audio"
        payload["hint"] = "Pick a reference with a real soundtrack. Silent placeholders are not substituted."
    return payload


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="SSRAM viral reference fetcher")
    parser.add_argument("source", help="http(s) URL or local video path")
    parser.add_argument("--out", default="")
    parser.add_argument("--silent-motion-ref", action="store_true", help="also emit audio-stripped motion_ref_silent.mp4")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    out = Path(args.out) if args.out else None
    try:
        payload = fetch_reference(args.source, out, silent_motion_ref=bool(args.silent_motion_ref))
    except Exception as exc:
        payload = _fail(str(exc), code="fetch_ref_failed")
    print(json.dumps(payload, indent=2 if args.json else None))
    return 0 if payload.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
