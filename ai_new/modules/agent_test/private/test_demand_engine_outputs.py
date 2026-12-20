"""Check outputs, effect order and failure boundaries."""

import asyncio
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from ai_new.modules.agent_common.demand_engine.private import _engine  # noqa: E402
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
            [{"call": "tickets.present", "as": "out2"},
             {"call": "tickets.close", "as": "fin"}],
            {"tickets.present": {"ok": True, "id": "S1",
                               "effects": [{"kind": "write", "module": "agent/logs"}]},
             "tickets.close": {"ok": True, "history": ["h1"]}})
        out = eng.run_callable("sr")
        # The last step remains the top-level result under the existing contract.
        self.assertEqual(out["result"], {"ok": True, "history": ["h1"]})
        self.assertEqual(out["outputs"]["out2"]["id"], "S1")
        self.assertEqual(out["outputs"]["fin"]["history"], ["h1"])
        self.assertEqual(out["effects"], [{"kind": "write", "module": "agent/logs"}])
        self.assertEqual(out["calls"], ["tickets.present", "tickets.close"])

    def test_async_outputs_and_effects(self):
        ctx, eng = self._engine(
            [{"call": "tickets.present", "as": "out2"}],
            {"tickets.present": {"ok": True, "id": "S2",
                               "effects": [{"kind": "write", "module": "agent/tickets"}]}})

        async def go():
            return await eng.arun_callable("sr")

        out = asyncio.run(go())
        self.assertEqual(out["outputs"]["out2"]["id"], "S2")
        self.assertEqual(out["effects"][0]["module"], "agent/tickets")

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

    def test_failed_call_cannot_reach_an_effect_in_either_path(self):
        ctx, engine = self._engine([{"call": "cap.guard"}, {"call": "runtime.apply"}],
                                   {"cap.guard": {"ok": False, "code": "guard_failed"}})
        for response in (engine.run_callable("sr"), asyncio.run(engine.arun_callable("sr"))):
            self.assertFalse(response["ok"])
            self.assertEqual(response["calls"], ["cap.guard"])
            self.assertEqual(response["failed"]["code"], "guard_failed")
