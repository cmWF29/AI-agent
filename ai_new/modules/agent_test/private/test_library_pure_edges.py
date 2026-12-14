"""岗位库纯函数残余分支：分叉后目标已在活跃集、无后继非终态的段渲染、
模板缺项时的清单降级、状态机红线规则行、glob 命中不报缺、工具名单含未登记名。
"""
from __future__ import annotations

import sys
import types
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from ai_new.modules.agent_common.clock.private import _clock  # noqa: E402


def _contract(by_id, initial="a"):
    return {"initial": initial, "by_id": by_id}


class StageBlockResidualTest(unittest.TestCase):
    def test_next_labels_include_exact_ids_once(self):
        from ai_new.modules.agent.library.private import _pure

        contract = _contract({
            "a": {"next": ["req.plan", "req.check", "req.finish"]},
            "req.plan": {"cn": "Plan"},
            "req.check": {},
            "req.finish": {"cn": "req.finish"},
        })
        block = _pure.stage_blockp({"contract": contract, "tpl": {"stage_next": "{next}"}})
        self.assertIn("Plan", block["system"])
        for target in contract["by_id"]["a"]["next"]:
            self.assertEqual(block["system"].count(target), 1)

    def _payload(self, tpl):
        by = {
            "a": {"cn": "甲", "desc": "", "next": [], "terminal": False,
                  "gate": {"must": [{"id": "m1", "text": "交件"}], "forbid": ["抄答案"]}},
        }
        return {"contract": _contract(by), "active": ["a"], "tpl": tpl}


class SetupResidualTest(unittest.TestCase):
    def test_setup_registers_all_routes(self):
        """装配：登记到 library 模块的路由集合 == 模块 data/api.yaml 声明的契约集合。

        不写死条数：加一条路由就过期一次的数字断言拦不住漏登记，只会在下一次加路由时误报。
        """
        class Api:
            def __init__(self):
                self.rows = []

            def register(self, name, fn, module=""):
                self.rows.append((name, module))

        from ai_new.modules.agent import library
        api = Api()
        self.assertTrue(library.setup(types.SimpleNamespace(api=api)))
        import yaml

        root = Path(__file__).resolve().parents[4]
        declared = set((yaml.safe_load(
            (root / "ai_new/modules/agent/library/data/api.yaml").read_text(
                encoding="utf-8")).get("routes") or {}))
        self.assertEqual(len(api.rows), len(set(n for n, _ in api.rows)), "路由重名登记")
        self.assertEqual(sorted(n for n, _ in api.rows), sorted(declared))
        self.assertTrue(all(m == "library" for _, m in api.rows))


class LibraryHandlerContractTest(unittest.TestCase):
    """library 路由包装器：显式 tpl 字符串不被覆盖、skills 读边界 ISO、skill_status 写边界 ISO。"""

    def _handlers(self, messages=None):
        from ai_new.modules.agent import library
        handlers = {}

        class Api:
            def register(self, name, fn, module=""):
                handlers[name] = fn

            def call(self, route, payload, caller=None):
                if route == "store.read":
                    if payload.get("path") == "messages.yaml":
                        return {"value": messages or {}}
                    return {"value": {}}
                if route == "config.get":
                    return {"value": {}}
                return {}

        ctx = types.SimpleNamespace(api=Api(), clock=_clock, tools=None)
        library.setup(ctx)
        return ctx, handlers

    def test_position_explicit_string_tpl_used_for_missing(self):
        # position-get how.do 传入 position_missing 字符串：包装器不得用消息表 dict 覆盖它。
        ctx, handlers = self._handlers(messages={"position_missing": "消息表模板 {id}"})
        out = handlers["library.position"](ctx, {
            "id": "ghost", "rec": {}, "tpl": "显式缺失 {id}"})
        self.assertFalse(out["ok"])
        self.assertEqual(out["code"], "not_found")
        self.assertEqual(out["error"], "显式缺失 ghost")

    def test_position_dict_tpl_passthrough(self):
        ctx, handlers = self._handlers(messages={"position_missing": "消息表模板 {id}"})
        out = handlers["library.position"](ctx, {
            "id": "pm", "rec": {"id": "pm", "cn": "PM"}, "tpl": {}})
        self.assertEqual(out["id"], "pm")

    def test_skills_list_normalizes_created_updated(self):
        ctx, handlers = self._handlers()
        out = handlers["library.skills_list"](ctx, {
            "skills": {"s1": {"id": "s1", "status": "enabled", "created": 1000,
                              "updated": 2000, "tools": []}},
            "roles": {}, "flows": {}, "disabled": []})
        row = out["items"][0]
        self.assertEqual(row["created"], _clock.iso(1000))
        self.assertEqual(row["updated"], _clock.iso(2000))

    def test_skill_status_keeps_epoch_on_write_path(self):
        ctx, handlers = self._handlers()
        out = handlers["library.skill_status"](ctx, {
            "id": "s1", "record": {"id": "s1"}, "status": "disabled", "now": 1000})
        self.assertEqual(out["updated"], 1000)


if __name__ == "__main__":
    unittest.main()
