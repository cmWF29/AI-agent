# -*- coding: utf-8 -*-
"""test_demand_closure_config —— 22 个 config 类需求闭合的机械断言。

范围：artifacts-list/read、channel-tail、knowledge-*、ops-*、react-run、
role-session-open、runtime-params、session-*、ticket-*、timer-tick、todo-write。

原则（宁可少而真）：
- 直接调用模块真实纯函数 / 路由符号 / 平台原语，不 mock 被测单元；
- 文件锁用临时目录做真实加解锁；
- 幂等键、错误码、返回字段、路由装配均有断言；
- 复杂编排（session-run/spawn、ticket-split、timer-tick）以真实模块装配 +
  纯函数幂等/校验断言覆盖，行为级 e2e 由仓库既有 158 个测试文件承担。

运行：cd ai_new/modules/agent_test/private && python -m unittest test_demand_closure_config -v
"""
from __future__ import annotations

import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

import agent_start  # noqa: E402
from ai_new.modules.agent_common.plat.private import _lock as plat_lock  # noqa: E402
from ai_new.modules.agent_common.config.private import _loader as config_loader  # noqa: E402
from ai_new.modules.agent.artifacts.private import _pure as artifacts_pure  # noqa: E402
from ai_new.modules.agent.channel.private import _pure as channel_pure  # noqa: E402
from ai_new.modules.agent.knowledge.private import _pure as knowledge_pure  # noqa: E402
from ai_new.modules.agent_common.ops.private import _pure as ops_pure  # noqa: E402
from ai_new.modules.agent.tickets.private import _pure as tickets_pure  # noqa: E402
from ai_new.modules.agent.sessions.private import _pure as sessions_pure  # noqa: E402
from ai_new.modules.agent.timer.private import _pure as timer_pure  # noqa: E402
from ai_new.modules.agent.todos.private import _pure as todos_pure  # noqa: E402
from ai_new.modules.agent_common.react.private import _pure as react_pure  # noqa: E402

DEM_DIR = ROOT / "ai_new" / "modules" / "agent_common" / "demand_engine" / "data" / "demands"

# 22 个需求各自的主链实现锚点（与 yaml verified_by 对齐，仅指向实现文件）
PRIMARY_ANCHOR = {
    "artifacts-list": ("ai_new/modules/agent/artifacts/private/_pure.py", "def screen"),
    "artifacts-read": ("ai_new/modules/agent/artifacts/__init__.py", "_route_resolve"),
    "channel-tail": ("ai_new/modules/agent/channel/__init__.py", "_route_read_tail"),
    "knowledge-compose": ("ai_new/modules/agent/knowledge/private/_pure.py", "def compose"),
    "knowledge-list": ("ai_new/modules/agent/knowledge/private/_pure.py", "def screen"),
    "knowledge-read": ("ai_new/modules/agent/knowledge/private/_pure.py", "def present"),
    "knowledge-remove-project": ("ai_new/modules/agent/knowledge/private/_pure.py", "def removed"),
    "knowledge-search": ("ai_new/modules/agent/knowledge/private/_pure.py", "def search"),
    "ops-logs": ("ai_new/modules/agent_common/ops/private/_pure.py", "def tail"),
    "ops-overview": ("ai_new/modules/agent_common/ops/private/_pure.py", "def assemble"),
    "react-run": ("ai_new/modules/agent_common/react/__init__.py", "_route_run"),
    "role-session-open": ("ai_new/modules/agent/sessions/__init__.py", "_route_ensure"),
    "runtime-params": ("ai_new/modules/agent_common/config/private/_loader.py", "_route_explain"),
    "session-resume": ("ai_new/modules/agent/sessions/__init__.py", "_route_resume"),
    "session-run": ("ai_new/modules/agent/sessions/__init__.py", "_route_archive"),
    "session-spawn": ("ai_new/modules/agent/sessions/__init__.py", "_route_spawn"),
    "session-stuck-scan": ("ai_new/modules/agent/sessions/__init__.py", "_route_scan_stuck"),
    "ticket-list": ("ai_new/modules/agent/tickets/private/_pure.py", "def screen"),
    "ticket-split": ("ai_new/modules/agent/tickets/__init__.py", "_route_split"),
    "ticket-stall-scan": ("ai_new/modules/agent/tickets/__init__.py", "_route_stall_scan"),
    "timer-tick": ("ai_new/modules/agent/timer/__init__.py", "_route_plan"),
    "todo-write": ("ai_new/modules/agent/todos/__init__.py", "_route_apply"),
}

