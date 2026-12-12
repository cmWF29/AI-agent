"""sessions 时间成形公共路由补测：view/present/screen 列表 ISO（_timed 真分支 694->695）。

覆盖 agent/sessions/__init__.py：
- ``_timed`` 包装的 sessions.view/present/screen：created/updated 与每条消息 at 转 +08:00 ISO。
走注册路由 / ctx.api.call，断言对外时间契约，不直接调私有包装器。

``sessions.wire_at``（_timed_at，676-680）原先在 setup 里被 ``_as_handler`` 二次包装：
``_as_handler.handler`` 以单参 ``fn(payload)`` 调用，而 ``_timed_at.handler`` 是 ``(ctx, payload)``
两参，公共路由一进来就 TypeError。本轮已修：wire_at 改为和 view/present/screen 一样直接注册，
本文件用公共路由断言「取到报文 + 顶层 at 已成形为 +08:00 ISO」。
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from _covfill_harness import boot  # noqa: E402
from ai_new.modules.agent_common.clock.private import _clock  # noqa: E402


class SessionsTimeRouteTest(unittest.TestCase):
    def setUp(self):
        self.module, self.ctx = boot("ai_new.modules.agent.sessions", stubs={
            "store.read": lambda ctx, p: {"value": {}},
            "config.get": lambda ctx, p: {"value": {}}})

    def test_view_shapes_session_and_message_times(self):
        out = self.ctx.api.call("sessions.view", {
            "rec": {"id": "s1", "created": 1700000000, "updated": 1700000100,
                    "messages": [{"at": 1700000050, "role": "user", "text": "hi"}]}})
        self.assertEqual(out["created"], _clock.iso_value(1700000000))
        self.assertEqual(out["updated"], _clock.iso_value(1700000100))
        self.assertEqual(out["messages"][0]["at"], _clock.iso_value(1700000050))

    def test_present_missing_record_returns_not_found_dict(self):
        # present 缺记录走 missing 字典，_timed 真分支仍正常返回。
        out = self.ctx.api.call("sessions.present", {"id": "gone"})
        self.assertFalse(out["ok"])
        self.assertEqual(out["code"], "not_found")

    def test_screen_shapes_list_rows(self):
        out = self.ctx.api.call("sessions.screen", {
            "rows": [{"id": "s1", "created": 1700000000, "updated": 1700000100}]})
        self.assertEqual(len(out["items"]), 1)
        self.assertEqual(out["items"][0]["created"], _clock.iso_value(1700000000))

    def test_wire_at_public_route_returns_iso_at(self):
        # 公共路由：取第 0 条报文的原文，顶层 at 必须是 +08:00 ISO（不是 epoch）。
        out = self.ctx.api.call("sessions.wire_at", {
            "rec": {"id": "s1", "messages": [
                {"role": "user", "at": 1700000000,
                 "wire": {"url": "http://x/r1.jsonl", "ref": "r1"}}]},
            "seq": 0})
        self.assertTrue(out.get("ok"))
        self.assertEqual(out.get("seq"), 0)
        self.assertEqual(out.get("wire", {}).get("ref"), "r1")
        self.assertEqual(out.get("at"), _clock.iso_value(1700000000))

    def test_wire_at_public_route_404_paths(self):
        # 越界与无 wire 两种 404 分支同样经公共路由可达，错误文案来自模板注入。
        rec = {"id": "s1", "messages": [{"role": "user", "at": 1700000000}]}
        out = self.ctx.api.call("sessions.wire_at", {"rec": rec, "seq": 5})
        self.assertEqual(out.get("code"), "not_found")
        self.assertEqual(out.get("status"), 404)
        out = self.ctx.api.call("sessions.wire_at", {"rec": rec, "seq": 0})
        self.assertEqual(out.get("code"), "no_wire")


if __name__ == "__main__":
    unittest.main()
