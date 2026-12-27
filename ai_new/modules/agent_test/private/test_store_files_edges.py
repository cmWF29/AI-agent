"""Exercise replacement and retry semantics independently of the test host."""
import os
import sys
import tempfile
import unittest
from pathlib import Path, PurePosixPath, PureWindowsPath
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from ai_new.modules.agent_common.store.private import _docpath, _files as f, _panel
from ai_new.modules.agent_test.private._winlink import make_dir_link, remove_dir_link


class LeasePathTest(unittest.TestCase):
    def test_extended_drive_comparison_preserves_unknown_namespaces(self):
        for original, ordinary in (
                ("//?/C:/owner/leases/t.yaml", "C:/owner/leases/t.yaml"),
                ("//?/UNC/host/share/owner/t.yaml", "//host/share/owner/t.yaml"),
                ("//?/Volume{test}/owner/t.yaml", "//?/Volume{test}/owner/t.yaml"),
                ("//./device/path", "//./device/path")):
            with self.subTest(original=original):
                resolved = _docpath._resolved_path(PureWindowsPath(original))
                self.assertEqual(resolved, PureWindowsPath(ordinary))
                self.assertFalse(resolved.is_relative_to(PureWindowsPath("D:/owner")))
        local = PurePosixPath("/data/owner/leases/t.yaml")
        self.assertEqual(_docpath._resolved_path(local), local)

    def test_new_lease_parent_during_resolution_and_external_link(self):
        directory = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        root = directory / "agent/nodes"
        root.mkdir(parents=True)
        self.enterContext(mock.patch.object(_panel, "_dir_of", return_value=root))
        relative = "leases/owner.yaml"
        target = root / relative
        if os.name == "nt":
            # A competing owner creates the parent while realpath is resolving
            # the missing lease. The file lookup changes from WinError 3 to 2.
            import ntpath
            lookup = ntpath._getfinalpathname

            def competing_owner(path):
                try:
                    return lookup(path)
                except FileNotFoundError:
                    if Path(path) == target and not target.parent.exists():
                        target.parent.mkdir()
                    raise

            with mock.patch.object(ntpath, "_getfinalpathname", competing_owner):
                observed = _docpath.guard("agent/nodes", relative)
            self.assertTrue(target.parent.is_dir())
        else:
            target.parent.mkdir()
            observed = _docpath.guard("agent/nodes", relative)
        self.assertTrue(observed["ok"], observed)
        self.assertFalse(target.exists())
        target.parent.rmdir()
        outside = directory / "other"
        outside.mkdir()
        self.addCleanup(remove_dir_link, make_dir_link(target.parent, outside))
        rejected = _docpath.guard("agent/nodes", relative)
        self.assertEqual((rejected["ok"], rejected["code"]), (False, "escape"))
        self.assertEqual(list(outside.iterdir()), [])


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
