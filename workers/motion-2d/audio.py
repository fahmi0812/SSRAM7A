#!/usr/bin/env python3
"""Deterministic audio bed + viseme-aligned tones. Stdlib only."""

from __future__ import annotations

import math
import struct
import wave
from pathlib import Path

SAMPLE_RATE = 16000
SILENCE_FLOOR = 0.008
BED_AMP = 0.06
VOICE_AMP = 0.18


def _rms(samples: list[float]) -> float:
    if not samples:
        return 0.0
    return math.sqrt(sum(s * s for s in samples) / len(samples))


def viseme_freq(viseme: str) -> float:
    return {
        "A": 620.0,
        "E": 540.0,
        "I": 480.0,
        "O": 400.0,
        "U": 340.0,
        "M": 180.0,
        "rest": 0.0,
    }.get(viseme, 500.0)


def synthesize(timeline: dict, dest: Path) -> dict:
    duration = float(timeline.get("duration") or 6.0)
    n = int(duration * SAMPLE_RATE)
    samples = [0.0] * n

    # Non-silent ambience bed.
    for i in range(n):
        t = i / SAMPLE_RATE
        samples[i] += BED_AMP * math.sin(2 * math.pi * 174.0 * t)
        samples[i] += 0.02 * math.sin(2 * math.pi * 220.0 * t)

    dialogue_spans = []
    viseme_spans = []
    for scene in timeline.get("scenes") or []:
        for beat in scene.get("beats") or []:
            dialogue = (beat.get("dialogue") or "").strip()
            start = float(beat.get("start") or 0)
            end = float(beat.get("end") or 0)
            if dialogue:
                dialogue_spans.append((start, end, dialogue))
            for cue in beat.get("visemes") or []:
                viseme_spans.append(cue)
            # breathing pause marker: last 0.18s of beat stays bed-only

    viseme_spans = sorted(viseme_spans, key=lambda c: float(c.get("t") or 0))
    for idx, cue in enumerate(viseme_spans):
        t0 = float(cue.get("t") or 0)
        t1 = float(viseme_spans[idx + 1]["t"]) if idx + 1 < len(viseme_spans) else t0 + 0.08
        freq = viseme_freq(cue.get("viseme") or "rest")
        if freq <= 0:
            continue
        i0 = max(0, int(t0 * SAMPLE_RATE))
        i1 = min(n, int(t1 * SAMPLE_RATE))
        for i in range(i0, i1):
            tt = i / SAMPLE_RATE
            env = 0.5 - 0.5 * math.cos(2 * math.pi * ((i - i0) / max(i1 - i0, 1)))
            samples[i] += VOICE_AMP * env * math.sin(2 * math.pi * freq * tt)

    # Soft clip
    peak = max((abs(s) for s in samples), default=1.0)
    if peak > 0.95:
        samples = [s * 0.95 / peak for s in samples]

    dest.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(dest), "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        frames = b"".join(struct.pack("<h", int(max(-1.0, min(1.0, s)) * 32767)) for s in samples)
        wf.writeframes(frames)

    pause_rms = []
    speech_rms = []
    for start, end, _ in dialogue_spans:
        pause_a = max(0, int((end - 0.18) * SAMPLE_RATE))
        pause_b = min(n, int(end * SAMPLE_RATE))
        speech_a = max(0, int(start * SAMPLE_RATE))
        speech_b = min(n, int((start + 0.4) * SAMPLE_RATE))
        pause_rms.append(_rms(samples[pause_a:pause_b]))
        speech_rms.append(_rms(samples[speech_a:speech_b]))

    overall = _rms(samples)
    return {
        "path": str(dest),
        "duration": duration,
        "sample_rate": SAMPLE_RATE,
        "rms": overall,
        "non_silent": overall > SILENCE_FLOOR,
        "dialogue_spans": len(dialogue_spans),
        "pause_rms": pause_rms,
        "speech_rms": speech_rms,
        "breathing_pauses": all(p < s for p, s in zip(pause_rms, speech_rms)) if pause_rms else True,
        "silence_floor": SILENCE_FLOOR,
    }


def analyze_wav(path: Path) -> dict:
    with wave.open(str(path), "r") as wf:
        n = wf.getnframes()
        rate = wf.getframerate()
        raw = wf.readframes(n)
        samples = [struct.unpack_from("<h", raw, i)[0] / 32767.0 for i in range(0, len(raw), 2)]
    overall = _rms(samples)
    return {
        "duration": n / float(rate or 1),
        "rms": overall,
        "non_silent": overall > SILENCE_FLOOR,
        "sample_rate": rate,
    }
