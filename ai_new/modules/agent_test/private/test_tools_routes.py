"""Check tool routes and registration for shell cwd handling, dependency inventory, external placeholders, permissions and defaults."""
import asyncio
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from ai_new.modules.agent import cloud, tickets, todos  # noqa: E402
from ai_new.modules.agent_common import react, tools as tm  # noqa: E402
from ai_new.modules.agent_common.tools.private import _registry  # noqa: E402


class ApiError(Exception):
    def __init__(self, msg, code="", status=400, payload=None):
        super().__init__(msg)
        self.code = code
        self.status = status
        self.payload = payload


class Api:
    def __init__(self):
        self.calls = []
        self.routes = {}
        self.registered = {}
        self.internal = {}

    def call(self, route, payload, caller=None):
        self.calls.append(("call", route, payload))
        fn = self.routes.get(route)
        if isinstance(fn, Exception):
            raise fn
        if callable(fn):
            return fn(payload)
        return fn if fn is not None else {}

    async def acall(self, route, payload, caller=None):
        self.calls.append(("acall", route, payload))
        fn = self.routes.get(route)
        if isinstance(fn, Exception):
            raise fn
        if callable(fn):
            if asyncio.iscoroutinefunction(fn):
                return await fn(payload)
            return fn(payload)
        return fn if fn is not None else {}

    def register(self, route, fn, desc="", module=None, internal=False):
        self.registered[route] = fn
        self.internal[route] = internal


class Runtime:
    def __init__(self):
        self.calls = []

    async def acall(self, name, args):
        self.calls.append((name, args))
        return {"ok": True, "name": name}


class Ctx:
    ApiError = ApiError

    def __init__(self, docs=None, routes=None):
        self.api = Api()
        self.api.routes.update(docs or {})
        self.api.routes.update(routes or {})
        self.runtime = Runtime()
        self.tools = _registry.ToolRegistry(self)


def run(coro):
    return asyncio.run(coro)


