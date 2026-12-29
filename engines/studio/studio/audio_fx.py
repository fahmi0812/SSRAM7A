"""Voice tighten + deterministic procedural BGM. Zero external music files."""

import math
import os
import shutil
import struct
import subprocess
import wave
from pathlib import Path
from typing import Any, Dict, Optional, Sequence, Tuple

import numpy as np

from studio.sfx_director import contains_forbidden_sfx

SAMPLE_RATE = 48000
STYLES = ("lofi", "tech", "cinematic", "upbeat")
DEFAULT_BPM = {"lofi": 78, "tech": 112, "cinematic": 72, "upbeat": 124}

# MIDI-ish chord roots per style (scale degrees as semitone offsets from C).
PROGRESSIONS = {
    "lofi": [(0, 3, 7), (5, 8, 12), (7, 10, 14), (3, 7, 10)],
    "tech": [(0, 7, 12), (3, 7, 10), (5, 8, 12), (7, 10, 14)],
    "cinematic": [(0, 3, 7), (8, 12, 15), (5, 8, 12), (7, 10, 14)],
    "upbeat": [(0, 4, 7), (5, 9, 12), (7, 11, 14), (5, 9, 12)],
}


def _ensure_tmpdir() -> Path:
    data = os.environ.get("SSRAM_DATA_DIR") or os.environ.get("MUSE7_DATA_DIR")
    tmp = Path(data) / "tmp" if data else Path.home() / ".ssram" / "tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    os.environ["TMPDIR"] = str(tmp)
    os.environ["TMP"] = str(tmp)
    os.environ["TEMP"] = str(tmp)
    return tmp


def _ffmpeg() -> str:
    path = shutil.which("ffmpeg")
    if not path:
        raise RuntimeError("ffmpeg binary not found on PATH")
    return path


def _run(cmd: Sequence[str], *, timeout: int = 60) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    tmp = _ensure_tmpdir()
    env["TMPDIR"] = str(tmp)
    env["TMP"] = str(tmp)
    env["TEMP"] = str(tmp)
    return subprocess.run(
        list(cmd),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=timeout,
        env=env,
    )


def tighten_voice(src: Path, dest: Path) -> Path:
    """Safe silenceremove: -35 dB, 0.25s min silence, keep speech attacks."""
    src = Path(src)
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    filt = (
        "silenceremove="
        "start_periods=1:start_duration=0.25:start_threshold=-35dB:start_silence=0.04:"
        "stop_periods=-1:stop_duration=0.25:stop_threshold=-35dB:stop_silence=0.08:"
        "detection=rms"
    )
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
        str(src),
        "-af",
        filt,
        "-ac",
        "2",
        "-ar",
        str(SAMPLE_RATE),
        str(dest),
    ]
    res = _run(cmd, timeout=60)
    if res.returncode != 0 or not dest.is_file():
        raise RuntimeError(f"tighten-voice failed: {(res.stderr or res.stdout or '').strip()}")
    return dest


def _midi_hz(semitone: float, base: float = 130.81) -> float:
    return float(base * (2.0 ** (semitone / 12.0)))


