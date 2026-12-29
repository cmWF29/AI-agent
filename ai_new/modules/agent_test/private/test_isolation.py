"""项目/工单工作区隔离：路径解析、越界校验与 capability 上报契约。

覆盖：
- Default storage belongs to each module when no custom root is configured.
- 配置根：解析后绝对目录必须全部落在项目根 realpath 之内；
- 越界片段、非绝对根一律拒绝；
- capability 不许把未验证/未实现的档位报成 supported；
- 项目档案持有可选 root 字段并随视图下发。
"""
from __future__ import annotations

import sys
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))



from ai_new.modules.agent_common.store.private import _branch, _isolate  # noqa: E402
from ai_new.modules.agent_common.tools import _exec_cwd  # noqa: E402
from ai_new.modules.agent_test.private._prompt_fixture import MODULES, load


def config():
    return load(MODULES / "agent_common/config/data/config.default.yaml")


class WorkspaceResolveTest(unittest.TestCase):
    def setUp(self):
        self.tmp = self.enterContext(tempfile.TemporaryDirectory(prefix="isolation-"))

    def test_checkpoint_virtual_working_directory_matches_live_mount(self):
        branch = _branch.Workspace("A")
        self.addCleanup(branch.close)
        with patch.object(_branch, "os", SimpleNamespace(name="posix")):
            for cwd, relative in (("/workspace", "."), ("/workspace/folder", "folder"),
                                  ("folder", "folder"), ("/workspace/../outside", None)):
                request = dict(project="demo", ticket="A", cwd=cwd)
                live = _isolate.resolve_workspace(dict(request, root=self.tmp))
                fork = branch.resolve(request)
                self.assertEqual((live["cwd_allowed"], fork["cwd_allowed"]),
                                 (relative is not None, relative is not None))
                self.assertEqual((live["cwd_default"], fork["cwd_default"]),
                                 (relative == ".", relative == "."))
                if relative is not None:
                    self.assertEqual(Path(live["cwd"]), Path(self.tmp).resolve() / relative)
                    self.assertEqual(Path(fork["cwd"]), branch.root / relative)
                    self.assertEqual(fork["sandbox"]["cwd"], (Path("/workspace") / relative).as_posix())
        self.assertFalse((branch.root / "folder").exists())

    def _dir_of(self, module):
        return Path(self.tmp) / module

    def test_default_storage_keeps_each_ticket_workspace_in_its_own_module(self):
        first, second = [_isolate.resolve_workspace(dict(project="p", ticket=t), self._dir_of, cfg=config())
                         for t in ("A", "B")]
        self.assertEqual(first["mode"], "default")
        self.assertEqual(Path(first["cwd"]), self._dir_of("agent/tickets") / "projects/p/tickets/A/workspace")
        self.assertNotEqual(first["cwd"], second["cwd"])
        self.assertEqual(Path(first["dirs"]["logs"]), self._dir_of("agent/logs") / "projects/p")
        self.assertEqual(Path(first["dirs"]["documents"]), self._dir_of("agent/artifacts") / "projects/p/documents")


class RouteRegistrationTest(unittest.TestCase):
    def test_workspace_route_registered_and_callable(self):
        from ai_new.modules.agent_common.store import setup as store_setup

        class _Api:
            def __init__(self):
                self.routes = {}

            def register(self, name, fn, *args, **kwargs):
                self.routes[name] = fn

        ctx = type("Ctx", (), {"api": _Api(), "cfg": config()})()
        store_setup(ctx)
        self.assertIn("store.workspace", ctx.api.routes)
        handler = ctx.api.routes["store.workspace"]
        directory = self.enterContext(tempfile.TemporaryDirectory())
        ctx.data_root = Path(directory)
        out = handler(ctx, {"project": "p3", "ticket": "T-9", "snapshot": True})
        self.assertTrue(out["ok"])
        self.assertEqual(out["mode"], "default")
        self.assertTrue(Path(out["cwd"]).is_relative_to(ctx.data_root))
        self.assertEqual(out["snapshot"]["state"], "absent")


class ExecWorkspaceTest(unittest.TestCase):
    """exec 默认 cwd 与越界拒绝：走真实 store 工作区解析，公共层可进，目录只看自己的。"""

    class _Api:
        def __init__(self, root, data):
            self.root = root
            self.data = data

        def call(self, name, payload, caller=None):
            if name == "projects.workspace":
                return _isolate.resolve_workspace({
                    "project": payload.get("id") or "p1",
                    "ticket": payload.get("ticket") or "",
                    "cwd": payload.get("cwd") or "",
                    "root": str(self.root) if self.root else ""},
                    dir_of=lambda module: self.data / module, cfg=config())
            if name == "store.read":
                return {"value": {
                    "cwd_outside": "工作目录不在本项目允许的工作区: {path}",
                    "workspace_unavailable": "项目工作区不可用: {error}"}}
            return {}

    class _Ctx:
        def __init__(self, root, data):
            self.api = ExecWorkspaceTest._Api(root, data)

    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory(prefix="exec-ws-")))
        self.ctx = self._Ctx(self.root, self.root)

    def test_default_cwd_is_repo_root(self):
        root = self.root
        out = _exec_cwd(self.ctx, "",
                         {"project": "p1", "ticket": "T-1"})
        self.assertTrue(out["ok"], out)
        self.assertEqual(Path(out["cwd"]), root.resolve())
        self.assertTrue(out["ensure"])
        for cwd in (".", "./", str(root.resolve())):
            self.assertTrue(_exec_cwd(self.ctx, cwd, {"project": "p1", "ticket": "T-1"})["ensure"])
        shared = root.resolve() / "documents"
        out = _exec_cwd(self.ctx, str(shared), {"project": "p1", "ticket": "T-1"})
        self.assertTrue(out["ok"], out)
        self.assertFalse(out["ensure"])
        self.assertEqual(Path(out["cwd"]), shared)

    def test_other_ticket_and_escape_rejected(self):
        root, ctx = self.root, self.ctx
        other = str(root.resolve() / "tickets" / "T-2")
        out = _exec_cwd(ctx, other, {"project": "p1", "ticket": "T-1"})
        self.assertFalse(out["ok"])
        self.assertEqual(out["code"], "cwd_outside")
        out2 = _exec_cwd(ctx, str(root.resolve().parent), {"project": "p1", "ticket": "T-1"})
        self.assertFalse(out2["ok"])
        self.assertEqual(out2["code"], "cwd_outside")

    def test_unconfigured_ticket_has_its_own_working_directory(self):
        ctx = self._Ctx(None, self.root)
        session = {"project": "p1", "ticket": "T-1"}
        out = _exec_cwd(ctx, "", session)
        self.assertTrue(out["ok"])
        expected = self.root.resolve() / "agent/tickets/projects/p1/tickets/T-1/workspace"
        self.assertEqual(Path(out["cwd"]), expected)
        self.assertTrue(out["ensure"])
        denied = _exec_cwd(ctx, "../other", session)
        self.assertFalse(denied["ok"])
        self.assertEqual(denied["code"], "cwd_outside")


if __name__ == "__main__":
    unittest.main(verbosity=2)
