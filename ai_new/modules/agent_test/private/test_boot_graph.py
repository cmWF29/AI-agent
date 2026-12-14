"""Verify that the scanned assembly DAG is acyclic, reproducible, complete and fully connected.

Catch regressions such as manually specifying module order,
omitting a ctx interface or adding dependencies with no provider.
"""
import ast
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


class BootGraphTest(unittest.TestCase):

    def test_http_serves_only_in_start_phase(self):
        """监听不在 setup 里发生：http.setup 只绑端口，http.start 才 serve_forever。"""
        source = (module_path("http") / "private" / "_server.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        setup_fn = next(n for n in tree.body
                        if isinstance(n, ast.FunctionDef) and n.name == "setup")
        called = [n.attr for n in ast.walk(setup_fn) if isinstance(n, ast.Attribute)]
        self.assertNotIn("serve_forever", called, "setup 里不许开始接收请求")

        import ai_new.modules.agent_common.http as http_module
        self.assertTrue(callable(getattr(http_module, "start", None)),
                        "http 模块必须导出 start(ctx)")

    def test_no_assembly_labels(self):
        """装配关系不许用模块级标签声明：谁提供 ctx.X 由赋值动作本身说明。"""
        labels = {"PROVIDES", "NEEDS", "PHASE", "ASSEMBLY_ROOT"}
        hits = []
        for name in module_dirs():
            init = module_path(name) / "__init__.py"
            tree = ast.parse(init.read_text(encoding="utf-8"), filename=str(init))
            for node in tree.body:
                if not isinstance(node, ast.Assign):
                    continue
                for target in node.targets:
                    if isinstance(target, ast.Name) and target.id in labels:
                        hits.append((name, target.id))
        self.assertEqual(hits, [], "装配关系又被写成模块级标签: %s" % hits)

    def test_every_provided_surface_is_wired(self):
        plan = _plan()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            stage(root)
            write_config(root, {
                "server": {"host": "127.0.0.1", "port": 0, "token": ""},
                "tickets": {"stall_check": {"enabled": False}},
            })
            os.environ["AI_NEW_DATA"] = str(root)
            ctx = Context(root)
            _build(ctx)
            try:
                for attr, owner in plan["providers"].items():
                    self.assertTrue(hasattr(ctx, attr),
                                    "模块 %s 声明了 ctx.%s，但装配后不存在" % (owner, attr))
                self.assertTrue(ctx.api.route("llm.encode"), "llm 没有提供纯语义路由")
                self.assertTrue(ctx.api.route("demand_engine.run"), "编排需求没有入口")
            finally:
                ctx.http.shutdown()
                ctx.http.server_close()
                os.environ.pop("AI_NEW_DATA", None)


if __name__ == "__main__":
    unittest.main(verbosity=2)
