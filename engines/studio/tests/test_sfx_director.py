"""Tests for 3-layer SFX director, forbidden stingers, and mastered mix smoke."""
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core.resource_governor import ResourceGovernor
from core.resource_reaper import ResourceReaper
from core.taint_guard import TaintGuard
from core.wave_coordinator import WaveCoordinator
from studio.sfx_director import (
    FORBIDDEN_SFX,
    build_audio_mix_filter,
    contains_forbidden_sfx,
    plan_sfx,
    resolve_audio_filter,
)
from studio.video_qa import detect_loudness_jumps, detect_silence_intervals


def _tmp_root() -> Path:
    data_dir = Path(os.environ.get("MUSE7_DATA_DIR") or (Path.home() / ".muse7")).expanduser()
    tmp_dir = Path(os.environ.get("TMPDIR") or (data_dir / "tmp")).expanduser()
    tmp_dir.mkdir(parents=True, exist_ok=True)
    return tmp_dir


def _scenes():
    return [
        {
            "scene_id": "S01",
            "duration_sec": 1.0,
            "narration": "Hook di studio.",
            "camera": {"beat_intensity": "calm", "process_phase": "setup"},
        },
        {
            "scene_id": "S02",
            "duration_sec": 1.0,
            "narration": "Langkah di lorong.",
            "camera": {"beat_intensity": "build", "process_phase": "travel_or_process"},
        },
        {
            "scene_id": "S03",
            "duration_sec": 1.0,
            "narration": "Impact reveal.",
            "camera": {"beat_intensity": "climax", "process_phase": "impact"},
        },
    ]


