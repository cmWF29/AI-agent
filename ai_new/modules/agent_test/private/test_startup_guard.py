"""Regression tests for the platform interpreter and dependency contract.

These tests cover two promises.
O11 rejects Python versions below 3.13 and prints the required version.
O12 freezes third-party dependencies to reproducible versions.
"""
from __future__ import annotations

import io
import re
import sys
import unittest
from contextlib import redirect_stderr
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

import agent_start  # noqa: E402


class StartupVersionGuardTest(unittest.TestCase):
    def test_below_minimum_refuses_and_prints_requirement(self):
        buf = io.StringIO()
        with redirect_stderr(buf):
            ok = agent_start._require_python((3, 11, 0))
        self.assertFalse(ok)
        self.assertIn("3.13", buf.getvalue())
        self.assertIn("3.11", buf.getvalue())

    def test_minimum_and_above_pass(self):
        for ver in ((3, 13, 0), (3, 13, 16), (3, 14, 0), (4, 0, 0)):
            self.assertTrue(agent_start._require_python(ver), ver)

    def test_main_returns_two_when_running_below_minimum(self):
        original = sys.version_info
        sys.version_info = (3, 11, 0, "final", 0)  # Simulate an older interpreter.
        try:
            with redirect_stderr(io.StringIO()):
                self.assertEqual(agent_start.main(), 2)
        finally:
            sys.version_info = original


class RequirementsLockTest(unittest.TestCase):
    def _pins(self, name):
        text = (ROOT / "scripts" / name).read_text(encoding="utf-8")
        out = {}
        for line in text.splitlines():
            line = line.split("#", 1)[0].strip()
            m = re.match(r"^([A-Za-z0-9_.\-]+)==([^\s;]+)$", line)
            if m:
                out[m.group(1).lower()] = m.group(2)
        return out

    def test_lock_pins_every_core_dependency_exactly(self):
        pins = self._pins("requirements.lock")
        self.assertTrue(pins, "requirements.lock must contain at least one pin")
        text = (ROOT / "scripts" / "requirements.txt").read_text(encoding="utf-8")
        names = [ln.split("#", 1)[0].strip().lower().split("==")[0]
                 for ln in text.splitlines() if ln.split("#", 1)[0].strip()]
        self.assertTrue(names)
        for name in names:
            self.assertIn(name, pins, "Missing core dependency %s in lockfile" % name)
            self.assertRegex(pins[name], r"^\d", "%s needs an exact version" % name)

    def test_lock_has_no_range_operators(self):
        for name in ("requirements.lock", "requirements.txt"):
            text = (ROOT / "scripts" / name).read_text(encoding="utf-8")
            body = "\n".join(ln.split("#", 1)[0] for ln in text.splitlines())
            self.assertNotRegex(body, r"[<>~^]=?", "%s must not use a floating version range" % name)


if __name__ == "__main__":
    unittest.main()
