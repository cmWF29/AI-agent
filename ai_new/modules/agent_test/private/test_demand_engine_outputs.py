"""Cover demand_engine regressions for missing cases.

session-run collects as results from multi-step do blocks in outputs and flattens effects. api-notify
rejects call with one_way_use_send/400 when api.is_one_way declares a one-way route. view-skill-chat
evaluates data[].disabled_when on the server, skips matching calls and returns a disabled marker.

Reuse Ctx, rec and docs from test_demand_engine_edges to avoid duplicating the Engine fixture.
"""
import asyncio
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from ai_new.modules.agent_common.demand_engine.private import _engine  # noqa: E402
from ai_new.modules.agent_common.demand_engine import _route_resolve, _eval_disabled  # noqa: E402
import test_demand_engine_edges as edges  # noqa: E402


class OutputsAssemblyTest(unittest.TestCase):
    def _engine(self, do, routes=None):
        ctx = edges.Ctx(edges.docs(("sr", edges.rec(callable=True, do=do))))
        if routes:
            ctx.api.routes.update(routes)
        eng = _engine.Engine(ctx)
        ctx.demand_engine = eng
        return ctx, eng

    def test_sync_outputs_and_effects(self):
        ctx, eng = self._engine(
            [{"call": "sessions.view", "as": "out2"},
             {"call": "sessions.emit_finished", "as": "fin"}],
            {"sessions.view": {"ok": True, "id": "S1",
                               "effects": [{"kind": "write", "module": "agent/logs"}]},
             "sessions.emit_finished": {"ok": True, "hooks": ["h1"]}})
        out = eng.run_callable("sr")
        # The last step remains the top-level result under the existing contract.
        self.assertEqual(out["result"], {"ok": True, "hooks": ["h1"]})
        self.assertEqual(out["outputs"]["out2"]["id"], "S1")
        self.assertEqual(out["outputs"]["fin"]["hooks"], ["h1"])
        self.assertEqual(out["effects"], [{"kind": "write", "module": "agent/logs"}])
        self.assertEqual(out["calls"], ["sessions.view", "sessions.emit_finished"])

    def test_async_outputs_and_effects(self):
        ctx, eng = self._engine(
            [{"call": "sessions.view", "as": "out2"}],
            {"sessions.view": {"ok": True, "id": "S2",
                               "effects": [{"kind": "write", "module": "agent/sessions"}]}})

        async def go():
            return await eng.arun_callable("sr")

        out = asyncio.run(go())
        self.assertEqual(out["outputs"]["out2"]["id"], "S2")
        self.assertEqual(out["effects"][0]["module"], "agent/sessions")

    def test_no_as_no_effects_keys_absent(self):
        ctx, eng = self._engine([{"call": "cap.ok"}], {"cap.ok": {"ok": True, "v": 1}})
        out = eng.run_callable("sr")
        self.assertEqual(out["result"], {"ok": True, "v": 1})
        self.assertNotIn("outputs", out)
        self.assertNotIn("effects", out)

    def test_effects_flatten_in_call_order_and_skip_non_dict(self):
        ctx, eng = self._engine(
            [{"call": "a", "as": "a1"}, {"call": "b"}],
            {"a": {"ok": True, "effects": [{"kind": "write", "x": 1}, "bad"]},
             "b": {"ok": True, "effects": [{"kind": "dispatch"}]}})
        out = eng.run_callable("sr")
        self.assertEqual(out["effects"], [{"kind": "write", "x": 1}, {"kind": "dispatch"}])
        self.assertEqual(out["outputs"]["a1"]["ok"], True)


