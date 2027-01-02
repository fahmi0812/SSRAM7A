"""Commercial-safe audio-first story-commerce storyboard planner.

Converts a narration timing file (.json / .srt / .vtt / .ass) into a
time-locked storyboard.json + STORY_PLAN.md with:
  - >= 0.55s hold floor and natural clause-aligned visual beats
  - 0-3s hook check and ~30s conflict/twist checkpoints for long retention
  - Single hero SKU lock (max 1 product per video)
  - Mandatory bilingual AI + affiliate disclosure
  - 3-point human QA checklist (story logic, character continuity, organic fit)

Pure Python stdlib. Commercial-safe native SSRAM7A implementation.
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

_HOME = Path(__file__).resolve().parent.parent
if str(_HOME) not in sys.path:
    sys.path.insert(0, str(_HOME))

from studio.word_sync import load_word_timings  # noqa: E402

MIN_HOLD_SEC = 0.55
DEFAULT_TARGET_BEAT_SEC = 3.5
TWIST_INTERVAL_SEC = 30.0
_SENTENCE_END_RE = re.compile(r"[.!?。！？;；]$")
_MULTI_SKU_SPLIT_RE = re.compile(r"\s*(?:,|;|/|\+|&|\band\b|\bdan\b)\s*", re.IGNORECASE)


def _ensure_tmpdir() -> Path:
    data = os.environ.get("SSRAM_DATA_DIR") or os.environ.get("MUSE7_DATA_DIR")
    tmp = Path(data) / "tmp" if data else Path.home() / ".ssram" / "tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    return tmp


def _validate_single_product(raw_product: str) -> Dict[str, Any]:
    cleaned = " ".join(str(raw_product or "").split()).strip()
    if not cleaned:
        return {
            "product": "",
            "single_product_ok": False,
            "warning": "no hero product specified; set --product to lock 1 SKU per story-commerce video",
        }
    parts = [p.strip() for p in _MULTI_SKU_SPLIT_RE.split(cleaned) if p.strip()]
    if len(parts) > 1:
        return {
            "product": cleaned,
            "single_product_ok": False,
            "warning": f"multiple products detected ({len(parts)}); story-commerce recommends strictly 1 hero SKU per video",
        }
    return {"product": cleaned, "single_product_ok": True, "warning": ""}


def allocate_audio_first_shots(
    words: Sequence[Dict[str, Any]],
    *,
    target_beat_sec: float = DEFAULT_TARGET_BEAT_SEC,
    min_hold_sec: float = MIN_HOLD_SEC,
) -> List[Dict[str, Any]]:
    """Group spoken words into visual beats aligned to real narration timestamps."""
    if not words:
        return []
    min_hold = max(MIN_HOLD_SEC, float(min_hold_sec))
    target = max(min_hold + 0.5, float(target_beat_sec))
    max_beat = max(target * 1.45, target + 1.5)

    shots: List[Dict[str, Any]] = []
    buf: List[Dict[str, Any]] = []
    shot_start = float(words[0]["start_ms"]) / 1000.0

    def flush(end_sec: float) -> None:
        nonlocal buf, shot_start
        if not buf:
            return
        dur = max(0.0, end_sec - shot_start)
        text = " ".join(str(w["word"]) for w in buf).strip()
        shots.append(
            {
                "index": len(shots) + 1,
                "start": round(shot_start, 3),
                "end": round(end_sec, 3),
                "duration": round(dur, 3),
                "narration": text,
                "word_count": len(buf),
            }
        )
        buf = []

    for i, item in enumerate(words):
        w_start = float(item["start_ms"]) / 1000.0
        w_end = float(item["end_ms"]) / 1000.0
        if not buf:
            shot_start = w_start
        buf.append(item)

        elapsed = w_end - shot_start
        next_gap = 0.0
        if i + 1 < len(words):
            next_gap = max(0.0, (float(words[i + 1]["start_ms"]) / 1000.0) - w_end)

        is_sentence_end = bool(_SENTENCE_END_RE.search(str(item["word"])))
        should_split = False
        if elapsed >= max_beat:
            should_split = True
        elif elapsed >= target and (is_sentence_end or next_gap >= 0.25):
            should_split = True
        elif elapsed >= min_hold and is_sentence_end and next_gap >= 0.45:
            should_split = True

        if should_split:
            flush(w_end)

    if buf:
        last_end = float(buf[-1]["end_ms"]) / 1000.0
        flush(last_end)

    # Merge any trailing micro-beat below min_hold into its predecessor.
    merged: List[Dict[str, Any]] = []
    for shot in shots:
        if merged and shot["duration"] < min_hold:
            prev = merged[-1]
            prev["end"] = shot["end"]
            prev["duration"] = round(max(0.0, prev["end"] - prev["start"]), 3)
            prev["narration"] = (prev["narration"] + " " + shot["narration"]).strip()
            prev["word_count"] = int(prev["word_count"]) + int(shot["word_count"])
        else:
            merged.append(shot)

    # If a single-shot track is still shorter than min_hold, clamp duration cleanly.
    if len(merged) == 1 and merged[0]["duration"] < min_hold:
        merged[0]["end"] = round(merged[0]["start"] + min_hold, 3)
        merged[0]["duration"] = round(min_hold, 3)

    for idx, shot in enumerate(merged, 1):
        shot["index"] = idx
        shot["motion_hint"] = "slow_push_in" if idx % 2 == 1 else "slow_pull_out"
    return merged


def compute_twist_checkpoints(total_duration: float, interval_sec: float = TWIST_INTERVAL_SEC) -> List[Dict[str, Any]]:
    """Recommend ~30s conflict/twist checkpoints for retention on >= 60s stories."""
    if total_duration < 60.0:
        return []
    checkpoints: List[Dict[str, Any]] = []
    t = interval_sec
    beat_no = 1
    while t <= total_duration - 15.0:
        checkpoints.append(
            {
                "checkpoint": beat_no,
                "target_sec": round(t, 2),
                "role": "escalation_or_twist",
                "note": f"Place conflict escalation or reveal near {int(round(t))}s to sustain completion rate.",
            }
        )
        t += interval_sec
        beat_no += 1
    return checkpoints


def build_story_commerce_plan(
    word_timings_path: Path | str,
    out_dir: Path | str,
    *,
    product: str = "",
    subtheme: str = "general-story",
    aspect: str = "9:16",
    target_beat_sec: float = DEFAULT_TARGET_BEAT_SEC,
) -> Dict[str, Any]:
    words = load_word_timings(word_timings_path)
    if not words:
        raise ValueError(f"no words parsed from {word_timings_path}")

    shots = allocate_audio_first_shots(words, target_beat_sec=target_beat_sec)
    total_duration = round(max(s["end"] for s in shots), 3) if shots else 0.0
    first_word_sec = round(float(words[0]["start_ms"]) / 1000.0, 3)
    hook_0_3s_ok = first_word_sec <= 0.5 and total_duration >= 3.0
    twists = compute_twist_checkpoints(total_duration)
    product_check = _validate_single_product(product)

    # Assign narrative beat tags cleanly across the allocated shots.
    product_shot_idx = max(1, int(round(len(shots) * 0.78))) if shots else 1
    for shot in shots:
        idx = int(shot["index"])
        if shot["start"] < 3.0:
            shot["beat_role"] = "hook_0_3s"
        elif idx == len(shots):
            shot["beat_role"] = "payoff_and_cta"
        elif product_check["product"] and idx == product_shot_idx:
            shot["beat_role"] = "organic_product_weave"
        else:
            shot["beat_role"] = "story_progression"
        shot["id"] = f"sc-{idx:02d}"
        shot["hold_sec"] = shot["duration"]
        shot["caption"] = shot["narration"]

    disclosure = {
        "ai_disclosure_required": True,
        "ai_label_en": "AI-generated visual storytelling.",
        "ai_label_id": "Visual cerita dibuat dengan bantuan AI.",
        "affiliate_disclosure_en": "Affiliate link / showcase product featured.",
        "affiliate_disclosure_id": "Tautan afiliasi / etalase produk ditampilkan.",
    }
    human_qa = {
        "story_logic_ok": None,
        "character_continuity_ok": None,
        "organic_product_fit_ok": None,
        "instructions": [
            "Check 1: Verify zero story logic holes or broken cause-and-effect.",
            "Check 2: Verify zero cross-shot character face or outfit drift.",
            "Check 3: Verify the hero product appears naturally in character life (never a hard ad read).",
        ],
    }

    dest = Path(out_dir)
    dest.mkdir(parents=True, exist_ok=True)
    storyboard = {
        "schema": "ssram.story_commerce.v1",
        "mode": "story-commerce",
        "subtheme": str(subtheme or "general-story").strip(),
        "aspect": aspect,
        "duration_s": total_duration,
        "word_timings_source": str(Path(word_timings_path).resolve()),
        "hook_0_3s_ok": hook_0_3s_ok,
        "first_word_sec": first_word_sec,
        "product": product_check["product"],
        "single_product_ok": product_check["single_product_ok"],
        "product_warning": product_check["warning"],
        "twist_checkpoints": twists,
        "disclosure": disclosure,
        "human_qa_checklist": human_qa,
        "shots": shots,
        "scenes": shots,
    }
    sb_path = dest / "storyboard.json"
    sb_path.write_text(json.dumps(storyboard, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    md_lines = [
        f"# Story-Commerce Plan — {storyboard['subtheme']}",
        "",
        f"- Duration: {total_duration:.2f}s ({len(shots)} audio-locked shots)",
        f"- Aspect: `{aspect}`",
        f"- First spoken word: {first_word_sec:.3f}s (`hook_0_3s_ok={hook_0_3s_ok}`)",
        f"- Hero SKU (1-product lock): `{product_check['product'] or '(unset)'}` (`single_product_ok={product_check['single_product_ok']}`)",
        f"- Disclosure: `{disclosure['ai_label_id']}` / `{disclosure['ai_label_en']}` + affiliate disclosure",
        "",
        "## Audio-Locked Shot Table",
        "",
        "| # | start | end | dur | role | motion | narration |",
        "| ---: | ---: | ---: | ---: | :--- | :--- | :--- |",
    ]
    for s in shots:
        snippet = s["narration"].replace("|", "/")[:90]
        md_lines.append(
            f"| {s['index']} | {s['start']:.2f} | {s['end']:.2f} | {s['duration']:.2f} | "
            f"{s['beat_role']} | {s['motion_hint']} | {snippet} |"
        )
    if twists:
        md_lines.extend(["", "## ~30s Conflict / Twist Checkpoints", ""])
        for tw in twists:
            md_lines.append(f"- Checkpoint #{tw['checkpoint']} at ~{tw['target_sec']:.0f}s — {tw['note']}")
    md_lines.extend(
        [
            "",
            "## 3-Point Human QA Gate (Before Export)",
            "",
            "- [ ] Story logic: no plot holes or broken cause-and-effect",
            "- [ ] Character continuity: no cross-shot face or outfit drift",
            "- [ ] Commerce fit: hero SKU feels earned inside character life (no hard ad read)",
            "",
        ]
    )
    md_path = dest / "STORY_PLAN.md"
    md_path.write_text("\n".join(md_lines), encoding="utf-8")

    return {
        "ok": True,
        "out_dir": str(dest),
        "storyboard": str(sb_path),
        "story_plan_md": str(md_path),
        "duration_s": total_duration,
        "shot_count": len(shots),
        "hook_0_3s_ok": hook_0_3s_ok,
        "single_product_ok": product_check["single_product_ok"],
        "product": product_check["product"],
        "product_warning": product_check["warning"],
        "twist_checkpoints": twists,
        "disclosure": disclosure,
        "human_qa_checklist": human_qa,
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="SSRAM audio-first story-commerce planner")
    parser.add_argument("--word-timings", required=True, help="path to JSON, SRT, VTT, or ASS timings")
    parser.add_argument("--out", default="", help="output project directory")
    parser.add_argument("--product", default="", help="single hero SKU name")
    parser.add_argument("--subtheme", default="general-story", help="story sub-theme label")
    parser.add_argument("--aspect", default="9:16", help="target aspect ratio")
    parser.add_argument("--target-beat", type=float, default=DEFAULT_TARGET_BEAT_SEC)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    out = Path(args.out) if args.out else (_ensure_tmpdir() / "story-plan")
    try:
        payload = build_story_commerce_plan(
            args.word_timings,
            out,
            product=args.product,
            subtheme=args.subtheme,
            aspect=args.aspect,
            target_beat_sec=args.target_beat,
        )
    except Exception as exc:
        payload = {"ok": False, "errors": [str(exc)]}
        print(json.dumps(payload, indent=2 if args.json else None))
        return 1
    print(json.dumps(payload, indent=2 if args.json else None))
    return 0


if __name__ == "__main__":
    sys.exit(main())
