"""Verify the explicit api-notify one_way contract, rejection of call and successful delivery via send."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from ai_new.modules.agent_common.api.private import _registry  # noqa: E402
from ai_new.modules.agent_common.demand_engine.private import _engine  # noqa: E402
from test_demand_engine_edges import Ctx as DemandCtx, docs, rec  # noqa: E402
from test_registry_edges import Ctx as RegistryCtx, Transport  # noqa: E402


class ApiOneWayContractTest(unittest.TestCase):
    def setUp(self):
        self.ctx = RegistryCtx()
        self.reg = _registry.Registry(self.ctx)
        self.reg.transport = Transport(self.ctx)

    def test_register_marker_is_exposed_and_detected(self):
        self.reg.register("a.notify", lambda c, p: {"ignored": True}, one_way=True)
        self.assertTrue(self.reg.is_one_way("a.notify"))
        row = next(row for row in self.reg.routes() if row["name"] == "a.notify")
        self.assertTrue(row["one_way"])

    def test_contract_marker_is_detected_without_registration_flag(self):
        self.reg.register("a.contract", lambda c, p: p)
        self.reg._contracts = {"a.contract": {"one_way": True}}
        self.reg._contracts_seen = len(self.ctx.loaded)
        self.assertTrue(self.reg.is_one_way("a.contract"))

    def test_unknown_and_normal_routes_are_not_one_way(self):
        self.reg.register("a.call", lambda c, p: p)
        self.assertFalse(self.reg.is_one_way("a.call"))
        self.assertFalse(self.reg.is_one_way("missing.route"))

    def test_send_notify_still_executes_one_way_route(self):
        seen = []

        def handler(ctx, payload):
            seen.append(payload)
            return {"returned_but_discarded": True}

        self.reg.register("a.notify", handler, one_way=True)
        out = self.reg.notify("a.notify", {"x": 1})
        self.assertEqual(out["sent"], "a.notify")
        self.assertEqual(seen, [{"x": 1}])


class DemandOneWayStatementTest(unittest.TestCase):
    def _engine(self, do):
        ctx = DemandCtx(docs(("n", rec(callable=True, do=do))))
        ctx.api.is_one_way = lambda route: route == "a.notify"
        eng = _engine.Engine(ctx)
        ctx.demand_engine = eng
        return ctx, eng

    def test_call_to_one_way_route_is_rejected_without_dispatch(self):
        ctx, eng = self._engine([{"call": "a.notify", "as": "out"}])
        out = eng.run_callable("n")
        self.assertFalse(out["ok"])
        self.assertEqual(out["failed"]["code"], "one_way_use_send")
        self.assertEqual(out["outputs"]["out"]["status"], 400)
        self.assertFalse(any(kind == "call" and route == "a.notify"
                            for kind, route, _ in ctx.api.calls))

    def test_send_to_one_way_route_is_dispatched_normally(self):
        ctx, eng = self._engine([{"send": "a.notify", "with": {"x": 1}}])
        out = eng.run_callable("n")
        self.assertTrue(out["ok"], out)
        notified = [call for call in ctx.api.calls if call[0] == "notify"]
        self.assertEqual(len(notified), 1)
        self.assertEqual(notified[0][1], "a.notify")
        self.assertEqual(notified[0][2], {"x": 1})
        self.assertFalse(any(kind == "call" and route == "a.notify"
                             for kind, route, _ in ctx.api.calls))


if __name__ == "__main__":
    unittest.main()