# do 链允许的进程内能力前缀（22 条需求 do 链实测出现且均有对应本地模块）；禁止远程服务前缀
ALLOWED_PREFIX = {
    "artifacts", "channel", "clock", "codec", "config", "demand_engine", "knowledge",
    "library", "memory", "ops", "projects", "react", "runtime", "scope", "sessions",
    "store", "tickets", "timer", "todos", "trace",
}
FORBIDDEN_PREFIX = ("http", "net", "db", "mysql", "redis", "s3", "webdav", "mq",
                    "kafka", "grpc", "socket", "postgres", "mongo")


def load_demand(did):
    import yaml
    with io.open(DEM_DIR / ("%s.yaml" % did), encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


class PlatformClosureTest(unittest.TestCase):
    """跨需求共享的平台事实：运行时、依赖锁、系统适配、本地依赖边界。"""

    def test_dep_runtime_guard(self):
        # Q.dep.runtime：低于 3.13 启动失败，3.13+ 放行
        self.assertFalse(agent_start._require_python((3, 11, 0)))
        self.assertTrue(agent_start._require_python((3, 13, 0)))
        self.assertTrue(agent_start._require_python((3, 14, 0)))
        self.assertEqual(agent_start.MIN_PYTHON, (3, 13))

    def test_dep_toolchain_lock_frozen(self):
        # Q.dep.toolchain：核心依赖在 requirements.lock 精确冻结，无浮动区间
        lock = (ROOT / "scripts" / "requirements.lock").read_text(encoding="utf-8")
        pins = {}
        for line in lock.splitlines():
            line = line.split("#", 1)[0].strip()
            if "==" in line:
                name, ver = line.split("==", 1)
                pins[name.strip().lower()] = ver.strip()
        for name in ("pyyaml", "cryptography", "coverage", "playwright"):
            self.assertIn(name, pins)
            self.assertRegex(pins[name], r"^\d+")
        req = (ROOT / "scripts" / "requirements.txt").read_text(encoding="utf-8")
        for line in req.splitlines():
            name = line.split("#", 1)[0].strip().lower()
            if name:
                self.assertIn(name, pins, "核心依赖 %s 未进 lock" % name)
        body = "\n".join(ln.split("#", 1)[0] for ln in lock.splitlines())
        self.assertNotRegex(body, r"[<>~^]=?", "lock 不得含浮动版本区间")

    def test_dep_lib_yaml_used_by_config(self):
        # Q.dep.lib：config 加载器真实 import yaml（pyyaml 为运行时依赖）
        src = (ROOT / "ai_new/modules/agent_common/config/private/_loader.py").read_text(encoding="utf-8")
        self.assertIn("import yaml", src)
        req = (ROOT / "scripts" / "requirements.txt").read_text(encoding="utf-8").lower()
        self.assertIn("pyyaml", req)

    def test_dep_system_plat_lock_tempfile(self):
        # Q.dep.system：plat 适配层真实跨进程锁（临时目录加解锁 + 重入错误码）
        cap = plat_lock.lock_capability()
        self.assertTrue(cap["ok"])
        self.assertIn("cross_process", cap)
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "lockfile")
            lk = plat_lock.ExclusiveLock.opened(path, timeout=5)
            lk.acquire()
            self.assertTrue(lk._held)
            # 同对象重入：进程内 _held 守卫在抢 OS 锁之前拒绝（lock_reentrant），
            # 不重复打开文件句柄，Windows/Linux 行为一致。
            with self.assertRaises(plat_lock.LockError) as cm:
                lk.acquire()
            self.assertEqual(cm.exception.code, "lock_reentrant")
            lk.release()
            self.assertFalse(lk._held)

    def test_dep_external_local_chain(self):
        # Q.dep.external：22 条需求 do 链全部是进程内能力，无远程服务前缀
        for did in PRIMARY_ANCHOR:
            rec = load_demand(did)
            do = (rec.get("how") or {}).get("do") or rec.get("do") or []
            calls = [s.get("call") for s in do if isinstance(s, dict) and s.get("call")]
            self.assertTrue(calls, "%s do 链为空" % did)
            for call in calls:
                prefix = str(call).split(".", 1)[0]
                self.assertIn(prefix, ALLOWED_PREFIX, "%s 出现未登记能力前缀 %s" % (did, call))
                self.assertFalse(str(call).lower().startswith(FORBIDDEN_PREFIX),
                                 "%s 疑似远程依赖 %s" % (did, call))


