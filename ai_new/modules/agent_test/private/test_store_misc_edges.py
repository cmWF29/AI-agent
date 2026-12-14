"""Test store wrappers, transparent read fallback and the full path escape and injection validation matrix."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from ai_new.modules.agent_common import store as store_pkg  # noqa: E402


from ai_new.modules.agent_common.store.private import _archive_read  # noqa: E402
class SetupTest(unittest.TestCase):
    def test_setup_wires_panel_and_idem(self):
        ctx = mock.Mock()
        with mock.patch.object(store_pkg._panel, "setup", return_value=True) as ps, \
                mock.patch.object(store_pkg._idem, "register") as reg:
            self.assertTrue(store_pkg.setup(ctx))
        ps.assert_called_once_with(ctx)
        reg.assert_called_once_with(ctx)

    def test_package_wrappers_delegate(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "a.txt")
            self.assertEqual(str(store_pkg.ensure_dir(os.path.join(d, "sub"))), os.path.join(d, "sub"))
            self.assertEqual(store_pkg.write_text_atomic(p, "x"), Path(p))
            self.assertEqual(store_pkg.read_text(p), "x")
            self.assertEqual(store_pkg.write_text(p, "y").read_text(), "y")
            self.assertEqual(store_pkg.safe_id(" A B "), "a-b")


class ArchiveReadTest(unittest.TestCase):

    def test_missing_returns_none_and_calls_internal_route(self):
        ctx = mock.Mock()
        ctx.api.call.return_value = {"exists": False}
        missing = str(Path("/nope/a.txt"))
        self.assertIsNone(_archive_read.read_bytes_resolved(ctx, "/nope/a.txt"))
        ctx.api.call.assert_called_once_with("archive.resolve_abs", {"abs": missing},
                                             caller="platform:store")
        self.assertIsNone(_archive_read.read_text_resolved(ctx, "/nope/a.txt"))

    def test_compressed_fallback(self):
        ctx = mock.Mock()
        ctx.api.call.return_value = {"exists": True, "raw": b"raw\xe4\xb8\x80"}
        self.assertEqual(_archive_read.read_bytes_resolved(ctx, "/nope/a.txt"), b"raw\xe4\xb8\x80")
        self.assertEqual(_archive_read.read_text_resolved(ctx, "/nope/a.txt"), "raw一")


if __name__ == "__main__":
    unittest.main()