class RegistryTest(unittest.TestCase):
    def setUp(self):
        self.ctx = Ctx({"store.read": lambda p: {"value": {"tool_missing": "缺 {name}",
                                                           "tool_forbidden": "禁 {name}"}}})
        self.reg = self.ctx.tools

    def test_register_duplicate_list_and_tools_for(self):
        self.reg.register("a", "A", [], None, module="m", kinds=["role"])
        self.reg.register("b", "B", [], None, builtin=False)
        self.reg.register_demand("c", "C", [], "demand.x", kinds=None)
        with self.assertRaises(ValueError):
            self.reg.register("a", "A2", [], None)
        self.assertEqual([t["name"] for t in self.reg.list_tools()], ["a", "c"])
        self.assertEqual([t["name"] for t in self.reg.tools_for("role")], ["a", "b", "c"])
        self.assertEqual([t["name"] for t in self.reg.tools_for("other")], ["a", "b", "c"])

    def test_builtin_tools_open_to_all_kinds(self):
        """工具可用性不做会话类型收口：内置工具对任何会话类型都可见可执行。

        权限收口只留项目显式禁用——岗位名单/类型裁剪是“活干不动”的根源（PM 的
        repo_read tool_forbidden 根因回归）。
        """
        ctx = Ctx()
        tm.setup(ctx)
        for kind in ("pm", "role", "other"):
            names = [t["name"] for t in ctx.tools.tools_for(kind)]
            self.assertIn("repo_read", names)
            self.assertIn("shell", names)

    def test_pick_open_no_allow_no_kind_filter(self):
        """pick 不再按岗位名单/会话类型裁剪：全量放行，项目禁用由路由层收口。"""
        self.reg.register("a", "A", [{"name": "x"}], None, module="m", kinds=["role"])
        self.reg.register("b", "B", [], None)
        self.assertEqual([t["name"] for t in self.reg.pick(["b", "zzz"], None)], ["a", "b"])
        self.assertEqual([t["name"] for t in self.reg.pick([], "role")], ["a", "b"])
        self.assertEqual(self.reg.pick(["a"], None)[0]["params"], [{"name": "x"}])

    def test_execute_missing_and_session_defaults(self):
        self.reg.register("ro", "R", [], lambda c, a, session=None: {"ok": True},
                          kinds=["role"])
        with self.assertRaises(ApiError) as caught:
            run(self.reg.execute("nope", {}))
        self.assertEqual(caught.exception.code, "no_tool")
        # 会话类型不再收口执行：kind 与注册无关，任何会话都能跑
        self.assertEqual(run(self.reg.execute("ro", {}, session={"kind": "other"})),
                         {"ok": True})
        seen = {}

        async def fn(ctx, args, session=None):
            seen.update(args)
            return {"ok": True}

        self.reg.register("free", "F", [], fn)
        out = run(self.reg.execute("free", {}, session={"kind": "role", "ticket": "T",
                                                        "role": "pm", "id": "S"}))
        self.assertEqual(out, {"ok": True})
        self.assertEqual(seen, {"id": "T", "ticket": "T", "role": "pm", "session": "S"})
        seen.clear()
        run(self.reg.execute("free", {"id": "X", "ticket": "Y", "role": "r", "session": "s"},
                             session={"ticket": "T", "role": "pm", "id": "S"}))
        self.assertEqual(seen, {"id": "X", "ticket": "Y", "role": "r", "session": "s"})

    def test_execute_demand_defer_and_async_runtime(self):
        self.reg.register_demand("d", "D", [], "demand.d")
        out = run(self.reg.execute("d", {"x": 1}, defer=True))
        self.assertEqual(out["demand"], "demand.d")
        self.assertEqual(out["input"], {"tool": "d", "x": 1})
        out = run(self.reg.execute("d", {"x": 1}))
        self.assertEqual(out["name"], "demand.d")

    def test_execute_sync_function(self):
        self.reg.register("s", "S", [], lambda ctx, args, session=None: {"args": args})
        self.assertEqual(run(self.reg.execute("s", {"a": 1})), {"args": {"a": 1}})