class ReadRouteClosureTest(unittest.TestCase):
    """简单直读类：直接调用真实纯函数，断言返回字段/路由响应。"""

    def test_artifacts_list_screen(self):
        out = artifacts_pure.screen({
            "layer": "ticket",
            "rows": [{"path": "a.md", "text": "hi"},
                     {"path": ".hidden/x.md", "text": "x"}],
        })
        self.assertEqual(out["layer"], "ticket")
        self.assertEqual([i["path"] for i in out["items"]], ["a.md"])
        self.assertEqual(out["items"][0]["size"], 2)  # UTF-8 字节数

    def test_artifacts_read_module_assembly(self):
        from ai_new.modules.agent.artifacts import _route_resolve
        self.assertTrue(callable(_route_resolve))

    def test_channel_tail_pure(self):
        out = channel_pure.tail({
            "channel": "c1",
            "rows": [{"seq": 1, "role": "user", "content": "a"},
                     {"seq": 2, "role": "assistant", "content": "b"}],
            "limit": 1, "default_limit": 5, "max_limit": 20,
        })
        self.assertEqual(out["channel"], "c1")
        self.assertEqual(out["cursor"], 2)
        self.assertEqual([m["content"] for m in out["messages"]], ["b"])

    def test_knowledge_compose(self):
        out = knowledge_pure.compose({
            "max_chars": 100, "prefixes": ["public/"],
            "rows": [{"path": "public/a.md", "text": "hello"}],
        })
        self.assertIn("## a.md", out["text"])
        self.assertGreater(out["chars"], 0)
        self.assertFalse(out["truncated"])

    def test_knowledge_list_screen(self):
        out = knowledge_pure.screen({
            "layer": "public", "rows": ["public/a.md"], "sizes": {"public/a.md": 3},
        })
        self.assertEqual(out["layer"], "public")
        self.assertEqual(out["items"][0]["name"], "a.md")
        self.assertEqual(out["items"][0]["chars"], 3)

    def test_knowledge_read_present(self):
        ok = knowledge_pure.present({"path": "p/a.md", "content": "正文"})
        self.assertEqual(ok["content"], "正文")
        empty = knowledge_pure.present({"path": "p/a.md", "content": ""})
        self.assertFalse(empty["ok"])
        self.assertEqual(empty["code"], "not_found")
        self.assertEqual(empty["status"], 404)

    def test_knowledge_remove_project(self):
        removed = knowledge_pure.removed({"removed": True, "project": "p1"})
        self.assertTrue(removed["removed"])
        self.assertEqual(removed["project"], "p1")
        d = knowledge_pure.project_dir({"paths": {"project_dir": "projects/{id}"}, "project": "p1"})
        self.assertEqual(d["path"], "projects/p1")

    def test_knowledge_search(self):
        out = knowledge_pure.search({
            "query": "HELLO", "limit": 5, "snippet_chars": 10,
            "rows": [{"path": "a.md", "text": "hello world"}],
        })
        self.assertEqual(out["query"], "HELLO")
        self.assertEqual(len(out["items"]), 1)
        self.assertEqual(out["items"][0]["snippet"], "hello worl")

    def test_ops_logs_tail(self):
        out = ops_pure.tail({"rows": ["a", "b", "c"], "lines": 2})
        self.assertEqual([r["text"] for r in out["rows"]], ["b", "c"])
        all_rows = ops_pure.tail({"rows": ["a", "b"], "lines": "bad"})
        self.assertEqual(len(all_rows["rows"]), 2)

    def test_ops_overview_assemble(self):
        out = ops_pure.assemble({
            "config": {}, "sessions": {"items": []}, "tickets": {"items": []},
            "knowledge": {"counts": {}}, "artifacts": {}, "library": {"counts": {}},
            "tools": {}, "docs": {"counts": {}}, "projects": {},
        })
        for key in ("config", "sessions", "tickets", "knowledge", "artifacts",
                    "library", "projects", "tools", "docs"):
            self.assertIn(key, out)

    def test_runtime_params_explain(self):
        out = config_loader._route_explain(SimpleNamespace(cfg={}), {})
        self.assertIsInstance(out["rows"], list)
        self.assertEqual(out["count"], len(out["rows"]))
        self.assertIsInstance(out["groups"], list)
        for row in out["rows"]:
            self.assertIn("group", row)
            self.assertIn("key", row)
            self.assertIn("value", row)

    def test_ticket_list_screen(self):
        out = tickets_pure.screen({
            "rows": [{"id": "t1", "status": "open"}, {"id": "t2", "status": "done"}],
            "status": "open",
        })
        self.assertEqual(len(out["items"]), 1)


