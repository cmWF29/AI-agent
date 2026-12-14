"""Require ISO8601 at values in read-only runtime.stream drafts and no fabricated timestamps for empty slots."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from ai_new.modules.agent_common.clock.private import _clock  # noqa: E402
from ai_new.modules.agent_common.runtime import _route_stream  # noqa: E402


class FakeRuntime:
    def __init__(self, snapshot):
        self.snapshot = snapshot
        self.key = None

    def stream_get(self, key):
        self.key = key
        return self.snapshot


class Ctx:
    def __init__(self, snapshot):
        self.runtime = FakeRuntime(snapshot)
        self.clock = _clock


class RuntimeStreamIsoTest(unittest.TestCase):
    def test_active_epoch_at_becomes_iso(self):
        ctx = Ctx({"text": "草稿", "running": True, "at": 1000})
        out = _route_stream(ctx, {"key": "k"})
        self.assertEqual(ctx.runtime.key, "k")
        self.assertEqual(out["at"], _clock.iso(1000))
        self.assertEqual(out["text"], "草稿")
        self.assertTrue(out["running"])

    def test_zero_and_missing_at_remain_empty(self):
        for snapshot in (
            {"text": "", "running": False, "at": 0},
            {"text": "", "running": False},
            {"text": "", "running": False, "at": ""},
        ):
            out = _route_stream(Ctx(snapshot), {"key": "missing"})
            self.assertIsNone(out["at"], snapshot)

    def test_existing_iso_at_is_not_reformatted(self):
        iso = "2026-12-12T18:40:00+08:00"
        out = _route_stream(Ctx({"text": "x", "running": True, "at": iso}), {"key": "k"})
        self.assertEqual(out["at"], iso)

    def test_non_dict_snapshot_passes_through(self):
        ctx = Ctx("draft")
        self.assertEqual(_route_stream(ctx, {"key": "k"}), "draft")


if __name__ == "__main__":
    unittest.main()
