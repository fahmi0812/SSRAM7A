"""Word-level kinetic ASS, tighten-voice, procedural BGM, LUFS, SQLite receipt."""
from __future__ import annotations

import json
import math
import os
import shutil
import sqlite3
import struct
import subprocess
import sys
import unittest
import wave
from pathlib import Path

from PIL import Image, ImageDraw

REPO_ROOT = Path(__file__).resolve().parent.parent
MONOREPO = REPO_ROOT.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from studio.audio_fx import generate_bgm, lufs_ok, measure_lufs, tighten_voice  # noqa: E402
from studio.ssram_render import render_storyboard  # noqa: E402
from studio.word_sync import kinetic_ass, load_word_timings, resolve_storyboard_triggers  # noqa: E402


def _data_dir() -> Path:
    raw = os.environ.get("SSRAM_DATA_DIR")
    root = Path(raw) if raw else Path.home() / ".ssram" / "word-sync-test"
    root.mkdir(parents=True, exist_ok=True)
    tmp = root / "tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    os.environ["SSRAM_DATA_DIR"] = str(root)
    os.environ["TMPDIR"] = str(tmp)
    os.environ["TMP"] = str(tmp)
    os.environ["TEMP"] = str(tmp)
    return root


def _solid(path: Path, color: tuple[int, int, int], size=(360, 640)) -> Path:
    img = Image.new("RGB", size, color)
    draw = ImageDraw.Draw(img)
    draw.rectangle((40, 80, 200, 240), fill=(255 - color[0], 40, 40))
    img.save(path, format="PNG")
    return path


def _write_wav(path: Path, freq: float, duration: float, *, volume: float = 0.42, rate: int = 44100, silence_pad: float = 0.0) -> Path:
    n = max(1, int(rate * duration))
    pad = int(rate * silence_pad)
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "w") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        frames = bytearray()
        for _ in range(pad):
            frames.extend(struct.pack("<hh", 0, 0))
        for i in range(n):
            t = i / float(rate)
            sample = volume * (
                0.72 * math.sin(2.0 * math.pi * freq * t)
                + 0.22 * math.sin(2.0 * math.pi * freq * 2.0 * t)
            )
            val = int(max(-0.95, min(0.95, sample)) * 32767.0)
            frames.extend(struct.pack("<hh", val, val))
        for _ in range(pad):
            frames.extend(struct.pack("<hh", 0, 0))
        wf.writeframes(bytes(frames))
    return path


def _project(tmp: Path) -> Path:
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
        "shots": [
            {
                "id": "s1",
                "poses": pose_rows[:2],
                "sfx": [],
                "props": [{"id": "bulb", "trigger_word": "fokus"}],
            },
            {"id": "s2", "poses": pose_rows[2:], "markers": [{"id": "hit", "at_ms": 1400}]},
        ],
    }
    (project / "storyboard.json").write_text(json.dumps(board), encoding="utf-8")
    return project


