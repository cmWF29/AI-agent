"""Restore snapshots exactly and remove files added after capture.

Disaster recovery via restore_node_snapshot.py requires file-by-file
equality. Copying alone left newer files in place. Adding a probe file after
one restore and repeating the restore yielded False for equality. Mirror
the snapshot by default and retain extra files only with --keep-extra.
"""
import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "scripts"))

import restore_node_snapshot as restorer  # noqa: E402


class RestoreSnapshotTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.snap = self.tmp / "snap"
        (self.snap / "tickets").mkdir(parents=True)
        (self.snap / "tickets" / "a.yaml").write_text("a", encoding="utf-8")
        (self.snap / "top.txt").write_text("top", encoding="utf-8")
        self.dest = self.tmp / "dest"

    def tearDown(self):
        self._tmp.cleanup()

    def _run(self, *extra):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = restorer.main(["--snapshot-dir", str(self.snap), "--project", "p",
                                "--dest", str(self.dest)] + list(extra))
        return rc, out.getvalue()

    def test_restores_files(self):
        rc, _ = self._run()
        self.assertEqual(rc, 0)
        self.assertEqual((self.dest / "p" / "tickets" / "a.yaml").read_text(encoding="utf-8"), "a")
        self.assertEqual((self.dest / "p" / "top.txt").read_text(encoding="utf-8"), "top")

    def test_prunes_extra_files_by_default(self):
        target = self.dest / "p"
        target.mkdir(parents=True)
        (target / "stale.txt").write_text("stale", encoding="utf-8")
        (target / "tickets").mkdir()
        (target / "tickets" / "b.yaml").write_text("b", encoding="utf-8")
        rc, out = self._run()
        self.assertEqual(rc, 0)
        self.assertFalse((target / "stale.txt").exists())
        self.assertFalse((target / "tickets" / "b.yaml").exists())
        self.assertIn("stale.txt", out)
        self.assertTrue((target / "tickets" / "a.yaml").exists())

    def test_keep_extra_preserves_foreign_files(self):
        target = self.dest / "p"
        target.mkdir(parents=True)
        (target / "stale.txt").write_text("stale", encoding="utf-8")
        rc, _ = self._run("--keep-extra")
        self.assertEqual(rc, 0)
        self.assertTrue((target / "stale.txt").exists())

    def test_missing_snapshot_dir_returns_2(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            rc = restorer.main(["--snapshot-dir", str(self.tmp / "nope"),
                                "--project", "p", "--dest", str(self.dest)])
        self.assertEqual(rc, 2)

    def test_restore_is_idempotent(self):
        self._run()
        first = {p.name: p.read_bytes() for p in (self.dest / "p").rglob("*") if p.is_file()}
        self._run()
        second = {p.name: p.read_bytes() for p in (self.dest / "p").rglob("*") if p.is_file()}
        self.assertEqual(first, second)


if __name__ == "__main__":
    unittest.main()