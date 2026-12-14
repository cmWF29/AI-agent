"""Verify session-stuck-scan uses config.sessions.stuck_check.idle_minutes as its only default threshold."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ai_new.modules.agent import sessions as sess  # noqa: E402


class _Ctx:
    def __init__(self, value):
        self.value = value
        self.calls = []

    class api:  # noqa: N801 - Route stub only
        pass

    def _call(self, name, payload, caller=None):
        self.calls.append((name, payload))
        if name == "config.get":
            return {"value": self.value}
        raise AssertionError("unexpected call %s" % name)


def _ctx(value):
    ctx = _Ctx(value)
    ctx.api = type("A", (), {"call": staticmethod(ctx._call)})()
    return ctx


class StuckIdleDefaultTest(unittest.TestCase):
    def test_explicit_value_wins(self):
        ctx = _ctx(30)
        self.assertEqual(sess._idle_minutes(ctx, {"idle_minutes": 5}), 5)
        self.assertEqual(ctx.calls, [])

    def test_falls_back_to_single_config_default(self):
        ctx = _ctx(30)
        self.assertEqual(sess._idle_minutes(ctx, {}), 30)
        self.assertEqual(ctx.calls[0][1], {"key": "sessions.stuck_check.idle_minutes"})
        # Treat an empty string as omitted and fall back to configuration.
        self.assertEqual(sess._idle_minutes(_ctx(30), {"idle_minutes": ""}), 30)

    def test_absent_or_bad_config_degrades_to_zero(self):
        self.assertEqual(sess._idle_minutes(_ctx(None), {}), 0)
        self.assertEqual(sess._idle_minutes(_ctx(True), {}), 0)
        self.assertEqual(sess._idle_minutes(_ctx("30"), {}), 0)


if __name__ == "__main__":
    unittest.main()