class OneWayGuardTest(unittest.TestCase):
    def _engine(self, do):
        ctx = edges.Ctx(edges.docs(("n", edges.rec(callable=True, do=do))))
        ctx.api.is_one_way = lambda route: route == "api.snapshot"
        eng = _engine.Engine(ctx)
        ctx.demand_engine = eng
        return ctx, eng

    def test_sync_call_rejected_with_code_and_no_dispatch(self):
        ctx, eng = self._engine([{"call": "api.snapshot", "as": "out"}])
        out = eng.run_callable("n")
        self.assertFalse(out["ok"])
        self.assertEqual(out["failed"]["code"], "one_way_use_send")
        self.assertEqual(out["outputs"]["out"]["status"], 400)
        self.assertFalse(any(c[1] == "api.snapshot" for c in ctx.api.calls))

    def test_async_call_rejected(self):
        ctx, eng = self._engine([{"call": "api.snapshot"}])

        async def go():
            return await eng.arun_callable("n")

        out = asyncio.run(go())
        self.assertEqual(out["failed"]["code"], "one_way_use_send")

    def test_normal_route_without_marker_passes(self):
        ctx = edges.Ctx(edges.docs(("n", edges.rec(callable=True, do=[{"call": "cap.ok"}]))))
        ctx.api.routes["cap.ok"] = {"ok": True}
        eng = _engine.Engine(ctx)
        ctx.demand_engine = eng
        out = eng.run_callable("n")
        self.assertTrue(out["ok"])


class DisabledWhenHelperTest(unittest.TestCase):
    def test_data_cache_route_and_literals(self):
        self.assertTrue(_eval_disabled("data.x.status == gone", {},
                                        {"x": {"status": "gone"}}, {}))
        self.assertTrue(_eval_disabled("cache.k.n == 3", {}, {}, {"k": {"n": 3}}))
        self.assertTrue(_eval_disabled("route.flag != true", {"flag": False}, {}, {}))
        self.assertFalse(_eval_disabled("route.flag == true", {"flag": False}, {}, {}))
        self.assertFalse(_eval_disabled("", {}, {}, {}))
        self.assertFalse(_eval_disabled("data.x.status", {}, {"x": {}}, {}))
        # Self-referenced data has yet to load. None differs from gone and must not trigger a match.
        self.assertFalse(_eval_disabled("data.chat.status == gone", {}, {}, {}))


class _FakeDE:
    def __init__(self, spec):
        self.spec = spec
        self.calls = []

    async def arun_callable(self, demand, inputs=None):
        self.calls.append(demand)
        result = {
            "views-index": [{"view": {"key": "skill", "default": True}}],
            "view-spec": self.spec,
            "role-session-open": {"status": "idle"},
            "other-src": {"v": 1},
        }.get(demand, {})
        return {"ok": True, "demand": demand, "result": result}


class ResolveDisabledTest(unittest.TestCase):
    def _ctx(self, spec):
        ctx = edges.Ctx()
        ctx.demand_engine = _FakeDE(spec)
        return ctx

    def _spec(self):
        return {"key": "skill", "data": [
            {"as": "chat", "demand": "role-session-open",
             "disabled_when": "route.gone == true"},
            {"as": "other", "demand": "other-src"},
        ]}

    def test_disabled_source_skipped_and_marked(self):
        ctx = self._ctx(self._spec())
        out = asyncio.run(_route_resolve(ctx, {"view": "skill", "params": {"gone": True}}))
        self.assertEqual(out["disabled"], ["chat"])
        self.assertNotIn("chat", out["data"])
        self.assertEqual(out["data"]["other"], {"v": 1})
        self.assertNotIn("role-session-open", ctx.demand_engine.calls)
        self.assertIn("other-src", ctx.demand_engine.calls)

    def test_enabled_source_called_when_condition_false(self):
        ctx = self._ctx(self._spec())
        out = asyncio.run(_route_resolve(ctx, {"view": "skill", "params": {"gone": False}}))
        self.assertEqual(out["disabled"], [])
        self.assertIn("chat", out["data"])
        self.assertIn("role-session-open", ctx.demand_engine.calls)


if __name__ == "__main__":
    unittest.main()
