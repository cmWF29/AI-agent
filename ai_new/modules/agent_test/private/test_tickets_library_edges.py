"""Test ticket, library and cloud archive integration for read-only reasons, role views, target normalization and library hooks."""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from ai_new.modules.agent import library
from ai_new.modules.agent.cloud.private import _archive


class LibraryHandlerTest(unittest.TestCase):
    def _handler(self):
        return library._as_handler(lambda p: p)

    def test_supplied_paths_kept(self):
        ctx = mock.Mock()
        ctx.api.call.return_value = {"value": {"a": 1}}
        got = self._handler()(ctx, {"paths": {"x": "y"}})
        self.assertEqual(got["paths"], {"x": "y"})
        self.assertEqual(got["tpl"], {"a": 1})

    def test_paths_from_config_when_absent(self):
        ctx = mock.Mock()
        ctx.api.call.side_effect = lambda name, payload=None, caller=None: (
            {"value": {"i": "messages.yaml"}} if name == "store.read"
            else {"value": {"root": "docs"}})
        got = self._handler()(ctx, None)
        self.assertEqual(got["paths"], {"root": "docs"})
        self.assertEqual(got["tpl"], {"i": "messages.yaml"})


class CloudArchiveSeamTest(unittest.TestCase):
    def test_wired(self):
        ctx = mock.Mock()
        ctx.api.call.return_value = {"rows": [{"path": "a"}]}
        self.assertEqual(_archive.list_archived(ctx), {"rows": [{"path": "a"}], "seam": "wired"})

    def test_unwired_falls_back(self):
        ctx = mock.Mock()
        ctx.api.call.side_effect = RuntimeError("no route")
        got = _archive.list_archived(ctx, category="c", limit=3)
        self.assertEqual(got["rows"], [])
        self.assertEqual(got["seam"], "adapter_unwired")
        self.assertEqual(got["reason"], "RuntimeError")


if __name__ == "__main__":
    unittest.main()
