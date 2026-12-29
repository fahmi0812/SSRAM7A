"""Fail-closed MOTION-01 / MOTION-02 anti-rewind gates."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from studio.anti_rewind import (  # noqa: E402
    detect_visual_pingpong,
    evaluate_visual_anti_rewind,
    sample_frame_hashes,
    validate_cel_schedule,
    validate_pose_sequence,
)
from studio.ssram_render import render_storyboard  # noqa: E402
from studio.video_qa import evaluate_video_qa  # noqa: E402


def _solid(path: Path, color: tuple[int, int, int], size=(1080, 1920)) -> Path:
    from PIL import Image, ImageDraw

    img = Image.new("RGB", size, color)
    draw = ImageDraw.Draw(img)
    draw.rectangle((40, 80, 200, 240), fill=(255 - color[0], 40, 40))
    img.save(path, format="PNG")
    return path


def _ffmpeg_pingpong(out: Path, a: Path, b: Path, hold: float = 0.22, cycles: int = 4) -> None:
    ffmpeg = shutil.which("ffmpeg")
    assert ffmpeg
    lst = out.with_suffix(".txt")
    lines = []
    for i in range(cycles):
        for p in (a, b):
            lines.append(f"file '{p}'")
            lines.append(f"duration {hold:.3f}")
    lines.append(f"file '{b}'")
    lst.write_text("\n".join(lines) + "\n", encoding="utf-8")
    cmd = [
        ffmpeg, "-nostdin", "-y", "-hide_banner", "-loglevel", "error", "-threads", "1",
        "-f", "concat", "-safe", "0", "-i", str(lst),
        "-f", "lavfi", "-i", "sine=frequency=196:sample_rate=44100:duration=3",
        "-vf", "fps=24,scale=1080:1920,format=yuv420p",
        "-c:v", "libx264", "-c:a", "aac", "-ac", "2", "-movflags", "+faststart", "-shortest", str(out),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(res.stderr)


class AntiRewindTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="ssram-antirewind-"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_motion01_02_rejects_abab_022(self) -> None:
        seq = {
            "shots": [
                {
                    "id": "s1",
                    "poses": [
                        {"id": "A", "hold_sec": 0.22},
                        {"id": "B", "hold_sec": 0.22},
                        {"id": "A", "hold_sec": 0.22},
                        {"id": "B", "hold_sec": 0.22},
                    ],
                }
            ]
        }
        res = validate_pose_sequence(seq)
        self.assertFalse(res["ok"], res)
        codes = set(res["codes"])
        self.assertTrue("MOTION-01" in codes or "MOTION-02" in codes, res)

    def test_monotonic_forward_passes(self) -> None:
        seq = {
            "shots": [
                {
                    "id": "s1",
                    "poses": [
                        {"id": "prep", "role": "prep", "hold_sec": 0.60},
                        {"id": "action", "role": "action", "hold_sec": 0.60},
                        {"id": "peak", "role": "peak", "hold_sec": 0.60},
                        {"id": "settle", "role": "settle", "hold_sec": 0.60},
                    ],
                }
            ]
        }
        res = validate_pose_sequence(seq)
        self.assertTrue(res["ok"], res)

    def test_cel_schedule_rejects_pingpong(self) -> None:
        sched = []
        for i, pid in enumerate(["A", "B", "A", "B"]):
            sched.append(
                {
                    "path": pid,
                    "pose_id": pid,
                    "shot_index": 0,
                    "duration_sec": 0.22,
                    "start_sec": i * 0.22,
                    "end_sec": (i + 1) * 0.22,
                }
            )
        res = validate_cel_schedule(sched)
        self.assertFalse(res["ok"], res)

    def test_visual_pingpong_mp4_rejected_by_video_qa(self) -> None:
        a = _solid(self.tmp / "a.png", (250, 10, 10))
        b = _solid(self.tmp / "b.png", (10, 10, 250))
        from PIL import Image, ImageDraw
        img_b = Image.open(b)
        ImageDraw.Draw(img_b).ellipse((400, 900, 900, 1500), fill=(255, 255, 0))
        img_b.save(b)
        mp4 = self.tmp / "pingpong.mp4"
        _ffmpeg_pingpong(mp4, a, b, hold=0.22, cycles=5)
        hashes = sample_frame_hashes(mp4)
        det = detect_visual_pingpong(hashes)
        vis = evaluate_visual_anti_rewind(mp4)
        qa = evaluate_video_qa(
            mp4_path=mp4,
            expected_width=1080,
            expected_height=1920,
            expected_fps=24,
            require_audio=True,
            allow_letterbox=True,
            check_anti_rewind=True,
        )
        self.assertTrue(det["detected"] or not vis["ok"] or not qa["ok"], {"det": det, "vis": vis, "qa": qa, "hashes": hashes})
        self.assertFalse(qa["ok"], qa)
        self.assertFalse(qa.get("anti_rewind_ok", True))

    def test_official_render_monotonic_passes(self) -> None:
        project = self.tmp / "proj"
        cels = project / "cels"
        cels.mkdir(parents=True)
        poses = [
            ("prep", "prep", (40, 40, 40)),
            ("action", "action", (40, 160, 40)),
            ("peak", "peak", (200, 180, 20)),
            ("settle", "settle", (40, 40, 180)),
        ]
        shots = []
        pose_rows = []
        for pid, role, color in poses:
            rel = f"cels/{pid}.png"
            _solid(project / rel, color)
            pose_rows.append({"id": pid, "role": role, "path": rel, "hold_sec": 1.00})
        shots.append({"id": "s1", "poses": pose_rows})
        (project / "storyboard.json").write_text(
            json.dumps({"width": 1080, "height": 1920, "fps": 30, "transition_sec": 0.26, "shots": shots}),
            encoding="utf-8",
        )
        out = self.tmp / "ok.mp4"
        res = render_storyboard(project, out, allow_placeholder_audio=True)
        self.assertTrue(res["ok"], res)
        self.assertTrue(res["video_qa_ok"], res)
        self.assertTrue(res["anti_rewind_ok"], res)
        self.assertTrue(out.is_file())


if __name__ == "__main__":
    unittest.main()