class WordSyncAudioFxTests(unittest.TestCase):
    def setUp(self) -> None:
        self.data = _data_dir()
        self.tmp = self.data / "tmp" / "word-sync-suite"
        if self.tmp.exists():
            shutil.rmtree(self.tmp)
        self.tmp.mkdir(parents=True)

    def test_json_and_srt_word_timings(self) -> None:
        js = self.tmp / "words.json"
        js.write_text(
            json.dumps(
                [
                    {"word": "Kita", "start_ms": 0, "end_ms": 280},
                    {"word": "fokus", "start_ms": 280, "end_ms": 620},
                    {"word": "dulu", "start_ms": 620, "end_ms": 900},
                ]
            ),
            encoding="utf-8",
        )
        words = load_word_timings(js)
        self.assertEqual(len(words), 3)
        ass = kinetic_ass(words, width=360, height=640)
        self.assertIn(r"{\k", ass)
        self.assertIn("fokus", ass)
        self.assertIn("&H0000FFFF", ass)

        srt = self.tmp / "lines.srt"
        srt.write_text(
            "1\n00:00:00,000 --> 00:00:01,200\nKita fokus dulu\n",
            encoding="utf-8",
        )
        derived = load_word_timings(srt)
        self.assertEqual([w["word"] for w in derived], ["Kita", "fokus", "dulu"])
        self.assertGreater(derived[-1]["end_ms"], derived[0]["start_ms"])
        board = resolve_storyboard_triggers(
            {"shots": [{"props": [{"id": "bulb", "trigger_word": "fokus"}]}]},
            words,
        )
        self.assertEqual(board["shots"][0]["props"][0]["at_ms"], 280)

    def test_tighten_voice_and_procedural_bgm_lufs_receipt(self) -> None:
        project = _project(self.tmp)
        master = _write_wav(project / "master.wav", 246.0, 2.2, volume=0.45, silence_pad=0.35)
        tightened = tighten_voice(master, self.tmp / "tight.wav")
        self.assertTrue(tightened.is_file())
        with wave.open(str(master), "r") as src, wave.open(str(tightened), "r") as dst:
            self.assertLessEqual(dst.getnframes(), src.getnframes())

        bgm = generate_bgm("lofi", 2.4, self.tmp / "bgm.wav", bpm=78)
        self.assertTrue(Path(bgm["path"]).is_file())

        words = self.tmp / "words.json"
        words.write_text(
            json.dumps(
                [
                    {"word": "Kita", "start_ms": 0, "end_ms": 300},
                    {"word": "fokus", "start_ms": 300, "end_ms": 700},
                    {"word": "sekarang", "start_ms": 700, "end_ms": 1200},
                ]
            ),
            encoding="utf-8",
        )
        srt = self.tmp / "words.srt"
        srt.write_text("1\n00:00:00,000 --> 00:00:01,400\nKita fokus sekarang\n", encoding="utf-8")

        out = self.tmp / "mixed.mp4"
        res = render_storyboard(
            project,
            out,
            audio=str(master),
            word_timings=str(words),
            tighten=True,
            procedural_bgm="cinematic",
            bgm_bpm=72,
        )
        self.assertTrue(res["ok"], res)
        self.assertTrue(res["video_qa_ok"], res)
        self.assertTrue(res["anti_rewind_ok"], res)
        self.assertEqual(res.get("audio_mode"), "mixed_procedural")
        ok, lufs = lufs_ok(out, target=-16.0, tol=3.0)
        self.assertTrue(ok, f"LUFS {lufs} not near -16")
        measured = measure_lufs(out)
        self.assertLess(abs(measured + 16.0), 3.0)

        # SRT kinetic path also renders.
        out_srt = self.tmp / "mixed-srt.mp4"
        res_srt = render_storyboard(
            project,
            out_srt,
            audio=str(master),
            word_timings=str(srt),
            tighten=True,
            procedural_bgm="upbeat",
        )
        self.assertTrue(res_srt["ok"], res_srt)

        db = self.data / "ssram.db"
        bin_path = self.tmp / "ssram"
        build = subprocess.run(
            ["go", "build", "-o", str(bin_path), "./cmd/ssram"],
            cwd=str(MONOREPO),
            capture_output=True,
            text=True,
            env={**os.environ, "CGO_ENABLED": "0", "SSRAM_ROOT": str(MONOREPO), "SSRAM_DATA_DIR": str(self.data)},
        )
        self.assertEqual(build.returncode, 0, build.stderr)
        render = subprocess.run(
            [
                str(bin_path),
                "render",
                "--mode",
                "komik",
                "--project",
                str(project),
                "--run",
                "word-sync",
                "--output",
                str(self.tmp / "cli.mp4"),
                "--audio",
                str(master),
                "--word-timings",
                str(words),
                "--tighten-voice",
                "--procedural-bgm",
                "lofi",
                "--bgm-bpm",
                "80",
                "--json",
            ],
            capture_output=True,
            text=True,
            env={**os.environ, "SSRAM_ROOT": str(MONOREPO), "SSRAM_DATA_DIR": str(self.data)},
        )
        self.assertEqual(render.returncode, 0, render.stdout + render.stderr)
        payload = json.loads(render.stdout)
        self.assertTrue(payload.get("ok"), payload)
        self.assertTrue(payload.get("receipt_written"), payload)
        self.assertEqual(payload.get("audio_mode"), "mixed_procedural")
        con = sqlite3.connect(str(db))
        try:
            row = con.execute(
                "SELECT audio_mode, video_qa_ok, anti_rewind_ok FROM render_receipts WHERE run_id=?",
                ("word-sync",),
            ).fetchone()
        finally:
            con.close()
        self.assertIsNotNone(row)
        self.assertEqual(row[0], "mixed_procedural")
        self.assertEqual(int(row[1]), 1)
        self.assertEqual(int(row[2]), 1)


if __name__ == "__main__":
    unittest.main()
