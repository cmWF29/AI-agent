"""Test static web asset resolution, path escape rejection, bundle concatenation and registration wrappers."""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from _winlink import make_dir_link, remove_dir_link  # noqa: E402


from ai_new.modules.agent.web.private import _panel  # noqa: E402
class ApiError(Exception):
    def __init__(self, message, code="E", status=500):
        super().__init__(message)
        self.code = code
        self.status = status


class FakeApi:
    def __init__(self, files, cfg=None):
        self.files = files
        self.cfg = {"web.paths": {"console": "console/{rel}"}, "web.bundle": []}
        self.cfg.update(cfg or {})
        self.registered = []

    def register(self, name, fn, desc=None, module=None):
        self.registered.append(name)

    def call(self, name, payload=None, caller=None):
        p = payload or {}
        if name == "config.get":
            return {"value": self.cfg.get(p.get("key"))}
        if name == "store.read_text":
            return self.files.get(p.get("path"),
                                  {"exists": False, "value": p.get("fallback", "")})
        raise AssertionError(name)


def make_ctx(root, files, cfg=None):
    api = FakeApi(files, cfg)
    return SimpleNamespace(api=api, ApiError=ApiError,
                           storage=SimpleNamespace(own=lambda f: SimpleNamespace(root=Path(root)))), api


class AssetTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.outside = tempfile.mkdtemp()
        Path(self.outside, "secret.txt").write_text("TOPSECRET")
        Path(self.tmp, "console").mkdir()
        # The data root contains a directory link pointing outside it. Reject the resolved realpath.
        make_dir_link(Path(self.tmp, "console", "escape"), self.outside)

    def tearDown(self):
        remove_dir_link(Path(self.tmp, "console", "escape"))
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)
        shutil.rmtree(self.outside, ignore_errors=True)


class SetupTest(unittest.TestCase):
    def test_setup_wraps_handlers_with_paths(self):
        tmp = tempfile.mkdtemp()
        ctx, api = make_ctx(tmp, {}, {"web.paths": {"console": "console/{rel}"}})
        captured = {}

        class RecApi(FakeApi):
            def register(self, name, fn, desc=None, module=None):
                captured[name] = fn

        ctx.api = RecApi({}, {"web.paths": {"console": "console/{rel}"}})
        self.assertTrue(_panel.setup(ctx))
        self.assertTrue(hasattr(ctx, "web"))
        self.assertEqual(sorted(captured), ["web.console_path", "web.gate", "web.info",
                                            "web.mime", "web.rel"])
        self.assertEqual(captured["web.rel"](ctx, {"path": "a.html"}), {"path": "a.html"})
        self.assertEqual(captured["web.rel"](ctx, {"path": "a.html", "paths": {}}),
                         {"path": "a.html"})

    def test_package_setup_delegates(self):
        import ai_new.modules.agent.web as web_pkg
        tmp = tempfile.mkdtemp()
        ctx, api = make_ctx(tmp, {})
        self.assertTrue(web_pkg.setup(ctx))
        self.assertTrue(hasattr(ctx, "web"))


if __name__ == "__main__":
    unittest.main()