class TestSfxDirector(unittest.TestCase):
    def test_plan_has_three_layers_and_safe_dip(self):
        plan = plan_sfx(_scenes(), improve_mode="auto", intensity="brutal")
        self.assertEqual(plan["layers"], ("ambience", "foley_stinger", "tension_duck"))
        self.assertEqual(plan["ambience_lufs"], -28.0)
        dips = [c for c in plan["cues"] if int(c.get("tension_dip_ms") or 0) > 0]
        self.assertTrue(dips)
        for cue in dips:
            self.assertGreaterEqual(int(cue["tension_dip_ms"]), 130)
            self.assertLessEqual(int(cue["tension_dip_ms"]), 160)
            self.assertEqual(float(cue["tension_dip_db"]), -27.0)
        blob = str(plan["cues"]) + plan["location_bed"]
        self.assertFalse(contains_forbidden_sfx(blob))
        for tok in FORBIDDEN_SFX:
            self.assertNotIn(tok, blob)

    def test_manual_keeps_bare_tts(self):
        spec = resolve_audio_filter(2.0, improve_mode="manual", scenes=_scenes())
        self.assertEqual(spec["mode"], "manual")
        self.assertIn("highpass=f=80", spec["af"])
        self.assertIn("loudnorm=I=-16", spec["af"])
        self.assertEqual(spec["filter_complex"], "")

    def test_auto_graph_masters_and_forbids_banned_sfx(self):
        plan = plan_sfx(_scenes())
        graph, label = build_audio_mix_filter(3.0, plan, intensity="brutal")
        self.assertEqual(label, "aout")
        self.assertIn("sidechaincompress", graph)
        self.assertIn("alimiter=limit=0.95,loudnorm=I=-16:TP=-1.5:LRA=11", graph)
        self.assertIn("volume=enable=", graph)
        self.assertFalse(contains_forbidden_sfx(graph))
        for tok in ("whoosh", "glitch", "bass_drop"):
            self.assertNotIn(tok, graph)

    def test_gapped_tts_mix_stays_above_silence_gate(self):
        work = _tmp_root() / f"sfx_gap_{os.getpid()}"
        work.mkdir(parents=True, exist_ok=True)
        tts = work / "gapped.wav"
        out_mp4 = work / "gapped_mix.mp4"
        ffmpeg = shutil.which("ffmpeg")
        self.assertTrue(ffmpeg)
        synth = subprocess.run(
            [
                ffmpeg, "-nostdin", "-y", "-hide_banner", "-loglevel", "error",
                "-f", "lavfi", "-i", "sine=frequency=440:duration=4.0",
                "-af", "volume=0.35,volume=enable='gte(mod(t,2),1.55)':volume=0",
                "-ar", "48000", "-ac", "1", str(tts),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(synth.returncode, 0, synth.stderr)
        plan = plan_sfx(_scenes(), duration_sec=4.0)
        graph, label = build_audio_mix_filter(4.0, plan, intensity="brutal")
        cmd = [
            ffmpeg, "-nostdin", "-y", "-hide_banner", "-loglevel", "error",
            "-threads", "1", "-filter_threads", "1", "-filter_complex_threads", "1",
            "-f", "lavfi", "-i", "color=c=black:s=360x640:r=24:d=4.0",
            "-i", str(tts),
            "-filter_complex", graph,
            "-map", "0:v:0", "-map", f"[{label}]",
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-ar", "48000", "-ac", "2", "-t", "4.0", str(out_mp4),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, check=False)
        self.assertEqual(res.returncode, 0, res.stderr)
        intervals, _dur = detect_silence_intervals(out_mp4)
        long_sil = [iv for iv in intervals if (iv[1] - iv[0]) >= 0.20]
        self.assertEqual(long_sil, [], intervals)

    def test_ffmpeg_mix_passes_silence_loudness_and_rss(self):
        work = _tmp_root() / f"sfx_smoke_{os.getpid()}"
        work.mkdir(parents=True, exist_ok=True)
        tts = work / "tts.wav"
        out_wav = work / "mix.wav"
        out_mp4 = work / "mix.mp4"
        ffmpeg = shutil.which("ffmpeg")
        self.assertTrue(ffmpeg)
        synth = subprocess.run(
            [
                ffmpeg,
                "-nostdin",
                "-y",
                "-hide_banner",
                "-loglevel",
                "error",
                "-f",
                "lavfi",
                "-i",
                "sine=frequency=440:duration=3.0",
                "-af",
                "volume=0.35",
                "-ar",
                "48000",
                "-ac",
                "1",
                str(tts),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(synth.returncode, 0, synth.stderr)
        plan = plan_sfx(_scenes(), duration_sec=3.0)
        graph, label = build_audio_mix_filter(3.0, plan)
        cmd = [
            ffmpeg,
            "-nostdin",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-threads",
            "1",
            "-filter_threads",
            "1",
            "-filter_complex_threads",
            "1",
            "-f",
            "lavfi",
            "-i",
            "color=c=black:s=360x640:r=24:d=3.0",
            "-i",
            str(tts),
            "-filter_complex",
            graph,
            "-map",
            "0:v:0",
            "-map",
            f"[{label}]",
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-ar",
            "48000",
            "-ac",
            "2",
            "-t",
            "3.0",
            str(out_mp4),
        ]
        data_dir = Path(os.environ.get("MUSE7_DATA_DIR") or (Path.home() / ".muse7"))
        coord = WaveCoordinator(data_dir, ResourceGovernor(), ResourceReaper(data_dir), TaintGuard())
        wres = coord.run_worker(cmd, timeout_sec=60.0)
        self.assertEqual(wres.exit_code, 0, wres.stderr)
        self.assertLess(float(wres.peak_rss_mib), 235.0)
        self.assertTrue(out_mp4.is_file())
        intervals, _dur = detect_silence_intervals(out_mp4)
        long_sil = [iv for iv in intervals if (iv[1] - iv[0]) >= 0.20]
        self.assertEqual(long_sil, [], intervals)
        jumps = detect_loudness_jumps(
            out_mp4,
            [{"start_sec": 0.0, "end_sec": 1.0}, {"start_sec": 1.0, "end_sec": 2.0}, {"start_sec": 2.0, "end_sec": 3.0}],
        )
        self.assertFalse(any(j.get("fail") for j in jumps), jumps)
        wav_cmd = [
            ffmpeg,
            "-nostdin",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(out_mp4),
            "-vn",
            str(out_wav),
        ]
        subprocess.run(wav_cmd, capture_output=True, text=True, check=False)
        self.assertTrue(out_wav.is_file())


if __name__ == "__main__":
    unittest.main()
