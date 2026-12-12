"""library.skills_list 公共路由补测：pre 钩子 _normalize_skills_list 必须经注册 handler 执行。

覆盖 agent/library/__init__.py 第 94 行（``pre is not None`` 时调用 pre）。
走 ``library.skills_list`` 注册路由，断言出参 created/updated 已转 +08:00 ISO。
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from _covfill_harness import boot  # noqa: E402
from ai_new.modules.agent_common.clock.private import _clock  # noqa: E402


class LibrarySkillsListRouteTest(unittest.TestCase):
    def setUp(self):
        self.module, self.ctx = boot("ai_new.modules.agent.library")
        self.ctx.api.stubs["store.read"] = lambda ctx, p: {"value": {}}
        self.ctx.api.stubs["config.get"] = lambda ctx, p: {"value": {}}

    def test_skills_list_runs_pre_hook_and_shapes_iso(self):
        out = self.ctx.api.call("library.skills_list", {
            "skills": {"s1": {
                "id": "s1", "name": "技能一",
                "created": 1700000000, "updated": 1700000100,
            }}})
        self.assertIn("items", out)
        row = out["items"][0]
        # 对外契约：epoch 秒在出参层转 ISO8601（+08:00）。
        self.assertEqual(row["created"], _clock.iso_value(1700000000))
        self.assertEqual(row["updated"], _clock.iso_value(1700000100))
        self.assertIsInstance(row["created"], str)
        self.assertIn("+08:00", row["created"])

    def test_skills_list_empty_skills_returns_empty_items(self):
        out = self.ctx.api.call("library.skills_list", {"skills": {}})
        self.assertEqual(out["items"], [])

    def test_skills_list_without_paths_injects_config_paths(self):
        # 不传 paths：handler 第 91-92 行注入 _cfg_paths，pre 钩子仍执行（94 行）。
        out = self.ctx.api.call("library.skills_list",
                                {"skills": {"s2": {"id": "s2", "created": 1, "updated": 2}}})
        self.assertEqual(out["items"][0]["created"], _clock.iso_value(1))


if __name__ == "__main__":
    unittest.main()
