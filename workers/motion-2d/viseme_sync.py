#!/usr/bin/env python3
"""Map word-level timestamps onto viseme keyframes A E I O U M rest."""

from __future__ import annotations

from typing import Any, Dict, List, Sequence

from rig import VISEMES, letter_viseme


def visemes_from_words(words: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    cues: List[Dict[str, Any]] = []
    if not words:
        return [{"t": 0.0, "viseme": "rest"}]
    first = float(words[0].get("start_ms") or 0) / 1000.0
    if first > 0:
        cues.append({"t": 0.0, "viseme": "rest"})
    for item in words:
        word = str(item.get("word") or "")
        start = float(item.get("start_ms") or 0) / 1000.0
        end = float(item.get("end_ms") or item.get("start_ms") or 0) / 1000.0
        letters = [ch for ch in word if not ch.isspace()]
        if not letters:
            cues.append({"t": round(start, 4), "viseme": "rest"})
            continue
        span = max(end - start, 0.04)
        step = span / max(len(letters), 1)
        t = start
        for ch in letters:
            vis = letter_viseme(ch)
            if vis not in VISEMES:
                vis = "E"
            cues.append({"t": round(t, 4), "viseme": vis, "word": word})
            t += step
        cues.append({"t": round(end, 4), "viseme": "rest", "word": word})
    return cues


def lock_beat_visemes(beat: Dict[str, Any], words: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    start_ms = int(round(float(beat.get("start") or 0.0) * 1000.0))
    end_ms = int(round(float(beat.get("end") or 0.0) * 1000.0))
    window = [
        w
        for w in words
        if int(w.get("end_ms") or 0) >= start_ms and int(w.get("start_ms") or 0) <= end_ms
    ]
    out = dict(beat)
    out["visemes"] = visemes_from_words(window or words)
    out["word_locked"] = True
    return out
