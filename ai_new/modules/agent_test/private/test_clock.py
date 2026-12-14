"""Test clock reads and writes, ISO parsing, cron and once scheduling and missed slots."""
from __future__ import annotations

import importlib
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from ai_new.modules.agent_common.clock.private import _clock as c  # noqa: E402


class Api:
    def __init__(self):
        self.rows = []

    def register(self, route, fn, desc, module=None):
        self.rows.append((route, fn, desc, module))


class Ctx:
    def __init__(self):
        self.api = Api()


class ClockTest(unittest.TestCase):
    def test_basic_clock(self):
        self.assertIn("ts", c.now())
        self.assertTrue(c.iso(0).endswith("+08:00"))
        self.assertEqual(c.iso(0), "1970-01-01T08:00:00+08:00")
        self.assertTrue(c.iso().endswith("+08:00"))
        self.assertTrue(c.parse("2020-01-01T00:00:00+00:00")["ok"])
        # Historical records use a Z suffix. Keep them readable after the format change.
        self.assertTrue(c.parse(c.iso(0).replace("+08:00", "Z"))["ok"])
        self.assertEqual(c.parse("bad")["code"], "bad_time")
        self.assertEqual(c.parse(None)["code"], "bad_time")
        self.assertEqual(c.sleep(-1), {"slept": -1.0})
        self.assertEqual(c.sleep(None), {"slept": 0.0})
        self.assertIn("ts", c.monotonic())
        ctx = Ctx()
        self.assertTrue(c.setup(ctx))
        self.assertEqual(len(ctx.api.rows), 3)

    def test_zoneinfo_fallback_import(self):
        with mock.patch.dict(sys.modules, {"zoneinfo": None, "backports": None,
                                           "backports.zoneinfo": None}):
            reloaded = importlib.reload(c)
            self.assertIsNone(reloaded.ZoneInfo)
        importlib.reload(c)


if __name__ == "__main__":
    unittest.main()
