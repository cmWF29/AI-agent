"""Exercise right-hand literals in disabled_when via the public demand_engine.resolve route.

Cover _literal branches for quoted strings (101), false (106) and null/none (108)
in agent_common/demand_engine/__init__.py. Use the registered handler to
evaluate data[].disabled_when in the view specification through _eval_disabled.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from _covfill_harness import boot  # noqa: E402


class _FakeDemandEngine:
    """Return specifications for views-index and view-spec and fixed results for all other sources."""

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
        # Each matching literal disables its source. Cover quoted strings at 101, false at 106 and null at 108.
        self.assertEqual(set(out["disabled"]), {"f", "q", "n"})
        self.assertNotIn("f", out["data"])
        self.assertNotIn("q", out["data"])
        self.assertNotIn("n", out["data"])
        # The bare word gone takes fallback 113. Its condition is false so the source runs.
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
