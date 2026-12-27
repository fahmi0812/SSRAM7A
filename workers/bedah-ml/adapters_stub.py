"""Optional collection adapters. Heavy ML bedah does not need live harvest."""

from __future__ import annotations


class _Missing:
    HOT_URL = ""

    def parse_hot_items(self, payload):
        return []

    def __getattr__(self, name):
        raise RuntimeError(
            "live collection adapters are not bundled in workers/bedah-ml; "
            "use the Go trend fetcher or install the original TrendRadar tree"
        )


douyin = _Missing()
tiktok_embed = _Missing()
yt_shorts = _Missing()