class ShellCwdTest(unittest.TestCase):
    def setUp(self):
        self.ctx = Ctx({
            "store.read": lambda p: {"value": {"workspace_unavailable": "坏 {error}",
                                               "cwd_outside": "越界 {path}",
                                               "argv_required": "缺 argv"}},
            "exec.run": lambda p: p,
        })

    def test_no_project_and_modes(self):
        self.assertEqual(tm._shell_cwd(self.ctx, "x", None),
                         {"ok": True, "cwd": "x", "ensure": False})
        self.ctx.api.routes["projects.workspace"] = lambda p: {
            "ok": False, "error": "boom", "code": "bad"}
        out = tm._shell_cwd(self.ctx, "x", {"project": "P"})
        self.assertEqual(out["code"], "bad")
        self.assertEqual(out["error"], "坏 boom")
        self.ctx.api.routes["store.read"] = lambda p: {"value": {}}
        out = tm._shell_cwd(self.ctx, "x", {"project": "P"})
        self.assertEqual(out["error"], "boom")
        self.ctx.api.routes["projects.workspace"] = lambda p: {"ok": True, "mode": "ticket"}
        self.assertEqual(tm._shell_cwd(self.ctx, "x", {"project": "P"})["cwd"], "x")
        self.ctx.api.routes["projects.workspace"] = lambda p: {
            "ok": True, "mode": "root", "cwd": "/w", "sandbox": {"engine": "bwrap"}}
        self.assertEqual(tm._shell_cwd(self.ctx, "", {"project": "P"}),
                         {"ok": True, "cwd": "/w", "ensure": True,
                          "sandbox": {"engine": "bwrap"}})

    def test_outside_and_allowed(self):
        self.ctx.api.routes["projects.workspace"] = lambda p: {
            "ok": True, "mode": "root", "cwd": "/w", "cwd_allowed": False}
        out = tm._shell_cwd(self.ctx, "x", {"project": "P"})
        self.assertEqual(out["code"], "cwd_outside")
        self.assertEqual(out["error"], "越界 /w")
        self.ctx.api.routes["store.read"] = lambda p: {"value": {}}
        out = tm._shell_cwd(self.ctx, "x", {"project": "P"})
        self.assertEqual(out["error"], "/w")
        self.ctx.api.routes["projects.workspace"] = lambda p: {
            "ok": True, "mode": "root", "cwd": "/w", "cwd_allowed": True,
            "sandbox": {"engine": "bwrap"}}
        self.assertEqual(tm._shell_cwd(self.ctx, "x", {"project": "P"})["cwd"], "/w")

    def test_tool_shell_argv_cwd_and_exec(self):
        out = run(tm._tool_shell(self.ctx, {}))
        self.assertEqual(out["code"], "bad_request")
        self.assertEqual(out["error"], "缺 argv")
        self.ctx.api.routes["store.read"] = lambda p: {"value": {
            "argv_required": "缺 argv", "shell_wrapper_forbidden": "禁包装"}}
        self.assertFalse(tm._shell_wrapped([]))
        self.assertFalse(tm._shell_wrapped(["ls"]))
        self.assertFalse(tm._shell_wrapped(["bash", "script.sh"]))
        self.assertFalse(tm._shell_wrapped(["env", "A=1"]))
        for argv in (["bash", "-lc", "sed -i s/a/b/ x.py"],
                     ["sh", "-c", "echo x"], ["env", "A=1", "bash", "-c", "x"]):
            out = run(tm._tool_shell(self.ctx, {"argv": argv}))
            self.assertEqual(out["code"], "shell_wrapper_forbidden")
        self.ctx.api.routes["projects.workspace"] = lambda p: {
            "ok": True, "mode": "root", "cwd": "/w", "cwd_allowed": False}
        out = run(tm._tool_shell(self.ctx, {"argv": ["echo"], "cwd": "x"},
                                 {"project": "P"}))
        self.assertEqual(out["code"], "cwd_outside")
        self.ctx.api.routes["projects.workspace"] = lambda p: {
            "ok": True, "mode": "root", "cwd": "/w", "cwd_allowed": True}
        out = run(tm._tool_shell(self.ctx, {"argv": ["echo", 1]}, {"project": "P"}))
        self.assertEqual(out["argv"], ["echo", "1"])
        self.assertEqual(out["ensure_cwd"], True)
        self.assertEqual(out["timeout"], 300)
        # 整串命令不是 argv：按字符拆开会去 exec 一个叫 `e` 的程序
        out = run(tm._tool_shell(self.ctx, {"argv": "echo 1"}, {"project": "P"}))
        self.assertEqual(out["code"], "bad_request")

    def test_repo_read_allowlist_and_denies(self):
        for argv in (["bash", "-c", "rm x"], ["sed", "-i", "s/a/b/", "f"],
                     ["find", ".", "-delete"], ["git", "commit", "-m", "x"],
                     ["tee", "f"]):
            out = run(tm._tool_repo_read(self.ctx, {"argv": argv}))
            self.assertEqual(out["code"], "readonly_denied")
        # 参数级白名单：这些写法在旧黑名单下都放行过（sed 的 e/w、find 的
        # -fprintf/-okdir、git 的 --output/--open-files-in-pager、branch -D）。
        for argv in (["sed", "-n", "1e echo X", "f"],
                     ["sed", "-n", "1w /tmp/x", "f"],
                     ["sed", "e", "touch /tmp/x"],
                     ["sed", "-n", "1,5p;e id", "f"],
                     ["find", ".", "-fprintf", "/tmp/x", "%p"],
                     ["find", ".", "-fls", "/tmp/x"],
                     ["find", ".", "-okdir", "sh", "-c", "id", ";"],
                     ["git", "branch", "-D", "main"],
                     ["git", "branch", "new"],
                     ["git", "log", "--output=/tmp/x"],
                     ["git", "grep", "--open-files-in-pager=cmd", "pat"],
                     ["git", "-c", "core.pager=id", "log"],
                     ["ls", "--time-style=+%s"]):
            out = run(tm._tool_repo_read(self.ctx, {"argv": argv},
                                         {"project": "P"}))
            self.assertEqual(out["code"], "readonly_denied", argv)
        # argv 必须是字符串数组：字符串按字符拆开执行会跑一个叫 `i` 的程序
        out = run(tm._tool_repo_read(self.ctx, {"argv": "git status"}))
        self.assertEqual(out["code"], "bad_request")
        self.ctx.api.routes["projects.workspace"] = lambda p: {
            "ok": True, "mode": "root", "cwd": "/w", "cwd_allowed": True}
        out = run(tm._tool_repo_read(self.ctx, {"argv": ["sed", "-n", "1,5p", "f"]},
                                     {"project": "P"}))
        self.assertEqual(out["argv"], ["sed", "-n", "1,5p", "f"])
        self.assertEqual(out["timeout"], 60)
        out = run(tm._tool_repo_read(self.ctx, {"argv": ["grep", "-rn", "wire_load"]},
                                     {"project": "P"}))
        self.assertEqual(out["code"], "readonly_denied")
        out = run(tm._tool_repo_read(self.ctx, {"argv": ["rg", "-n", "wire_load", "m"]},
                                     {"project": "P"}))
        self.assertEqual(out["argv"], ["grep", "-rn", "wire_load", "m"])
        out = run(tm._tool_repo_read(self.ctx, {
            "argv": ["rg", "-n", "--glob", "*.py", "wire_load", "m"]},
            {"project": "P"}))
        self.assertEqual(out["argv"], ["grep", "-rn", "wire_load", "m"])
        out = run(tm._tool_repo_read(self.ctx, {
            "argv": ["rg", "--glob=*.py", "--type=py", "--color=never", "wire_load", "m"]},
            {"project": "P"}))
        self.assertEqual(out["argv"], ["grep", "-rn", "wire_load", "m"])
        # cwd 收敛失败必须原样返回错误，不能继续执行检索
        self.ctx.api.routes["projects.workspace"] = lambda p: {
            "ok": False, "code": "cwd_outside"}
        out = run(tm._tool_repo_read(self.ctx, {"argv": ["grep", "x", "m"]},
                                     {"project": "P"}))
        self.assertEqual(out["code"], "cwd_outside")
        # grep 无匹配 exit 1 且 stderr 为空：视为“没命中”，不是工具故障
        self.ctx.api.routes["projects.workspace"] = lambda p: {
            "ok": True, "mode": "root", "cwd": "/w", "cwd_allowed": True}
        self.ctx.api.routes["exec.run"] = lambda p: {"code": 1, "err": "", "seconds": 1}
        out = run(tm._tool_repo_read(self.ctx, {"argv": ["grep", "x", "m"]},
                                     {"project": "P"}))
        self.assertTrue(out["ok"])
        self.assertEqual(out["code"], 0)


