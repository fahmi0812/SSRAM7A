"""Multi-clip assemble, delivery specs, hard cuts, silence, and OTIO export."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
MONOREPO = REPO_ROOT.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from studio.assemble import assemble_edit  # noqa: E402
from studio.anti_rewind import validate_pose_sequence  # noqa: E402
from studio.delivery_spec import check_delivery, check_delivery_defaults  # noqa: E402
from studio.ssram_render import render_storyboard  # noqa: E402
from studio.video_qa import evaluate_video_qa  # noqa: E402
from studio.word_sync import load_word_timings  # noqa: E402


def _data_dir() -> Path:
    raw = os.environ.get("SSRAM_DATA_DIR") or os.environ.get("MUSE7_DATA_DIR")
    root = Path(raw) if raw else Path.home() / ".ssram" / "assemble-test"
    root.mkdir(parents=True, exist_ok=True)
    tmp = root / "tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    os.environ["SSRAM_DATA_DIR"] = str(root)
    os.environ["TMPDIR"] = str(tmp)
    os.environ["TMP"] = str(tmp)
    os.environ["TEMP"] = str(tmp)
    return root


def _clip(path: Path, freq: float, seconds: float, color: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg", "-nostdin", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "lavfi", "-i", f"testsrc2=s=640x360:r=30:d={seconds:.3f}",
        "-f", "lavfi", "-i", f"sine=frequency={freq}:sample_rate=48000:duration={seconds:.3f}",
        "-vf", f"hue=h={int(freq) % 180}:s=1,drawbox=x='mod(t*80+{int(freq)},560)':y=40:w=60:h=60:color=white:t=fill",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-ar", "48000", "-shortest",
        str(path),
    ]
    subprocess.run(cmd, check=True, stdin=subprocess.DEVNULL)
    return path


def _probe(path: Path) -> dict:
    res = subprocess.run(
        ["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(path)],
        check=True, capture_output=True, text=True,
    )
    return json.loads(res.stdout)


class AssembleDeliveryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.data = _data_dir()
        self.tmp = Path(tempfile.mkdtemp(prefix="assemble-", dir=str(self.data / "tmp")))

    def test_three_clips_trim_native_audio_subtitles_rerender_and_otio(self) -> None:
        project = self.tmp / "ep"
        clips = project / "clips"
        clips.mkdir(parents=True)
        _clip(clips / "s01.mp4", 440, 4.0, "red")
        _clip(clips / "s02.mp4", 660, 4.0, "green")
        _clip(clips / "s03.mp4", 880, 4.0, "blue")
        (project / "edit.json").write_text(
            json.dumps(
                {
                    "width": 1080,
                    "height": 1920,
                    "fps": 30,
                    "sample_rate": 48000,
                    "transition_sec": 0,
                    "clips": [
                        {"path": "clips/s01.mp4", "in_sec": 1.0, "out_sec": 4.0},
                        {"path": "clips/s02.mp4", "in_sec": 1.0, "out_sec": 4.0},
                        {"path": "clips/s03.mp4", "in_sec": 1.0, "out_sec": 4.0},
                    ],
                }
            ),
            encoding="utf-8",
        )
        srt = project / "lines.srt"
        srt.write_text(
            "1\n00:00:00,000 --> 00:00:02,800\nClip one speaks\n\n"
            "2\n00:00:03,000 --> 00:00:05,800\nClip two speaks\n\n"
            "3\n00:00:06,000 --> 00:00:08,800\nClip three speaks\n",
            encoding="utf-8",
        )
        out = project / "render.mp4"
        res = assemble_edit(project, out, subtitles=str(srt))
        self.assertTrue(res["ok"], res)
        self.assertEqual(res.get("clip_count"), 3)
        self.assertEqual(res.get("audio_mode"), "native_clip_audio")
        self.assertTrue(res.get("subtitles_burned"))
        probe = _probe(out)
        video = next(s for s in probe["streams"] if s["codec_type"] == "video")
        audio = next(s for s in probe["streams"] if s["codec_type"] == "audio")
        self.assertEqual((int(video["width"]), int(video["height"])), (1080, 1920))
        self.assertEqual(int(audio["sample_rate"]), 48000)
        duration = float(probe["format"]["duration"])
        self.assertAlmostEqual(duration, 9.0, delta=0.08)
        # Each trimmed clip window must still be audible.
        for start in (0.4, 3.4, 6.4):
            wav = self.tmp / f"win-{start}.wav"
            subprocess.run(
                [
                    "ffmpeg", "-nostdin", "-y", "-hide_banner", "-loglevel", "error",
                    "-ss", f"{start:.2f}", "-t", "0.6", "-i", str(out), "-ac", "1", str(wav),
                ],
                check=True,
            )
            vol = subprocess.run(
                ["ffmpeg", "-nostdin", "-hide_banner", "-i", str(wav), "-af", "volumedetect", "-f", "null", "-"],
                capture_output=True, text=True,
            )
            self.assertIn("mean_volume:", vol.stderr)
            mean = float([ln for ln in vol.stderr.splitlines() if "mean_volume:" in ln][0].split("mean_volume:")[1].split()[0])
            self.assertGreater(mean, -40.0, vol.stderr)

        again = assemble_edit(project, out, subtitles=str(srt))
        self.assertTrue(again["ok"], again)
        self.assertEqual(again.get("clip_count"), 3)

        import opentimelineio as otio

        timeline = otio.adapters.read_from_file(str(project / "render.otio"))
        loaded = list(timeline.video_tracks()[0])
        self.assertEqual(len(loaded), 3)
        total = sum(c.duration().to_seconds() for c in loaded)
        self.assertAlmostEqual(total, 9.0, delta=0.08)

    def test_delivery_rejects_low_res_and_96khz(self) -> None:
        low = self.tmp / "low.mp4"
        subprocess.run(
            [
                "ffmpeg", "-nostdin", "-y", "-hide_banner", "-loglevel", "error",
                "-f", "lavfi", "-i", "testsrc2=s=360x640:r=24:d=3.2",
                "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=3.2",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-ar", "48000", "-shortest",
                str(low),
            ],
            check=True,
        )
        low_spec = check_delivery(low, ["ig_reels"])
        self.assertFalse(low_spec["ok"], low_spec)
        self.assertTrue(any("resolution" in e or "fps" in e for e in low_spec["errors"]), low_spec)
        self.assertFalse(check_delivery_defaults(low)["ok"])

        hot = self.tmp / "hot.mp4"
        subprocess.run(
            [
                "ffmpeg", "-nostdin", "-y", "-hide_banner", "-loglevel", "error",
                "-f", "lavfi", "-i", "testsrc2=s=1080x1920:r=30:d=3.2",
                "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=96000:duration=3.2",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-ar", "96000", "-shortest",
                str(hot),
            ],
            check=True,
        )
        hot_spec = check_delivery(hot, ["ig_reels"])
        self.assertFalse(hot_spec["ok"], hot_spec)
        self.assertTrue(any("48000" in e or "sample rate" in e for e in hot_spec["errors"]), hot_spec)

    def test_hard_cut_duration_and_word_sync_ass_numeric(self) -> None:
        from PIL import Image, ImageDraw

        project = self.tmp / "hard"
        cels = project / "cels"
        cels.mkdir(parents=True)
        poses = []
        for i, color in enumerate([(20, 20, 20), (20, 160, 20), (200, 180, 20)]):
            img = Image.new("RGB", (1080, 1920), color)
            ImageDraw.Draw(img).rectangle((80, 120, 400, 480), fill=(255, 255, 255))
            rel = f"cels/p{i}.png"
            img.save(project / rel)
            poses.append({"id": f"p{i}", "path": rel, "hold_sec": 2.0, "role": ["prep", "action", "peak"][i]})
        (project / "storyboard.json").write_text(
            json.dumps({"width": 1080, "height": 1920, "fps": 30, "transition_sec": 0, "shots": [{"id": "s1", "poses": poses}]}),
            encoding="utf-8",
        )
        wav = project / "master.wav"
        subprocess.run(
            ["ffmpeg", "-nostdin", "-y", "-hide_banner", "-loglevel", "error", "-f", "lavfi",
             "-i", "sine=frequency=246:sample_rate=48000:duration=6.2", "-ac", "2", str(wav)],
            check=True,
        )
        out = project / "hard.mp4"
        res = render_storyboard(project, out, audio=str(wav))
        self.assertTrue(out.is_file(), res)
        duration = float(_probe(out)["format"]["duration"])
        self.assertAlmostEqual(duration, 6.0, delta=0.08)
        self.assertNotAlmostEqual(duration, 5.5, delta=0.05)

        ass = self.tmp / "cue.ass"
        ass.write_text(
            "[Script Info]\nScriptType: v4.00+\n\n[Events]\n"
            "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
            "Dialogue: 0,0:00:00.00,0:00:01.00,Default,,0,0,0,,Hello world\n",
            encoding="utf-8",
        )
        words = load_word_timings(ass)
        self.assertEqual([w["word"] for w in words], ["Hello", "world"])
        srt = self.tmp / "num.srt"
        srt.write_text("1\n00:00:00,000 --> 00:00:01,000\n2026\n", encoding="utf-8")
        numeric = load_word_timings(srt)
        self.assertEqual([w["word"] for w in numeric], ["2026"])

    def test_animation_hold_and_intentional_silence(self) -> None:
        board = {
            "fps": 12,
            "animation": True,
            "shots": [{"id": "run", "poses": [
                {"id": "a", "hold_sec": 1 / 12},
                {"id": "b", "hold_sec": 1 / 12},
                {"id": "c", "hold_sec": 1 / 12},
                {"id": "d", "hold_sec": 1 / 12},
            ]}],
        }
        gate = validate_pose_sequence(board, enforce_min_hold=True, cel_animation=True)
        self.assertTrue(gate["ok"], gate)

        silent = self.tmp / "beat.mp4"
        subprocess.run(
            [
                "ffmpeg", "-nostdin", "-y", "-hide_banner", "-loglevel", "error",
                "-f", "lavfi", "-i", "testsrc2=s=1080x1920:r=30:d=4.0",
                "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=1.0",
                "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo:d=2.5",
                "-f", "lavfi", "-i", "sine=frequency=550:sample_rate=48000:duration=0.5",
                "-filter_complex", "[1:a][2:a][3:a]concat=n=3:v=0:a=1,loudnorm=I=-16:TP=-1.5:LRA=11[a]",
                "-map", "0:v", "-map", "[a]",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-ar", "48000", "-ac", "2",
                "-shortest", "-movflags", "+faststart",
                str(silent),
            ],
            check=True,
        )
        blocked = evaluate_video_qa(
            mp4_path=silent,
            expected_width=1080,
            expected_height=1920,
            expected_fps=30,
            audio_mode="real",
            allow_letterbox=True,
            check_anti_rewind=False,
        )
        self.assertFalse(blocked["ok"], blocked)
        self.assertTrue(any("silence" in str(e).lower() or "Dead silence" in str(e) for e in blocked.get("errors") or []), blocked)
        allowed = evaluate_video_qa(
            mp4_path=silent,
            expected_width=1080,
            expected_height=1920,
            expected_fps=30,
            audio_mode="real",
            allow_letterbox=True,
            check_anti_rewind=False,
            produce_meta={"intentional_silence": [{"start_sec": 1.0, "end_sec": 3.5, "reason": "wordless beat"}]},
        )
        self.assertTrue(allowed["ok"], allowed)


if __name__ == "__main__":
    unittest.main()
