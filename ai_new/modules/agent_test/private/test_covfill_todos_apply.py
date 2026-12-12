"""todos.apply 公共路由补测：会话反查异常退化（66-67）与带 session 的 effects（91）。

覆盖 agent/todos/__init__.py：
- 66-67：sessions.record_path/store.read 链路缺失或抛错时 _session_exists 返 None，
  不阻断无会话直调；
- 91：有 sid 且变更时 effect 必须带 session 字段。
走注册路由 ``todos.apply`` / ctx.api.call，断言会话补丁与 effects 对外契约。
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from _covfill_harness import boot  # noqa: E402


class TodosApplyRouteTest(unittest.TestCase):
    def setUp(self):
        self.store = {}

        def store_read(ctx, p):
            if p.get("module") == "agent/todos" and p.get("path") == "messages.yaml":
                return {"value": {"todo_tool_desc": "d", "todowrite_tip": "tip"}}
            return {"value": self.store.get(p.get("path"))}

        def config_get(ctx, p):
            key = p.get("key")
            if key == "todos.max_items":
                return {"value": 40}
            if key == "logs.paths":
                return {"value": {}}
            return {"value": None}

        self.module, self.ctx = boot("ai_new.modules.agent.todos", stubs={
            "store.read": store_read, "config.get": config_get})

    def _apply(self, **payload):
        base = {"todos": [], "args": {"action": "add", "text": "待办甲"}}
        base.update(payload)
        return self.ctx.api.call("todos.apply", base)

    def test_session_lookup_exception_falls_back_and_effect_carries_session(self):
        # sessions.record_path 抛错：_session_exists 捕获后返 None（66-67），
        # 不阻断 apply；sid 存在时 effect 带 session（91）。
        def boom(ctx, p):
            raise RuntimeError("链路未装配")

        self.ctx.api.stubs["sessions.record_path"] = boom
        out = self._apply(session="sess-1")
        self.assertTrue(out["ok"], out)
        self.assertTrue(out["changed"])
        self.assertEqual(out["session_patch"]["todos"][0]["text"], "待办甲")
        effect = out["effects"][0]
        self.assertEqual(effect["kind"], "write")
        self.assertEqual(effect["via"], "session_patch")
        self.assertEqual(effect["session"], "sess-1")

    def test_missing_session_returns_not_found_404(self):
        # 正常异常边界：会话档明确不存在（store.read 返 None）→ 404，不建空表。
        self.ctx.api.stubs["sessions.record_path"] = lambda ctx, p: {
            "path": "agent/logs/s/missing.yaml"}
        self.store["agent/logs/s/missing.yaml"] = None
        out = self._apply(session="missing-x")
        self.assertFalse(out["ok"])
        self.assertEqual(out["code"], "not_found")
        self.assertEqual(out["status"], 404)
        self.assertNotIn("session_patch", out)
        self.assertNotIn("effects", out)

    def test_existing_session_applies_and_patches(self):
        self.ctx.api.stubs["sessions.record_path"] = lambda ctx, p: {
            "path": "agent/logs/s/demo.yaml"}
        self.store["agent/logs/s/demo.yaml"] = {"id": "demo", "todos": []}
        out = self._apply(session="demo")
        self.assertTrue(out["ok"], out)
        self.assertEqual(out["effects"][0]["session"], "demo")
        self.assertEqual(len(out["session_patch"]["todos"]), 1)

    def test_no_session_effect_has_no_session_key(self):
        # 无 sid：effect 不带 session 字段（91 行 if sid 为假的对照）。
        out = self._apply()
        self.assertTrue(out["ok"])
        self.assertNotIn("session", out["effects"][0])


if __name__ == "__main__":
    unittest.main()
