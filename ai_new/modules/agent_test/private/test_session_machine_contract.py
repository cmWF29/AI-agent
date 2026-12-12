"""session-machine：状态机变更的合法性判定与空记录基线字段。

只走模块公开路由 sessions.machine_apply，不导入 private 实现。
"""
from __future__ import annotations

import unittest

from _public_contract import PublicApiCase


def _contract(states=None, initial="idle", edges=None):
    return {"states": states if states is not None else {"idle": {"cn": "空闲"},
                                                        "run": {"cn": "进行中"}},
            "initial": initial,
            "by_id": {k: k for k in (states if states is not None else {"idle": {}, "run": {}})},
            "edges": edges or []}


class SessionMachineTest(PublicApiCase):
    def test_rejects_illegal_machine(self):
        cases = [
            ({"states": {}, "initial": "", "edges": []}, "empty_states"),
            (_contract(initial="ghost"), "unknown_initial"),
            (_contract(edges=[{"from": "idle", "to": "ghost"}]), "unknown_edge_end"),
            (_contract(edges=[{"from": "ghost", "to": "idle"}]), "unknown_edge_end"),
        ]
        for contract, why in cases:
            out = self.ctx.api.call("sessions.machine_apply", {"rec": {"id": "s1"}, "contract": contract})
            self.assertFalse(out.get("ok"), why)
            self.assertEqual(out.get("code"), "bad_machine", why)
            self.assertEqual(out.get("error"), why)

    def test_accepts_legal_machine_and_recycles_active(self):
        contract = _contract(edges=[{"from": "idle", "to": "run"}])
        out = self.ctx.api.call("sessions.machine_apply",
                            {"rec": {"id": "s1", "meta": {"active": ["ghost"]}},
                             "contract": contract, "now": 1797000000.0})
        self.assertEqual(out["meta"]["active"], ["idle"])
        self.assertEqual(out["meta"]["machine"], contract)
        self.assertEqual(out["updated"], 1797000000.0)

    def test_empty_record_gets_baseline_fields(self):
        out = self.ctx.api.call("sessions.machine_apply",
                            {"rec": {}, "contract": _contract(), "now": 1797000000.0})
        for key in ("id", "status", "created", "updated", "meta"):
            self.assertIn(key, out)
        self.assertEqual(out["status"], "idle")
        self.assertEqual(out["created"], 1797000000.0)
        self.assertEqual(out["updated"], 1797000000.0)
        # 没给 now 就不伪造时间：键在、值为空。
        bare = self.ctx.api.call("sessions.machine_apply", {"rec": {}, "contract": _contract()})
        self.assertIsNone(bare["created"])
        self.assertIsNone(bare["updated"])
        # 已有 status 不被覆盖成活跃态。
        kept = self.ctx.api.call("sessions.machine_apply",
                             {"rec": {"status": "done"}, "contract": _contract()})
        self.assertEqual(kept["status"], "done")


if __name__ == "__main__":
    unittest.main()
