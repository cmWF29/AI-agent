"""Check outputs, effect order and failure boundaries."""

import asyncio
from copy import deepcopy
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

    def test_sync_and_async_outputs_and_effects(self):
        present = {"ok": True, "id": "S1", "effects": [{"kind": "write", "module": "agent/logs"}]}
        close = {"ok": True, "history": ["h1"]}
        single = {"ok": True, "id": "S2", "effects": [{"kind": "write", "module": "agent/tickets"}]}
        for asynchronous in (False, True):
            for steps, routes, result, outputs in (
                ([{"call": "tickets.present", "as": "out2"}],
                 {"tickets.present": single}, single, {"out2": single}),
                ([{"call": "tickets.present", "as": "out2"}, {"call": "tickets.close", "as": "fin"}],
                 {"tickets.present": present, "tickets.close": close}, close, {"out2": present, "fin": close}),
            ):
                with self.subTest(asynchronous=asynchronous, steps=len(steps)):
                    _, engine = self._engine(steps, deepcopy(routes))
                    out = asyncio.run(engine.arun_callable("sr")) if asynchronous else engine.run_callable("sr")
                    self.assertEqual(out["result"], result)
                    self.assertEqual(out["outputs"], outputs)
                    self.assertEqual(out.get("effects"), outputs["out2"]["effects"])
                    self.assertEqual(out["calls"], list(routes))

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
        self.assertEqual([route for _, route, _ in ctx.api.calls], ["cap.guard", "cap.guard"])
