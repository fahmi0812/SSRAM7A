import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ply2d_bridge import (  # noqa: E402
    assert_monotonic,
    convert,
    demo_views,
    turntable_angles,
)


class Ply2dBridgeTests(unittest.TestCase):
    def setUp(self):
        self._old_data = os.environ.get("SSRAM_DATA_DIR")
        self._old_tmp = os.environ.get("TMPDIR")
        env_base = os.environ.get("SSRAM_DATA_DIR")
        if env_base and not str(Path(env_base).resolve()).startswith("/tmp"):
            base = Path(env_base)
        else:
            base = Path.home() / ".ssram"
        base.mkdir(parents=True, exist_ok=True)
        self.data = Path(tempfile.mkdtemp(prefix="ply2d-", dir=str(base)))
        os.environ["SSRAM_DATA_DIR"] = str(self.data)
        os.environ["TMPDIR"] = str(self.data / "tmp")
        (self.data / "tmp").mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        if self._old_data is None:
            os.environ.pop("SSRAM_DATA_DIR", None)
        else:
            os.environ["SSRAM_DATA_DIR"] = self._old_data
        if self._old_tmp is None:
            os.environ.pop("TMPDIR", None)
        else:
            os.environ["TMPDIR"] = self._old_tmp

    def test_four_view_carve_strip_manifest_turntable(self):
        views = demo_views()
        view_dir = self.data / "views"
        view_dir.mkdir()
        for name, img in views.items():
            img.save(view_dir / f"{name}.png")
        out = self.data / "out"
        payload = convert(None, out, demo=True, frames=8, span=360.0, views_dir=view_dir)
        self.assertTrue(payload["ok"], payload)
        self.assertEqual(payload["format"], "ply2d-stack/1")
        self.assertTrue(Path(payload["strip"]).is_file())
        manifest_path = out / "demo.stack.json"
        self.assertTrue(manifest_path.is_file())
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertEqual(manifest["format"], "ply2d-stack/1")
        self.assertGreater(manifest["voxels"], 0)
        self.assertEqual(len(payload["frames"]), 8)
        for fp in payload["frames"]:
            self.assertTrue(Path(fp).is_file())
        assert_monotonic(payload["angles"])
        self.assertLess(payload["peak_rss_mib"], 120.0)
        self.assertFalse(str(payload["strip"]).startswith("/tmp/"))

    def test_monotonic_span_180(self):
        angles = turntable_angles(180.0, 5)
        assert_monotonic(angles)
        self.assertEqual(angles[0], 0.0)
        self.assertEqual(angles[-1], 180.0)

    def test_reject_ping_pong_rotation(self):
        with self.assertRaises(ValueError) as ctx:
            assert_monotonic([0, 45, 90, 45, 0])
        self.assertIn("MOTION-01", str(ctx.exception))
        with self.assertRaises(ValueError):
            assert_monotonic([0, 30, 60, 40, 80])


if __name__ == "__main__":
    unittest.main()