def generate_bgm(
    style: str,
    duration: float,
    dest: Path,
    *,
    bpm: Optional[int] = None,
    seed: int = 7,
) -> Dict[str, Any]:
    style = str(style or "lofi").strip().lower()
    if style not in STYLES:
        raise ValueError(f"unknown procedural BGM style {style}")
    if contains_forbidden_sfx(style):
        raise ValueError("forbidden_sfx rejected fail-closed")
    bpm = int(bpm or DEFAULT_BPM[style])
    bpm = max(48, min(180, bpm))
    duration = max(0.6, float(duration))
    n = int(round(duration * SAMPLE_RATE))
    rng = np.random.default_rng(seed + bpm + len(style))
    t = np.arange(n, dtype=np.float64) / float(SAMPLE_RATE)
    beat = 60.0 / float(bpm)
    chords = PROGRESSIONS[style]
    left = np.zeros(n, dtype=np.float64)
    right = np.zeros(n, dtype=np.float64)

    # Pad / chord bed
    bar = beat * 4.0
    for i in range(n):
        chord = chords[int(t[i] / bar) % len(chords)]
        env = 0.55 + 0.45 * math.sin(2.0 * math.pi * t[i] / max(bar, 1e-6))
        sample_l = 0.0
        sample_r = 0.0
        for k, semi in enumerate(chord):
            hz = _midi_hz(semi + (0 if style != "cinematic" else -5))
            phase = 2.0 * math.pi * hz * t[i]
            tone = math.sin(phase) * (0.11 if style != "lofi" else 0.09)
            if style == "lofi":
                tone += 0.03 * math.sin(phase * 0.5)
            sample_l += tone * (0.92 if k != 1 else 0.7)
            sample_r += tone * (0.7 if k != 1 else 0.95)
        left[i] += sample_l * env
        right[i] += sample_r * env

    # Pulse / kick-ish percussion, never a whoosh/glitch/bass_drop
    pulse_amp = {"lofi": 0.10, "tech": 0.16, "cinematic": 0.08, "upbeat": 0.18}[style]
    for i in range(n):
        pos = t[i] % beat
        if pos < 0.045:
            click = math.sin(2.0 * math.pi * (90.0 if style != "tech" else 140.0) * pos)
            decay = math.exp(-pos * 38.0)
            left[i] += pulse_amp * click * decay
            right[i] += pulse_amp * click * decay * 0.92
        if style in {"tech", "upbeat"}:
            hat_pos = t[i] % (beat / 2.0)
            if hat_pos < 0.012:
                noise = float(rng.uniform(-1.0, 1.0))
                left[i] += 0.035 * noise
                right[i] += 0.03 * noise

    # Soft stereo width
    delay = int(0.012 * SAMPLE_RATE)
    if delay > 0:
        right[delay:] = 0.86 * right[delay:] + 0.14 * left[:-delay]

    peak = max(float(np.max(np.abs(left))), float(np.max(np.abs(right))), 1e-6)
    gain = 0.42 / peak
    left *= gain
    right *= gain

    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    _write_stereo_wav(dest, left, right, SAMPLE_RATE)
    return {
        "ok": True,
        "path": str(dest),
        "style": style,
        "bpm": bpm,
        "duration": duration,
        "sample_rate": SAMPLE_RATE,
        "channels": 2,
        "seed": seed,
    }


def _write_stereo_wav(path: Path, left: np.ndarray, right: np.ndarray, rate: int) -> None:
    n = min(len(left), len(right))
    frames = bytearray()
    for i in range(n):
        l = int(max(-0.95, min(0.95, float(left[i]))) * 32767.0)
        r = int(max(-0.95, min(0.95, float(right[i]))) * 32767.0)
        frames.extend(struct.pack("<hh", l, r))
    with wave.open(str(path), "w") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        wf.writeframes(bytes(frames))


def measure_lufs(path: Path) -> float:
    cmd = [
        _ffmpeg(),
        "-nostdin",
        "-hide_banner",
        "-threads",
        "1",
        "-i",
        str(path),
        "-af",
        "ebur128=framelog=verbose",
        "-f",
        "null",
        "-",
    ]
    res = _run(cmd, timeout=40)
    blob = (res.stderr or "") + "\n" + (res.stdout or "")
    # Prefer the summary Integrated loudness block.
    marker = "Integrated loudness:"
    idx = blob.rfind(marker)
    window = blob[idx:] if idx >= 0 else blob
    for line in window.splitlines():
        line = line.strip()
        if line.startswith("I:") and "LUFS" in line:
            try:
                return float(line.split("I:")[1].split("LUFS")[0].strip())
            except (IndexError, ValueError):
                continue
    raise RuntimeError(f"could not measure LUFS for {path}")


def lufs_ok(path: Path, *, target: float = -16.0, tol: float = 2.5) -> Tuple[bool, float]:
    value = measure_lufs(path)
    return abs(value - target) <= tol, value