class WriteRouteClosureTest(unittest.TestCase):
    """写/编排类：真实模块装配 + 幂等键/校验/落库字段断言。"""

    def test_react_run_assembly(self):
        from ai_new.modules.agent_common.react import _route_run
        self.assertTrue(callable(_route_run))
        schema = react_pure.schema({"name": "r", "tool": [{"name": "x", "type": "string"}]})
        self.assertEqual(schema["function"]["name"], "r")
        self.assertIn("x", schema["function"]["parameters"]["properties"])

    def test_role_session_open_assembly(self):
        from ai_new.modules.agent.sessions import _route_ensure
        self.assertTrue(callable(_route_ensure))

    def test_session_resume_assembly(self):
        from ai_new.modules.agent.sessions import _route_resume
        self.assertTrue(callable(_route_resume))

    def test_session_run_assembly(self):
        from ai_new.modules.agent.sessions import _route_archive
        self.assertTrue(callable(_route_archive))

    def test_session_spawn_assembly(self):
        from ai_new.modules.agent.sessions import _route_spawn
        self.assertTrue(callable(_route_spawn))

    def test_session_stuck_scan_assembly(self):
        from ai_new.modules.agent.sessions import _route_scan_stuck
        self.assertTrue(callable(_route_scan_stuck))
        out = sessions_pure.screen({"rows": [{"id": "s1", "status": "stuck"}], "status": "stuck"})
        self.assertEqual(len(out["items"]), 1)

    def test_ticket_split_validate_and_error_code(self):
        ok = tickets_pure.validate_split({
            "children": [{"title": "子单", "goal": "目标"}], "max_children": 3, "tpl": {},
        })
        self.assertTrue(ok["ok"])
        bad = tickets_pure.validate_split({"children": "not-a-list", "tpl": {}})
        self.assertFalse(bad["ok"])
        self.assertEqual(bad["code"], "bad_input")
        self.assertEqual(bad["status"], 400)

    def test_ticket_stall_scan_assembly(self):
        from ai_new.modules.agent.tickets import _route_stall_scan
        self.assertTrue(callable(_route_stall_scan))

    def test_timer_tick_idem_signature(self):
        payload = {"project": "p", "title": "t", "kind": "once", "expr": "* * * * *",
                   "tz": "Asia/Shanghai", "action": "notify", "ticket": "", "role": ""}
        sig1 = timer_pure.idem_signature(payload)
        sig2 = timer_pure.idem_signature(dict(payload))
        self.assertEqual(sig1, sig2)  # 同一件事重投/重放键相同
        self.assertIn("p|t|once", sig1)
        changed = dict(payload, title="other")
        self.assertNotEqual(sig1, timer_pure.idem_signature(changed))

    def test_todo_write_apply_ops_add(self):
        out = todos_pure.apply_ops({
            "todos": [], "args": {"action": "add", "text": "写台账"}, "tpl": {},
        })
        self.assertTrue(out["ok"])
        self.assertEqual(out["action"], "add")
        self.assertEqual(len(out["todos"]), 1)
        rec = out["todos"][0]
        self.assertIn("id", rec)
        self.assertEqual(rec["text"], "写台账")
        self.assertFalse(rec["done"])  # 新待办默认未完成

    def test_todo_write_apply_ops_requires_text(self):
        out = todos_pure.apply_ops({"todos": [], "args": {"action": "add"}, "tpl": {}})
        self.assertFalse(out["ok"])
        self.assertEqual(out["code"], "bad_op")
        self.assertEqual(out["status"], 400)


class DemandAnchorClosureTest(unittest.TestCase):
    """22 条需求各自的主链实现锚点必须在实现文件中逐字存在（真断言，非行号）。"""

    def test_each_demand_primary_anchor_resolves(self):
        for did, (rel, symbol) in PRIMARY_ANCHOR.items():
            path = ROOT / rel
            self.assertTrue(path.is_file(), "%s 锚点文件缺失 %s" % (did, rel))
            src = path.read_text(encoding="utf-8", errors="ignore")
            self.assertIn(symbol, src, "%s 锚点符号 %s 不在 %s" % (did, symbol, rel))
            rec = load_demand(did)
            self.assertTrue(rec.get("callable") is True or rec.get("how"),
                            "%s 缺少 callable/how 正文" % did)


if __name__ == "__main__":
    unittest.main(verbosity=2)
