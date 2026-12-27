"""Remake viral audio: fetch-ref, decompile wav, reference/sync modes, fail-closed."""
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

from studio.audio_fx import measure_lufs  # noqa: E402
from studio.decompile import decompile_video  # noqa: E402
from studio.fetch_ref import fetch_reference  # noqa: E402
from studio.ssram_render import NO_AUDIO_ERROR, render_storyboard  # noqa: E402


def _data_dir() -> Path:
    raw = os.environ.get("SSRAM_DATA_DIR")
    root = Path(raw) if raw else Path.home() / ".ssram" / "remake-viral-audio-test"
    root.mkdir(parents=True, exist_ok=True)
    tmp = root / "tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    os.environ["SSRAM_DATA_DIR"] = str(root)
    os.environ["TMPDIR"] = str(tmp)
    os.environ["TMP"] = str(tmp)
    os.environ["TEMP"] = str(tmp)
    return root


def _tmp_snapshot() -> dict[str, int]:
    snap: dict[str, int] = {}
    root = Path("/tmp")
    if not root.is_dir():
        return snap
    for dirpath, dirnames, filenames in os.walk(root):
        for name in filenames:
            p = Path(dirpath) / name
            try:
                if p.is_file() and not p.is_symlink():
                    snap[str(p)] = p.stat().st_size
            except OSError:
                continue
    return snap


def _tmp_delta(before: dict[str, int], after: dict[str, int]) -> int:
    new_files = {k: v for k, v in after.items() if k not in before}
    grown = 0
    for k, v in after.items():
        if k in before and v > before[k]:
            grown += v - before[k]
    return sum(new_files.values()) + grown


def _solid(path: Path, color: tuple[int, int, int], size=(360, 640)) -> Path:
    img = Image.new("RGB", size, color)
    draw = ImageDraw.Draw(img)
    draw.rectangle((40, 80, 200, 240), fill=(255 - color[0], 40, 40))
    img.save(path, format="PNG")
    return path


def _write_wav(path: Path, freq: float, duration: float, *, volume: float = 0.42, rate: int = 48000, pulse: bool = False) -> Path:
    n = max(1, int(rate * duration))
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "w") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        frames = bytearray()
        for i in range(n):
            t = i / float(rate)
            env = 1.0
            if pulse:
                env = 1.0 if (t % 0.5) < 0.08 else 0.22
            sample = volume * env * (
                0.72 * math.sin(2.0 * math.pi * freq * t)
                + 0.22 * math.sin(2.0 * math.pi * freq * 2.0 * t)
            )
            val = int(max(-0.95, min(0.95, sample)) * 32767.0)
            frames.extend(struct.pack("<hh", val, val))
        wf.writeframes(bytes(frames))
    return path


def _make_reference_mp4(dest: Path) -> Path:
    ffmpeg = shutil.which("ffmpeg")
    assert ffmpeg, "ffmpeg required"
    dest.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        ffmpeg, "-nostdin", "-y", "-hide_banner", "-loglevel", "error", "-threads", "1",
        "-f", "lavfi", "-i", "color=c=red:s=360x640:d=1.2:r=24",
        "-f", "lavfi", "-i", "color=c=green:s=360x640:d=1.2:r=24",
        "-f", "lavfi", "-i", "sine=frequency=220:sample_rate=48000:duration=2.4",
        "-filter_complex",
        "[0:v][1:v]concat=n=2:v=1:a=0,format=yuv420p[v];"
        "[2:a]volume='if(lt(mod(t,0.5),0.08),1.0,0.25)':eval=frame,aformat=channel_layouts=stereo[a]",
        "-map", "[v]", "-map", "[a]",
        "-c:v", "libx264", "-c:a", "aac", "-shortest", "-movflags", "+faststart",
        str(dest),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, env=os.environ.copy())
    if res.returncode != 0 or not dest.is_file():
        raise RuntimeError(res.stderr or res.stdout)
    return dest


