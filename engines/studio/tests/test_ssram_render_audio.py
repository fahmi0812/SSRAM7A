"""Fail-closed real multi-track audio for official ssram_render."""
from __future__ import annotations

import json
import math
import shutil
import struct
import sys
import tempfile
import unittest
import wave
from pathlib import Path

from PIL import Image, ImageDraw

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from studio.ssram_render import NO_AUDIO_ERROR, render_storyboard  # noqa: E402
from studio.video_qa import evaluate_video_qa  # noqa: E402


def _solid(path: Path, color: tuple[int, int, int], size=(360, 640)) -> Path:
    img = Image.new("RGB", size, color)
    draw = ImageDraw.Draw(img)
    draw.rectangle((40, 80, 200, 240), fill=(255 - color[0], 40, 40))
    img.save(path, format="PNG")
    return path


def _write_wav(path: Path, freq: float, duration: float, *, volume: float = 0.35, rate: int = 44100) -> Path:
    n = max(1, int(rate * duration))
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "w") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        frames = bytearray()
        for i in range(n):
            t = i / float(rate)
            # Speech-like: fundamental + quieter odd harmonic, never digital silence.
            sample = volume * (
                0.72 * math.sin(2.0 * math.pi * freq * t)
                + 0.22 * math.sin(2.0 * math.pi * freq * 2.0 * t)
                + 0.06 * math.sin(2.0 * math.pi * freq * 3.0 * t)
            )
            val = int(max(-0.95, min(0.95, sample)) * 32767.0)
            frames.extend(struct.pack("<hh", val, val))
        wf.writeframes(bytes(frames))
    return path


def _project(tmp: Path, *, extra: dict | None = None) -> Path:
    project = tmp / "proj"
    cels = project / "cels"
    cels.mkdir(parents=True)
    poses = [
        ("prep", "prep", (40, 40, 40)),
        ("action", "action", (40, 160, 40)),
        ("peak", "peak", (200, 180, 20)),
        ("settle", "settle", (40, 40, 180)),
    ]
    pose_rows = []
    for pid, role, color in poses:
        rel = f"cels/{pid}.png"
        _solid(project / rel, color)
        pose_rows.append({"id": pid, "role": role, "path": rel, "hold_sec": 0.60})
    board = {
        "width": 360,
        "height": 640,
        "fps": 24,
        "transition_sec": 0.26,
        "shots": [{"id": "s1", "poses": pose_rows[:2]}, {"id": "s2", "poses": pose_rows[2:]}],
    }
    if extra:
        board.update(extra)
    (project / "storyboard.json").write_text(json.dumps(board), encoding="utf-8")
    return project


class SsramRenderAudioTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="ssram-audio-"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_no_audio_fail_closed(self) -> None:
        project = _project(self.tmp)
        out = self.tmp / "silent.mp4"
        res = render_storyboard(project, out)
        self.assertFalse(res["ok"], res)
        self.assertIn(NO_AUDIO_ERROR, " ".join(res.get("errors") or []))
        self.assertFalse(out.is_file())

    def test_forbidden_sfx_fail_closed(self) -> None:
        project = _project(self.tmp)
        whoosh = _write_wav(project / "whoosh.wav", 880.0, 0.25, volume=0.4)
        board = json.loads((project / "storyboard.json").read_text(encoding="utf-8"))
        board["sfx"] = [{"path": whoosh.name, "at_sec": 0.4, "volume": 0.7}]
        board["audio"] = "master.wav"
        _write_wav(project / "master.wav", 196.0, 2.4, volume=0.4)
        (project / "storyboard.json").write_text(json.dumps(board), encoding="utf-8")
        out = self.tmp / "forbidden.mp4"
        res = render_storyboard(project, out)
        self.assertFalse(res["ok"], res)
        blob = " ".join(str(e) for e in (res.get("errors") or [])).lower()
        self.assertIn("forbidden_sfx", blob)
        self.assertFalse(out.is_file())

    def test_per_shot_dialogue_ambience_sfx_passes(self) -> None:
        project = _project(self.tmp)
        _write_wav(project / "rara.wav", 220.0, 0.45, volume=0.45)
        _write_wav(project / "sari.wav", 330.0, 0.45, volume=0.45)
        _write_wav(project / "room.wav", 110.0, 0.80, volume=0.22)
        _write_wav(project / "chime.wav", 987.0, 0.18, volume=0.30)
        board = json.loads((project / "storyboard.json").read_text(encoding="utf-8"))
        board["shots"][0]["dialogue_audio"] = "rara.wav"
        board["shots"][1]["tts"] = "sari.wav"
        board["ambience"] = "room.wav"
        board["sfx"] = [{"path": "chime.wav", "at_sec": 1.10, "volume": 0.55}]
        (project / "storyboard.json").write_text(json.dumps(board), encoding="utf-8")
        out = self.tmp / "mixed.mp4"
        res = render_storyboard(project, out)
        self.assertTrue(res["ok"], res)
        self.assertTrue(res["video_qa_ok"], res)
        self.assertTrue(res["anti_rewind_ok"], res)
        self.assertEqual(res.get("audio_mode"), "mixed_3layer")
        self.assertGreaterEqual(int(res.get("audio_tracks_count") or 0), 4)
        qa = evaluate_video_qa(
            mp4_path=out,
            expected_width=360,
            expected_height=640,
            expected_fps=24,
            audio_mode="real",
            require_audio=True,
            allow_letterbox=True,
            check_anti_rewind=True,
        )
        self.assertTrue(qa["ok"], qa)
        self.assertTrue(out.is_file())

    def test_master_audio_flag_passes(self) -> None:
        project = _project(self.tmp)
        master = _write_wav(self.tmp / "master.wav", 246.0, 2.6, volume=0.42)
        out = self.tmp / "master.mp4"
        res = render_storyboard(project, out, audio=str(master))
        self.assertTrue(res["ok"], res)
        self.assertEqual(res.get("audio_mode"), "master_audio")
        self.assertEqual(int(res.get("audio_tracks_count") or 0), 1)
        self.assertTrue(res["video_qa_ok"], res)
        self.assertTrue(res["anti_rewind_ok"], res)

    def test_placeholder_only_when_explicit(self) -> None:
        project = _project(self.tmp)
        out = self.tmp / "placeholder.mp4"
        res = render_storyboard(project, out, allow_placeholder_audio=True)
        self.assertTrue(res["ok"], res)
        self.assertEqual(res.get("audio_mode"), "placeholder_audio")


if __name__ == "__main__":
    unittest.main()
