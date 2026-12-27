"""Exercise replacement and retry semantics independently of the test host."""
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
        directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.src = directory / "source"
        self.dst = directory / "destination"
        self.src.write_bytes(b"new")
        self.dst.write_bytes(b"old")

    def test_invalid_attempts_rejected_before_replacement(self):
        with mock.patch.object(f.os, "replace", wraps=os.replace) as replace:
            for value in (0, -1, True, 1.5):
                with self.subTest(attempts=value):
                    with self.assertRaisesRegex(ValueError, "attempts"):
                        f.replace_file(self.src, self.dst, attempts=value)
                    replace.assert_not_called()
                    self.assertEqual(self.src.read_bytes(), b"new")
                    self.assertEqual(self.dst.read_bytes(), b"old")

    def test_permission_error_reraises_on_non_windows(self):
        with mock.patch.object(f, "PLATFORM", "posix"), \
                mock.patch.object(f.os, "replace", side_effect=PermissionError("busy")) as replace, \
                mock.patch.object(f.time, "sleep") as sleep:
            with self.assertRaisesRegex(PermissionError, "busy"):
                f.replace_file(self.src, self.dst, attempts=3)
            replace.assert_called_once_with(self.src, self.dst)
            sleep.assert_not_called()

    def test_windows_retries_then_succeeds(self):
        actual = os.replace

        def replace(src, dst):
            if calls.call_count < 3:
                raise PermissionError("busy")
            return actual(src, dst)

        with mock.patch.object(f, "PLATFORM", "nt"), \
                mock.patch.object(f.os, "replace", side_effect=replace) as calls, \
                mock.patch.object(f.time, "sleep", mock.Mock()) as sleep:
            with self.assertRaisesRegex(PermissionError, "busy"):
                f.replace_file(self.src, self.dst, attempts=2)
            self.assertEqual(calls.call_count, 2)
            policy = f.policy.storage
            sleep.assert_called_once_with(policy.retry_initial)
            calls.reset_mock()
            sleep.reset_mock()
            self.assertIsNone(f.replace_file(self.src, self.dst, attempts=5))
        self.assertEqual(calls.call_count, 3)
        self.assertFalse(self.src.exists())
        self.assertEqual(self.dst.read_bytes(), b"new")
        self.assertEqual([c.args[0] for c in sleep.call_args_list], [
            policy.retry_initial, min(policy.retry_initial * policy.retry_multiplier, policy.retry_ceiling)])


if __name__ == "__main__":
    unittest.main()
