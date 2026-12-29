"""Verify that the scanned assembly DAG is acyclic, reproducible, complete and fully connected.

Catch regressions such as manually specifying module order,
omitting a ctx interface or adding dependencies with no provider.
"""
import ast
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import patch
import yaml
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from ai_new.modules.agent_common.boot.private._boot import _build, _plan  # noqa: E402
from ai_new.modules.agent_common.boot.private._context import Context  # noqa: E402
from _fixtures import module_dir, stage, write_config  # noqa: E402
# Bind process settings before assembled() points module data at a disposable root.
import hive_policy  # noqa: E402

MODULE_DIR = ROOT / "ai_new" / "modules"


def module_path(name):
    """模块目录（组下面一层）；这里不猜布局，按名字搜。"""
    for group in ("agent_common", "agent", "agent_test"):
        candidate = MODULE_DIR / group / name
        if candidate.is_dir():
            return candidate
    raise FileNotFoundError("找不到模块目录: %s" % name)


def module_dirs():
    """运行时模块（按 data/profiles.json 的 agent 剖面读，不维护第二份名单）。"""
    profiles = yaml.safe_load((module_dir("agent_common", "boot") / "data" / "profiles.yaml")
                          .read_text(encoding="utf-8"))
    groups = (profiles.get("profiles") or {}).get("agent") or ["agent_common", "agent"]
    names = []
    for group in groups:
        for entry in sorted((MODULE_DIR / group).iterdir()):
            if (entry.is_dir() and not entry.name.startswith("_")
                    and (entry / "__init__.py").is_file()):
                names.append(entry.name)
    return sorted(names)


@contextmanager
def assembled(root):
    with patch.dict(os.environ, AI_NEW_DATA=str(root)):
        ctx = Context(root)
        try:
            _build(ctx, start_phase=False)
            yield ctx
        finally:
            if getattr(ctx, "http", None) is not None:
                ctx.http.server_close()