class RouteTest(unittest.TestCase):
    def _ctx(self):
        ext = {"e1": {"desc": "e", "demand": "d1", "deps": {"cli": ["git"], "pip": ["x"],
                                                             "env": ["TOKEN"], "config": ["c"]}},
               "e2": {"desc": "bad"},
               "e3": {"desc": "e3", "deps": {"pip": ["miss"]}},
               "": {"desc": "blank"}, "b1": {"desc": "clash"},
               "s1tool": {"desc": "disabled", "skill": "s1"}}
        skills = {"s1": {"status": "disabled"}}
        project = {"tools": ["dis"]}
        ctx = Ctx({
            "store.read": lambda p: (
                {"value": ext} if p.get("path") == "tools.yaml" else
                {"value": skills} if p.get("path") == "skills.yaml" else
                {"value": project} if p.get("path") == "P.yaml" else
                {"value": {"workspace_unavailable": "坏 {error}", "cwd_outside": "越界 {path}",
                           "tool_disabled": "禁 {name}", "tool_unavailable": "缺 {name}",
                           "tool_missing": "无 {name}"}}),
            "library.disabled_skills": lambda p: {"ids": ["s1"]},
            "projects.override_parts": lambda p: {"tools": ["dis"]},
            "host.which": lambda p: {"found": p["name"] != "bad"},
            "host.importable": lambda p: {"importable": p["name"] not in ("bad", "miss")},
            "host.env": lambda p: {"value": "v"},
            "config.get": lambda p: {"value": "v"},
            "host.readiness": lambda p: {"ready": p["tool"].get("name") != "e2"},
            "host.executable": lambda p: {"path": "/py"},
            "exec.run": lambda p: {"ok": p["argv"][-1] != "bad"},
        })
        ctx.ext = ext
        ctx.tools.register("b1", "B1", [], lambda c, a, session=None: {"ok": True},
                           module="m", kinds=["role"])
        return ctx

    def test_project_external(self):
        ctx = self._ctx()
        ext, disabled, names = tm._project_external(ctx, None)
        self.assertEqual(names, [])
        self.assertIn("e1", ext)
        self.assertEqual(disabled, ["s1"])
        _, _, names = tm._project_external(ctx, "P")
        self.assertEqual(names, ["dis"])

    def test_pick(self):
        ctx = self._ctx()
        out = tm._route_pick(ctx, {"project": "P", "tools": ["b1"], "kind": "role"})
        self.assertEqual([x["name"] for x in out["items"]],
                         ["b1", "e1", "e2", "e3"])
        out = tm._route_pick(ctx, {"kind": "role"})
        self.assertIn("e1", [x["name"] for x in out["items"]])

    def test_registered_array_schemas(self):
        ctx = self._ctx()
        for module in (tm, cloud, tickets, todos, react):
            module.setup(ctx)
        selected = ctx.api.registered["tools.pick"](ctx, {"kind": "pm"})
        schemas = ctx.api.registered["react.schemas"]({"tools": selected["items"]})
        functions = {row["function"]["name"]: row["function"] for row in schemas}
        expected = {
            "shell": ("argv", "string", True),
            "repo_read": ("argv", "string", True),
            "cloud_profile_save": ("categories", "string", True),
            "ticket_split": ("children", "object", True),
            "todo": ("items", "object", False),
        }
        for name, (key, item_type, required) in expected.items():
            with self.subTest(tool=name):
                params = functions[name]["parameters"]
                prop = params["properties"][key]
                self.assertEqual(prop["type"], "array")
                self.assertEqual(prop["items"]["type"], item_type)
                self.assertEqual(key in params["required"], required)

        for name in ("shell", "repo_read"):
            with self.subTest(command=name):
                fn = functions[name]
                props = fn["parameters"]["properties"]
                for desc in [fn["description"], *(p["description"] for p in props.values())]:
                    self.assertTrue(desc and desc.isascii(), desc)
                desc = props["argv"]["description"]
                example = json.loads(desc[desc.index("["):desc.rindex("]") + 1])
                self.assertIsInstance(example, list)
                self.assertTrue(example and all(isinstance(arg, str) for arg in example))
                self.assertTrue(run(tm.execute(ctx, name, {"argv": example}))["ok"])
                error = run(tm.execute(ctx, name, {"argv": " ".join(example)}))
                self.assertEqual(error["code"], "bad_request")

    def test_ticket_prompt_and_todo_guidance(self):
        import yaml
        from ai_new.modules.agent import library

        messages = ROOT / "ai_new/modules/agent/todos/data/messages.yaml"
        todo = yaml.safe_load(messages.read_text(encoding="utf-8"))
        ctx = Ctx({"store.read": lambda p: {"value": todo if p["module"] == "agent/todos" else {}}})
        for module in (tm, tickets, library, todos, react):
            module.setup(ctx)
        selected = ctx.api.registered["tools.pick"](ctx, {"kind": "pm"})
        schemas = ctx.api.registered["react.schemas"]({"tools": selected["items"]})
        functions = {row["function"]["name"]: row["function"] for row in schemas}
        expected = {
            "ticket_note": (["text"], ["history_count"]),
            "ticket_read_doc": (["path"], ["result.exists", "result.text", "result.truncated"]),
            "ticket_status": ([], ["role_state", "not_found"]),
            "role_spawn": (["role", "task"], ["role_task", "reused", "delivered", "role_state"]),
            "role_task": (["role", "text"], ["session", "blocked_reason", "role_state"]),
            "ticket_close": (["verdict"], ["closed", "children_open", "failed"]),
            "ticket_split": (["children"], ["children"]),
            "todo": (["action"], ["todos", "counts", "not_found"]),
            "prompt_read": (["role"], ["ref", "prompt"]),
            "prompt_patch": (["role", "reason"], ["prompt_read"]),
        }
        for name, (required, fields) in expected.items():
            with self.subTest(tool=name):
                fn = functions[name]
                params = fn["parameters"]
                self.assertCountEqual(params["required"], required)
                for field in fields:
                    self.assertIn(field, fn["description"])
                for desc in [fn["description"], *(p["description"] for p in params["properties"].values())]:
                    self.assertTrue(desc and desc.isascii(), desc)
        patch = functions["prompt_patch"]["parameters"]["properties"]
        for mode in ("append", "replace"):
            self.assertIn(mode, patch["mode"]["description"])
        self.assertIn("replace", patch["text"]["description"])
        self.assertIn("append", patch["append"]["description"])

        session = {"id": "PM", "ticket": "T1", "role": "pm"}
        for name, args, demand in [
            ("ticket_note", {"text": "done"}, "ticket-note"),
            ("ticket_read_doc", {"path": "docs/check.md"}, "ticket-file"),
            ("role_spawn", {"role": "developer", "task": "review"}, "ticket-role-spawn"),
        ]:
            with self.subTest(bridge=name):
                result = run(ctx.tools.execute(name, args, session=session, defer=True))
                self.assertEqual(result["demand"], demand)
                self.assertEqual(result["input"]["id"], session["ticket"])
                for key, value in args.items():
                    self.assertEqual(result["input"][key], value)
        note = run(ctx.tools.execute("ticket_note", {"id": "T2", "text": "done"},
                                     session={"id": "global"}, defer=True))
        self.assertEqual(note["input"]["id"], "T2")

    def test_external_array_schemas_follow_declarations(self):
        ctx = self._ctx()
        ctx.ext["sample"] = {"params": [
            {"name": "argv", "type": "array", "items": {"type": "integer", "minimum": 1}},
            {"name": "entries", "type": "list"},
        ]}
        tm.setup(ctx)
        tm.start(ctx)
        react.setup(ctx)
        selected = ctx.api.registered["tools.pick"](ctx, {"kind": "pm"})
        schemas = ctx.api.registered["react.schemas"]({"tools": selected["items"]})
        fn = next(row["function"] for row in schemas if row["function"]["name"] == "sample")
        props = fn["parameters"]["properties"]
        self.assertEqual(props["argv"]["type"], "array")
        self.assertEqual(props["argv"]["items"], {"type": "integer", "minimum": 1})
        self.assertEqual(props["entries"]["items"], {})

    def test_execute_disabled_unready_and_builtin(self):
        ctx = self._ctx()
        with self.assertRaises(ApiError) as caught:
            run(tm._route_execute(ctx, {"name": "dis", "session": {"project": "P"}}))
        self.assertEqual(caught.exception.code, "no_tool")
        ctx.api.routes["projects.override_parts"] = lambda p: {"tools": []}
        ctx.api.routes["host.readiness"] = lambda p: {"ready": False, "missing": ["x"]}
        with self.assertRaises(ApiError) as caught:
            run(tm._route_execute(ctx, {"name": "b1"}))
        self.assertEqual(caught.exception.code, "tool_unavailable")
        self.assertEqual(caught.exception.payload["missing"], ["x"])
        ctx.api.routes["host.readiness"] = lambda p: {"ready": True}
        out = run(tm._route_execute(ctx, {"name": "b1", "defer": True}))
        self.assertEqual(out, {"ok": True})

    def test_execute_external_and_missing(self):
        ctx = self._ctx()
        ctx.api.routes["host.readiness"] = lambda p: {"ready": True}
        out = run(tm._route_execute(ctx, {"name": "e1", "args": {"tool": "x", "a": 1}}))
        self.assertEqual(out["tool"], "e1")
        with self.assertRaises(ApiError) as caught:
            run(tm._route_execute(ctx, {"name": "nope"}))
        self.assertEqual(caught.exception.code, "no_tool")

    def test_snapshot_dedup_and_empty(self):
        ctx = self._ctx()
        snap = tm._collect_snapshot(ctx, [
            {"deps": {"cli": ["git", "git", ""], "pip": ["x", "x", ""],
                      "env": ["TOKEN", "TOKEN", ""], "config": ["c", "c", ""]}},
            {"deps": {}},
        ])
        self.assertEqual(snap, {"cli": {"git": True}, "pip": {"x": True},
                                "env": {"TOKEN": "v"}, "config": {"c": "v"}})

    def test_external_run_known_unknown(self):
        ctx = self._ctx()
        out = tm._route_external_run(ctx, {"tool": "e1", "args": {"tool": "z", "a": 1}})
        self.assertEqual(out["tool"], "e1")
        out = tm._route_external_run(ctx, {"tool": "nope"})
        self.assertEqual(out["code"], "external_pending")
        self.assertEqual(out["tool"], "nope")

    def test_list_scope_and_deps(self):
        ctx = self._ctx()
        out = tm._route_list(ctx, {"scope": "builtin"})
        self.assertEqual([x["name"] for x in out["items"]], ["b1"])
        out = tm._route_list(ctx, {"scope": "external", "disabled": ["s1"],
                                   "external": ctx.ext})
        self.assertIn("e1", [x["name"] for x in out["items"]])
        out = tm._route_deps(ctx, {"external": {}, "disabled": []})
        self.assertIn("ready", out)

    def test_install_missing(self):
        ctx = self._ctx()

        async def go():
            out = await tm._route_install_missing(ctx, {"disabled": [], "external": ctx.ext})
            self.assertEqual(out["installs"][0]["pkg"], "miss")
            self.assertTrue(out["installs"][0]["ok"])
            ctx.api.routes["exec.run"] = lambda p: {"ok": False, "error": "e"}
            out = await tm._route_install_missing(ctx, {"disabled": [], "external": ctx.ext})
            self.assertFalse(out["ready"])
            ctx.tools._tools.clear()
            out = await tm._route_install_missing(ctx, {"disabled": [], "external": {}})
            self.assertEqual(out["installs"], [])
        asyncio.run(go())

    def test_setup_start_register_shell(self):
        ctx = self._ctx()
        tm.setup(ctx)
        self.assertIn("tools.execute", ctx.api.registered)
        self.assertTrue(ctx.tools.has("shell"))
        tm.register(ctx, "x", "X", [], lambda c, a, session=None: {"ok": True})
        self.assertTrue(ctx.tools.has("x"))
        tm.start(ctx)
        self.assertTrue(ctx.tools.has("e1"))
        self.assertFalse(ctx.tools.has("missing"))
        self.assertFalse(ctx.tools.has("s1tool"))
        self.assertEqual(tm.list_tools(ctx), ctx.tools.list_tools())
        self.assertEqual(run(tm.execute(ctx, "x", {})), {"ok": True})


if __name__ == "__main__":
    unittest.main()