def _project(tmp: Path, *, dialogue: bool = False) -> Path:
    project = tmp / "proj"
    cels = project / "cels"
    cels.mkdir(parents=True, exist_ok=True)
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
    if dialogue:
        _write_wav(project / "line.wav", 330.0, 0.40, volume=0.04, rate=44100)
        board["shots"][0]["dialogue_audio"] = {"path": "line.wav", "volume": 0.08}
    (project / "storyboard.json").write_text(json.dumps(board), encoding="utf-8")
    return project


def _extract_wav(mp4: Path, dest: Path) -> Path:
    ffmpeg = shutil.which("ffmpeg")
    assert ffmpeg
    cmd = [
        ffmpeg, "-nostdin", "-y", "-hide_banner", "-loglevel", "error", "-threads", "1",
        "-i", str(mp4), "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(dest),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, env=os.environ.copy())
    if res.returncode != 0 or not dest.is_file():
        raise RuntimeError(res.stderr or res.stdout)
    return dest


def _rms_window(path: Path, start: float, end: float) -> float:
    with wave.open(str(path), "r") as wf:
        rate = wf.getframerate()
        nch = wf.getnchannels()
        sw = wf.getsampwidth()
        raw = wf.readframes(wf.getnframes())
    if sw != 2:
        raise RuntimeError("expected 16-bit wav")
    samples = []
    step = sw * nch
    i0 = max(0, int(start * rate))
    i1 = min(len(raw) // step, int(end * rate))
    acc = 0.0
    count = 0
    for i in range(i0, i1):
        val = struct.unpack_from("<h", raw, i * step)[0] / 32768.0
        acc += val * val
        count += 1
    if count <= 0:
        return 0.0
    return math.sqrt(acc / count)


class RemakeViralAudioTests(unittest.TestCase):
    def setUp(self) -> None:
        self.data = _data_dir()
        self.work = self.data / "tmp" / "remake-viral-suite"
        if self.work.exists():
            shutil.rmtree(self.work)
        self.work.mkdir(parents=True)

    def test_fetch_ref_local_mp4_and_honest_url_error(self) -> None:
        before = _tmp_snapshot()
        video = _make_reference_mp4(self.work / "local-ref.mp4")
        out = self.work / "fetched"
        payload = fetch_reference(str(video), out)
        self.assertTrue(payload.get("ok"), payload)
        wav = out / "reference_audio.wav"
        meta_path = out / "ref_meta.json"
        self.assertTrue((out / "ref.mp4").is_file())
        self.assertTrue(wav.is_file())
        self.assertTrue(meta_path.is_file())
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        for key in ("source_url", "audio_title", "creator", "duration_s", "has_audio", "audio_path"):
            self.assertIn(key, meta)
        self.assertTrue(meta["has_audio"])
        self.assertEqual(Path(meta["audio_path"]).name, "reference_audio.wav")
        with wave.open(str(wav), "r") as wf:
            self.assertEqual(wf.getframerate(), 48000)
            self.assertEqual(wf.getnchannels(), 2)
            self.assertEqual(wf.getsampwidth(), 2)
        self.assertFalse(str(payload.get("tmpdir") or "").startswith("/tmp"))

        bad = fetch_reference("https://example.invalid/private-login-walled-video", self.work / "bad-url")
        self.assertFalse(bad.get("ok"), bad)
        self.assertTrue(bad.get("error") or bad.get("code"))
        self.assertFalse((self.work / "bad-url" / "reference_audio.wav").is_file())
        after = _tmp_snapshot()
        self.assertEqual(_tmp_delta(before, after), 0, "fetch-ref wrote to /tmp")

        proc = subprocess.run(
            [sys.executable, str(REPO_ROOT / "studio" / "fetch_ref.py"), "https://127.0.0.1:1/missing", "--out", str(self.work / "cli-bad"), "--json"],
            capture_output=True,
            text=True,
            env=os.environ.copy(),
        )
        self.assertNotEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        err_payload = json.loads(proc.stdout)
        self.assertFalse(err_payload.get("ok"), err_payload)
        self.assertTrue(err_payload.get("hint") or err_payload.get("error"))

    def test_decompile_extracts_reference_audio(self) -> None:
        before = _tmp_snapshot()
        video = _make_reference_mp4(self.work / "decompile-ref.mp4")
        out = self.work / "decompiled"
        proc = subprocess.run(
            [
                sys.executable,
                str(REPO_ROOT / "studio" / "decompile.py"),
                str(video),
                "--out",
                str(out),
                "--mode",
                "remake",
                "--json",
            ],
            capture_output=True,
            text=True,
            env=os.environ.copy(),
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        payload = json.loads(proc.stdout)
        _ = decompile_video
        self.assertTrue(payload.get("ok"), payload)
        self.assertTrue((out / "VIDEO.md").is_file())
        self.assertTrue((out / "storyboard.json").is_file())
        wav = out / "reference_audio.wav"
        self.assertTrue(wav.is_file())
        board = json.loads((out / "storyboard.json").read_text(encoding="utf-8"))
        self.assertTrue(board.get("has_audio"))
        self.assertTrue(str(board.get("reference_audio_path") or "").endswith("reference_audio.wav"))
        md = (out / "VIDEO.md").read_text(encoding="utf-8")
        self.assertIn("has_audio: true", md)
        self.assertIn("reference_audio_path:", md)
        after = _tmp_snapshot()
        self.assertEqual(_tmp_delta(before, after), 0, "decompile wrote to /tmp")

    def test_reference_audio_solo_and_ducked_dialogue(self) -> None:
        project = _project(self.work / "solo")
        ref = _write_wav(self.work / "viral.wav", 196.0, 2.6, volume=0.40, pulse=False)
        out = self.work / "solo.mp4"
        res = render_storyboard(
            project,
            out,
            reference_audio=str(ref),
            audio_mode="reference_audio",
        )
        self.assertTrue(res["ok"], res)
        self.assertEqual(res.get("audio_mode"), "reference_audio")
        self.assertFalse(res.get("duck_reference"))
        lufs = measure_lufs(out)
        self.assertGreaterEqual(lufs, -16.6)
        self.assertLessEqual(lufs, -13.4)

        ducked_proj = _project(self.work / "ducked", dialogue=True)
        ducked_out = self.work / "ducked.mp4"
        ducked = render_storyboard(
            ducked_proj,
            ducked_out,
            reference_audio=str(ref),
            audio_mode="reference_audio",
        )
        self.assertTrue(ducked["ok"], ducked)
        self.assertEqual(ducked.get("audio_mode"), "reference_audio")
        self.assertTrue(ducked.get("duck_reference"))
        duck_wav = _extract_wav(ducked_out, self.work / "duck-audio.wav")
        # Dialogue sits on shot 1 (~0.00-0.68s). Compare a mid-dialogue window vs a later gap.
        duck_voice = _rms_window(duck_wav, 0.12, 0.42)
        duck_gap = _rms_window(duck_wav, 0.95, 1.35)
        self.assertGreater(duck_voice, 0.005)
        self.assertGreater(duck_gap, 0.01)
        duck_db = 20.0 * math.log10(max(duck_voice, 1e-9) / max(duck_gap, 1e-9))
        self.assertLess(duck_db, -5.0, f"dialogue window should duck near -8 dB, got {duck_db:.2f} dB")
        self.assertGreater(duck_db, -12.0, f"duck should stay near -8 dB, got {duck_db:.2f} dB")

        whoosh = _write_wav(ducked_proj / "whoosh.wav", 880.0, 0.20, volume=0.4, rate=44100)
        board = json.loads((ducked_proj / "storyboard.json").read_text(encoding="utf-8"))
        board["sfx"] = [{"path": whoosh.name, "at_sec": 0.9, "volume": 0.7}]
        (ducked_proj / "storyboard.json").write_text(json.dumps(board), encoding="utf-8")
        banned = render_storyboard(
            ducked_proj,
            self.work / "banned.mp4",
            reference_audio=str(ref),
            audio_mode="reference_audio",
        )
        self.assertFalse(banned["ok"], banned)
        self.assertIn("forbidden_sfx", " ".join(str(e) for e in (banned.get("errors") or [])).lower())

    def test_sync_for_platform_deliverables_and_sqlite_receipt(self) -> None:
        project = _project(self.work / "sync")
        ref_dir = self.work / "sync-ref"
        video = _make_reference_mp4(self.work / "sync-src.mp4")
        fetched = fetch_reference(str(video), ref_dir)
        self.assertTrue(fetched.get("ok"), fetched)
        ref = Path(fetched["audio_path"])
        out = self.work / "sync-out" / "render.mp4"
        out.parent.mkdir(parents=True, exist_ok=True)

        db = self.data / "ssram.db"
        bin_path = self.work / "ssram"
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
                str(bin_path), "render",
                "--mode", "remake",
                "--project", str(project),
                "--run", "sync-platform",
                "--output", str(out),
                "--audio-mode", "sync_for_platform",
                "--reference-audio", str(ref),
                "--source-url", "https://example.test/viral",
                "--audio-title", "Viral Hook",
                "--json",
            ],
            capture_output=True,
            text=True,
            env={**os.environ, "SSRAM_ROOT": str(MONOREPO), "SSRAM_DATA_DIR": str(self.data)},
        )
        self.assertEqual(render.returncode, 0, render.stdout + render.stderr)
        payload = json.loads(render.stdout)
        self.assertTrue(payload.get("ok"), payload)
        self.assertTrue(payload.get("video_qa_ok"), payload)
        self.assertTrue(payload.get("anti_rewind_ok"), payload)
        self.assertEqual(payload.get("audio_mode"), "sync_for_platform")
        self.assertTrue(payload.get("receipt_written"), payload)
        preview = out.parent / "preview_with_ref_audio.mp4"
        upload = out.parent / "upload_for_use_audio.mp4"
        link = out.parent / "sound_link.txt"
        self.assertTrue(preview.is_file(), payload)
        self.assertTrue(upload.is_file(), payload)
        self.assertTrue(link.is_file(), payload)
        text = link.read_text(encoding="utf-8")
        self.assertIn("source_url:", text)
        self.assertIn("audio_title:", text)
        self.assertIn("Viral Hook", text)
        con = sqlite3.connect(str(db))
        try:
            row = con.execute(
                "SELECT audio_mode, video_qa_ok, anti_rewind_ok FROM render_receipts WHERE run_id=?",
                ("sync-platform",),
            ).fetchone()
        finally:
            con.close()
        self.assertIsNotNone(row)
        self.assertEqual(row[0], "sync_for_platform")
        self.assertEqual(int(row[1]), 1)
        self.assertEqual(int(row[2]), 1)

    def test_normal_no_audio_still_fail_closed(self) -> None:
        project = _project(self.work / "silent")
        out = self.work / "silent.mp4"
        res = render_storyboard(project, out)
        self.assertFalse(res["ok"], res)
        self.assertIn(NO_AUDIO_ERROR, " ".join(res.get("errors") or []))
        self.assertFalse(out.is_file())

        proc = subprocess.run(
            [
                sys.executable,
                str(REPO_ROOT / "studio" / "ssram_render.py"),
                "--mode", "remake",
                "--project", str(project),
                "--output", str(out),
                "--json",
            ],
            capture_output=True,
            text=True,
            env=os.environ.copy(),
        )
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        payload = json.loads(proc.stdout)
        self.assertFalse(payload.get("ok"), payload)

        missing_ref = render_storyboard(
            project,
            self.work / "missing-ref.mp4",
            audio_mode="sync_for_platform",
        )
        self.assertFalse(missing_ref["ok"], missing_ref)


if __name__ == "__main__":
    unittest.main()
