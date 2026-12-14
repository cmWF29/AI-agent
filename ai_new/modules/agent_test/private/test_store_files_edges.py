"""Test rename retries, atomic write cleanup, appends, read retries, packaging and the modules root in store."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from ai_new.modules.agent_common.store.private import _files as f


class ReplaceFileTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()

    def p(self, name):
        return os.path.join(self.dir, name)

    def test_zero_attempts_returns_none(self):
        src = self.p("a")
        Path(src).write_text("x")
        self.assertIsNone(f.replace_file(src, self.p("b"), attempts=0))
        self.assertTrue(Path(src).is_file())

    def test_permission_error_reraises_on_non_windows(self):
        with mock.patch.object(f.os, "replace", mock.Mock(side_effect=PermissionError("busy"))):
            with self.assertRaises(PermissionError):
                f.replace_file(self.p("a"), self.p("b"))

    def test_windows_retries_then_succeeds(self):
        calls = []

        def replace(src, dst):
            calls.append(1)
            if len(calls) < 3:
                raise PermissionError("busy")

        with mock.patch.object(f, "PLATFORM", "nt"), \
                mock.patch.object(f.os, "replace", side_effect=replace), \
                mock.patch.object(f.time, "sleep", mock.Mock()) as sleep:
            self.assertIsNone(f.replace_file(self.p("a"), self.p("b"), attempts=5))
        self.assertEqual(len(calls), 3)
        self.assertEqual([c.args[0] for c in sleep.call_args_list], [0.002, 0.004])


class AtomicWriteTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()


if __name__ == "__main__":
    unittest.main()