class BootGraphTest(unittest.TestCase):

    def test_http_serves_only_in_start_phase(self):
        import ai_new.modules.agent_common.http as http_module
        from ai_new.modules.agent_common.http.private import _server

        ctx = SimpleNamespace(cfg={"server": {"host": "127.0.0.1", "port": 0}})
        with patch.object(_server, "_make_handler") as handler, patch.object(_server, "_Server") as create, \
                patch.object(_server.threading, "Thread") as thread:
            server = http_module.setup(ctx)
            create.assert_called_once_with(("127.0.0.1", 0), handler.return_value)
            self.assertIs(server, create.return_value)
            self.assertIs(ctx.http, server)
            server.serve_forever.assert_not_called()
            thread.assert_not_called()
            self.assertIs(http_module.start(ctx), server)
            thread.assert_called_once()
            self.assertIs(thread.call_args.kwargs["target"], server.serve_forever)
            self.assertIs(thread.call_args.kwargs["daemon"], True)
            thread.return_value.start.assert_called_once_with()

    def test_partial_start_closes_owners(self):
        from ai_new.modules.agent_common.boot.private import _boot
        closed = []
        server = SimpleNamespace(_serving_thread=SimpleNamespace(is_alive=lambda: True),
                                 shutdown=lambda: closed.append("stop"), server_close=lambda: closed.append("close"))
        ctx = SimpleNamespace(loaded={}, http=server, cluster=SimpleNamespace(_started=True,
                              shutdown=lambda: closed.append("cluster")),
                              api=SimpleNamespace(shutdown=lambda: closed.append("api")))

        def fail(_):
            raise RuntimeError("fixture")

        graph = dict(cycle=[], order=["fixture"], packages={"fixture": "fixture"})
        module = SimpleNamespace(setup=lambda _: None, start=fail)
        with patch.object(_boot, "_plan", return_value=graph), patch.object(_boot.importlib, "import_module", return_value=module):
            with self.assertRaisesRegex(RuntimeError, "fixture"):
                _build(ctx)
        self.assertEqual(closed, ["stop", "close", "cluster", "api"])

    def test_no_assembly_labels(self):
        """装配关系不许用模块级标签声明：谁提供 ctx.X 由赋值动作本身说明。"""
        labels = {"PROVIDES", "NEEDS", "PHASE", "ASSEMBLY_ROOT"}
        hits = []
        for name in module_dirs():
            init = module_path(name) / "__init__.py"
            tree = ast.parse(init.read_text(encoding="utf-8"), filename=str(init))
            for node in tree.body:
                if not isinstance(node, (ast.Assign, ast.AnnAssign)):
                    continue
                for target in node.targets if isinstance(node, ast.Assign) else [node.target]:
                    if isinstance(target, ast.Name) and target.id in labels:
                        hits.append((name, target.id))
        self.assertEqual(hits, [], "装配关系又被写成模块级标签: %s" % hits)

    def test_assembly_restores_the_prior_root_on_setup_failure(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, AI_NEW_DATA="previous"):
            with patch(__name__ + "._build", side_effect=RuntimeError("setup failed")) as build:
                with self.assertRaisesRegex(RuntimeError, "setup failed"):
                    with assembled(Path(tmp)):
                        self.fail("A failed setup cannot provide a context")
                build.assert_called_once()
            self.assertEqual(os.environ["AI_NEW_DATA"], "previous")

    def test_every_provided_surface_is_wired(self):
        previous = os.environ.get("AI_NEW_DATA")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            stage(root)
            write_config(root, {
                "server": {"host": "127.0.0.1", "port": 0, "token": ""},
                "tickets": {"stall_check": {"enabled": False}},
                "api": {"internal_call_mode": "enforce"},
            })
            with assembled(root) as ctx:
                plan = _plan()
                for attr, owner in plan["providers"].items():
                    self.assertTrue(hasattr(ctx, attr),
                                    "模块 %s 声明了 ctx.%s，但装配后不存在" % (owner, attr))
                self.assertTrue(ctx.api.route("llm.chat"), "llm 没有提供纯语义路由")
                self.assertTrue(ctx.api.route("demand_engine.run"), "编排需求没有入口")
                for base, pattern in ((MODULE_DIR, "agent*/*/data/api.yaml"), (root, "agent*/*/api.yaml")):
                    with self.subTest(contracts=str(base)):
                        declared = []
                        for path in base.glob(pattern):
                            routes = yaml.safe_load(path.read_bytes())["routes"]
                            duplicates = set(declared).intersection(routes)
                            self.assertFalse(duplicates, f"{path} repeats routes {sorted(duplicates)}")
                            declared.extend(routes)
                        self.assertCountEqual(declared, ctx.api._routes.keys(), f"Check route contracts under {base}")
                tools = {tool["name"]: tool for tool in ctx.tools.list_tools()}
                declared_tools = {}
                for path in MODULE_DIR.glob("agent*/*/data/builtins.yaml"):
                    declared_tools.update(yaml.safe_load(path.read_text(encoding="utf8")))
                self.assertEqual(set(declared_tools), set(tools))
                for name, spec in declared_tools.items():
                    spec["params"] = hive_policy.tool_parameters(spec["params"])
                    for key in ("desc", "params"):
                        self.assertEqual(tools[name][key], spec[key], f"{name}.{key}")
                for owner, targets in ctx.api._internal_calls().items():
                    for name in targets:
                        ctx.api._authorize(name, "module:" + owner)
                with self.assertRaises(ctx.ApiError) as denied:
                    ctx.api._authorize("tickets.delete", "module:todos")
                self.assertEqual(denied.exception.code, "internal_call_unregistered")
                engine = ctx.demand_engine
                private = {rec["id"] for rec in engine._load() if rec.get("internal")}
                self.assertEqual(private, {"todo-prompt", "todo-operation", "todo-infer", "todo-publish"})
                for name in private:
                    with self.assertRaises(ctx.ApiError) as error:
                        engine.run_callable(name, {})
                    self.assertEqual(error.exception.code, "internal_demand")
                for content in (None, "[", ""):
                    probe = root / "agent/todos/invalid.yaml"
                    if content is not None:
                        probe.write_text(content, encoding="utf8")
                    payload = dict(module="agent/todos", path="invalid.yaml")
                    optional = ctx.api.call("store.read", payload)
                    self.assertNotEqual(optional.get("ok"), False)
                    required = ctx.api.call("store.read", dict(payload, required=True))
                    self.assertFalse(required["ok"])
                    self.assertIn("agent/todos/invalid.yaml", required["error"])
                prompts = ctx.api.call("store.read", {"module": "agent/todos", "path": "prompts.yaml"})["value"]
                payload = dict(text=prompts["system"], facts={"root": True}, values={"names": ""})
                actual = engine.bind_internal().run_callable("todo-prompt", payload)
                self.assertTrue(actual["ok"], actual.get("failed"))
                self.assertIn(prompts["system"]["base"]["always"], actual["result"]["base"])
            self.assertEqual(os.environ.get("AI_NEW_DATA"), previous)
        directory = hive_policy.demand_directory()
        self.assertEqual(hive_policy._startup_directory, directory,
                         "Assembly left process settings bound to a disposable data root")
        controls = yaml.safe_load((directory / "settings-control.yaml").read_bytes())["controls"]
        field = "context.output_reserve"
        rule, = [group[field] for group in controls["policy"].values() if field in group]
        self.assertEqual(hive_policy.policy_minimum(field), controls["ranges"][rule][0])


if __name__ == "__main__":
    unittest.main(verbosity=2)
