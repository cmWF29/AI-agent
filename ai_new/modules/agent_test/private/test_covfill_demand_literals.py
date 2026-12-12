"""demand_engine.resolve 公共路由补测：disabled_when 右值字面量求值分支。

覆盖 agent_common/demand_engine/__init__.py 的 _literal 分支 101（引号字符串）、
106（false 布尔）、108（null/none）。这些分支只在公共路由 demand_engine.resolve
解析视图规格 data[].disabled_when 时经 _eval_disabled 触发；测试走注册 handler。
"""
from __future__ import annotations

import asyncio
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from _covfill_harness import boot  # noqa: E402


class _FakeDemandEngine:
    """最小需求引擎：views-index/view-spec 回规格，其余数据源回固定结果。"""

    def __init__(self, spec):
        self.spec = spec
        self.calls = []

    async def arun_callable(self, demand, inputs=None):
        self.calls.append(demand)
        if demand == "views-index":
            return {"ok": True, "demand": demand, "result": [
                {"view": {"key": "skill", "default": True}}]}
        if demand == "view-spec":
            return {"ok": True, "demand": demand, "result": self.spec}
        return {"ok": True, "demand": demand, "result": {"v": 1}}


class DemandResolveLiteralsTest(unittest.TestCase):
    def _resolve(self, spec, params):
        module, ctx = boot("ai_new.modules.agent_common.demand_engine")
        ctx.demand_engine = _FakeDemandEngine(spec)
        return ctx.api.call("demand_engine.resolve",
                            {"view": "skill", "params": params})

    def _spec(self):
        return {"key": "skill", "data": [
            {"as": "f", "demand": "d-f", "disabled_when": "route.flag == false"},
            {"as": "q", "demand": "d-q", "disabled_when": "route.q == 'gone'"},
            {"as": "n", "demand": "d-n", "disabled_when": "route.n == null"},
            {"as": "b", "demand": "d-b", "disabled_when": "data.x.status == gone"},
        ]}

    def test_quoted_false_null_literals_disable_sources(self):
        out = self._resolve(self._spec(), {"flag": False, "q": "gone", "n": None})
        # 101 引号串 / 106 false / 108 null 三条字面量分支均命中并禁用对应源。
        self.assertEqual(set(out["disabled"]), {"f", "q", "n"})
        self.assertNotIn("f", out["data"])
        self.assertNotIn("q", out["data"])
        self.assertNotIn("n", out["data"])
        # 裸词 gone（113 回退）参与求值但条件为假：源照常执行。
        self.assertIn("b", out["data"])
        self.assertEqual(out["data"]["b"], {"v": 1})

    def test_true_literal_enables_source_when_condition_false(self):
        spec = {"key": "skill", "data": [
            {"as": "t", "demand": "d-t", "disabled_when": "route.flag == true"}]}
        out = self._resolve(spec, {"flag": False})
        self.assertEqual(out["disabled"], [])
        self.assertIn("t", out["data"])

    def test_bad_params_raises_api_error(self):
        module, ctx = boot("ai_new.modules.agent_common.demand_engine")
        ctx.demand_engine = _FakeDemandEngine({"key": "skill", "data": []})
        with self.assertRaises(ctx.ApiError) as caught:
            ctx.api.call("demand_engine.resolve",
                         {"view": "skill", "params": "not-a-dict"})
        self.assertEqual(caught.exception.code, "bad_params")

    def test_empty_data_view_returns_view_key(self):
        spec = {"key": "skill", "data": []}
        out = self._resolve(spec, {})
        self.assertEqual(out["view"], "skill")
        self.assertEqual(out["data"], {})


if __name__ == "__main__":
    unittest.main()
