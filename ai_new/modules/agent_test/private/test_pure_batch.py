"""Test pure operations, project, todo, graph, log, codec, channel, sandbox and Windows path functions."""
import os
import tempfile
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
from pathlib import Path
from unittest import mock

from ai_new.modules.agent_common.config.private import _loader as config


class ConfigArchiveTest(unittest.TestCase):
    def test_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = os.environ.get("AI_NEW_DATA")
            os.environ["AI_NEW_DATA"] = tmp
            try:
                self.assertTrue(str(config._data_dir()).startswith(tmp))
                saved = os.environ.pop("AI_NEW_DATA")
                try:
                    self.assertTrue(str(config._data_dir()).endswith("data"))
                finally:
                    os.environ["AI_NEW_DATA"] = saved
                ctx = type("C", (), {})()
                ctx.api = mock.Mock()
                ctx.cfg = {}
                config.setup(ctx)
                self.assertEqual(ctx.cfg["server"], {})
                config._write(ctx, "config.default.yaml", {"server": {"host": "h"}})
                config.setup(ctx)
                self.assertEqual(ctx.cfg["server"]["host"], "h")
                with mock.patch.dict(os.environ, {"AI_NEW_PORT": "1",
                                                  "AI_NEW_LLM_BASE_URL": "u"}):
                    config._apply_env(ctx.cfg)
                self.assertEqual(ctx.cfg["server"]["port"], 1)
                self.assertEqual(config.get(ctx, "server.port"), 1)
                self.assertEqual(config.get(ctx, "none", 2), 2)
                self.assertEqual(config.set_value(ctx, "a.b", 1), 1)
                self.assertEqual(config._route_get(ctx, {"key": "a.b"})["value"], 1)
                self.assertEqual(config._route_get(ctx, {"key": "server"})["value"],
                                 ctx.cfg["server"])
                self.assertEqual(config.redacted(ctx)["a"], {"b": 1})
                self.assertEqual(config._route_set_value(ctx, {})["code"], "missing_key")
                self.assertEqual(config._route_set_value(ctx, {"key": "x.y",
                                                               "value": 1})["value"], 1)
                spec = {"params": [{"group": "g", "key": "a.b"}, "bad",
                                   {"group": "g", "key": "z"}]}
                config._write(ctx, "params.yaml", spec)
                ex = config._route_explain(ctx, {})
                self.assertEqual(ex["groups"], ["g"])
                self.assertEqual(ex["count"], 2)
                ctx.cfg["token"] = "x"
                ctx.cfg["nested"] = {"api_key": "y"}
                self.assertEqual(config.redacted(ctx)["nested"]["api_key"], "<redacted>")
                self.assertEqual(config._deep_merge({"a": {"b": 1}}, {"a": {"c": 2}}),
                                 {"a": {"b": 1, "c": 2}})
                self.assertIsNone(config._nested_get({}, "a"))
                self.assertEqual(config._route_get(ctx, {})["server"]["port"], 1)
                Path(tmp, "agent_common", "config", "bad.yaml").write_text("{")
                self.assertEqual(config._read(ctx, "bad.yaml"), {})
            finally:
                if old is None:
                    os.environ.pop("AI_NEW_DATA", None)
                else:
                    os.environ["AI_NEW_DATA"] = old


class ConfigPackageTest(unittest.TestCase):
    def test_package_wrappers(self):
        from unittest import mock
        from ai_new.modules.agent_common import config as pkg
        from ai_new.modules.agent_common.config.private import _loader
        ctx = mock.Mock()
        ctx.cfg = None
        with mock.patch.object(_loader, "_read", return_value={}):
            with mock.patch.object(_loader, "_write"):
                pkg.setup(ctx)
                self.assertEqual(ctx.cfg["server"], {})
                self.assertEqual(pkg.get(ctx, "server", {}), {})
                pkg.set_value(ctx, "a.b", 1)
                self.assertEqual(pkg.get(ctx, "a.b"), 1)
                ctx.cfg["server"]["token"] = "t"
                self.assertEqual(pkg.redacted(ctx)["server"]["token"], "<redacted>")


if __name__ == "__main__":
    unittest.main()
