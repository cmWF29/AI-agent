"""projects 时间成形公共路由补测：view/screen/tree 的嵌套行 ISO 与 _shape_row。

覆盖 agent/projects/__init__.py：
- ``_timed`` 真分支（477->478）与嵌套 list 分支（481->482）；
- ``_shape_row`` 对 project/ticket 字典与 tickets/items 列表的递归时间转换（459-466）。
走注册路由 projects.view/screen/tree / ctx.api.call，断言对外 ISO 契约。
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from _covfill_harness import boot  # noqa: E402
from ai_new.modules.agent_common.clock.private import _clock  # noqa: E402


class ProjectsTimeRouteTest(unittest.TestCase):
    def setUp(self):
        self.module, self.ctx = boot("ai_new.modules.agent.projects")

    def test_view_shapes_top_level_times(self):
        out = self.ctx.api.call("projects.view", {
            "rec": {"id": "p1", "name": "P", "created": 1700000000, "updated": 1700000100}})
        self.assertEqual(out["created"], _clock.iso_value(1700000000))

    def test_screen_nested_items_shaped(self):
        # screen nested=("items",)：481->482 对每行调 _shape_row。
        out = self.ctx.api.call("projects.screen", {
            "rows": [{"id": "p1", "name": "P", "created": 1700000000}]})
        self.assertEqual(len(out["items"]), 1)
        self.assertEqual(out["items"][0]["created"], _clock.iso_value(1700000000))

    def test_tree_shapes_project_and_ticket_nested_times(self):
        # tree nested=("items","archived")：项目行 project 字典 + tickets 列表都要转 ISO。
        out = self.ctx.api.call("projects.tree", {
            "projects": [
                {"id": "p1", "name": "活跃", "archived": False, "created": 1700000000},
                {"id": "p2", "name": "归档", "archived": True, "created": 1700000200},
            ],
            "tickets": [
                {"id": "t1", "project": "p1", "title": "工单一", "updated": 1700000300},
                {"id": "t2", "project": "p2", "title": "工单二", "updated": 1700000400},
            ],
        })
        self.assertEqual(len(out["items"]), 1)
        self.assertEqual(len(out["archived"]), 1)
        active = out["items"][0]
        self.assertEqual(active["project"]["created"], _clock.iso_value(1700000000))
        self.assertEqual(active["tickets"][0]["updated"], _clock.iso_value(1700000300))
        archived = out["archived"][0]
        self.assertEqual(archived["project"]["created"], _clock.iso_value(1700000200))
        self.assertEqual(archived["tickets"][0]["updated"], _clock.iso_value(1700000400))

    def test_tree_without_tickets_still_shapes_projects(self):
        out = self.ctx.api.call("projects.tree", {
            "projects": [{"id": "p1", "archived": False, "created": 1700000000}],
            "tickets": []})
        self.assertEqual(out["items"][0]["project"]["created"],
                         _clock.iso_value(1700000000))
        self.assertEqual(out["items"][0]["tickets"], [])

    def test_present_missing_returns_not_found_dict(self):
        out = self.ctx.api.call("projects.present", {"id": "gone"})
        self.assertFalse(out["ok"])
        self.assertEqual(out["code"], "not_found")


if __name__ == "__main__":
    unittest.main()
