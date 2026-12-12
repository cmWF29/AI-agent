"""secretary.timers 公共路由补测：下游 timer.list 行内非 dict 跳过（第 453 行）。

覆盖 agent/secretary/__init__.py 第 451-453 行 ``if not isinstance(item, dict): continue``。
走注册路由 ``secretary.timers``，断言项目作用域隔离、时间字段 ISO 成形与下游异常收口。
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from _covfill_harness import boot  # noqa: E402
from ai_new.modules.agent_common.clock.private import _clock  # noqa: E402


class SecretaryTimersRouteTest(unittest.TestCase):
    def setUp(self):
        self.module, self.ctx = boot("ai_new.modules.agent.secretary", stubs={
            "store.read": lambda ctx, p: {"value": {}}})

    def test_non_dict_timer_row_skipped_and_dict_shaped(self):
        # 下游返回混有脏行（字符串）：453 行 continue 跳过，不炸整表。
        self.ctx.api.stubs["timer.list"] = lambda ctx, p: {"items": [
            "脏行",
            {"id": "tm-1", "project": "P", "next_at": 1700000000,
             "created": 1700000000,
             "last_run": {"at": 1700000000, "ok": True}},
        ]}
        out = self.ctx.api.call("secretary.timers", {"project": "P"})
        self.assertTrue(out["ok"], out)
        self.assertEqual(out["project"], "P")
        # 非 dict 脏行被 continue 跳过成形，但不被静默丢弃：原样保留在列表中。
        self.assertEqual(len(out["items"]), 2)
        self.assertEqual(out["items"][0], "脏行")
        row = out["items"][1]
        self.assertEqual(row["id"], "tm-1")
        self.assertEqual(row["next_at"], _clock.iso_value(1700000000))
        self.assertEqual(row["created"], _clock.iso_value(1700000000))
        self.assertEqual(row["last_run"]["at"], _clock.iso_value(1700000000))

    def test_missing_project_returns_400(self):
        out = self.ctx.api.call("secretary.timers", {})
        self.assertFalse(out["ok"])
        self.assertEqual(out["code"], "missing_project")
        self.assertEqual(out["status"], 400)

    def test_downstream_timer_unavailable_returns_visible_error(self):
        # timer 能力未就位/越权抛错：路由收口成 ok=False + code，不冒充有数据。
        def boom(ctx, p):
            raise RuntimeError("timer unavailable")

        self.ctx.api.stubs["timer.list"] = boom
        out = self.ctx.api.call("secretary.timers", {"project": "P"})
        self.assertFalse(out["ok"])
        self.assertEqual(out["items"], [])
        self.assertEqual(out["code"], "timer_unavailable")
        self.assertIn("timer unavailable", out["error"])

    def test_empty_timer_list_returns_empty_items(self):
        self.ctx.api.stubs["timer.list"] = lambda ctx, p: {"items": []}
        out = self.ctx.api.call("secretary.timers", {"project": "P"})
        self.assertTrue(out["ok"])
        self.assertEqual(out["items"], [])


if __name__ == "__main__":
    unittest.main()
