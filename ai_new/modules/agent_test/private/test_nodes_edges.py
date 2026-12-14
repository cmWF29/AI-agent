"""Check node registration validation, boolean normalization, lease failures, snapshots and reassignment."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from ai_new.modules.agent.nodes.private import _pure as n  # noqa: E402


def seed():
    state = n.empty_state()
    n.register(state, {"id": "n1", "endpoint": "unix:///n1", "region": "r1",
                       "capacity": {"cpu": 2}, "public_exposed": "yes"}, 100.0)
    n.register(state, {"id": "n2", "endpoint": "unix:///n2", "region": "r2",
                       "capacity": {"cpu": 4}}, 100.0)
    return state


class NodesEdgeTest(unittest.TestCase):
    def test_coercion_and_validation(self):
        self.assertTrue(n._coerce_bool(1))
        self.assertFalse(n._coerce_bool(0))
        self.assertTrue(n._coerce_bool("TRUE"))
        self.assertFalse(n._coerce_bool("no"))
        self.assertEqual(n._coerce_role("", {"role": "entry"}), "entry")
        self.assertEqual(n._coerce_role("bad"), "executor")
        self.assertEqual(n._ts("bad"), 0.0)
        self.assertTrue(n.token_matches("x", ""))
        self.assertEqual(n.validate_node([]), ["node_not_object"])
        self.assertEqual(n.validate_node({}), ["missing_id", "missing_endpoint"])
        self.assertEqual(n.validate_node({"id": "a", "endpoint": "e",
                                          "capacity": []}), ["capacity_not_object"])
        self.assertEqual(n.register(n.empty_state(), {"id": ""}, 1)["errors"],
                         ["missing_id", "missing_endpoint"])
        self.assertEqual(n.mask_endpoint(""), "")
        self.assertEqual(n.mask_endpoint("unix:///tmp/x"), "unix://***")
        self.assertEqual(n.mask_endpoint("bad"), "***")

    def test_reassign_failure_and_preempt(self):
        state = seed()
        state["leases"]["p"] = {"project": "p", "node": "n1", "epoch": 1,
                                "state": n.LEASE_HELD, "token": "t", "tier": "weak",
                                "expires_at": 0}
        state["nodes"]["n1"]["status"] = "lost"
        n.register(state, {"id": "n3", "endpoint": "unix:///n3",
                           "capacity": {"cpu": 1}}, 100)
        state["nodes"]["n3"]["status"] = "lost"
        out = n.reassign(state, "p", 200, candidate="n3")
        self.assertEqual(out["code"], "node_lost")
        self.assertEqual(out["migration"]["state"], n.MIG_FAILED)
        self.assertEqual(n.reassign(state, "none", 200)["code"],
                         "unknown_project")
        state["leases"]["z"] = {"project": "z", "node": "n1", "epoch": 1,
                                "state": n.LEASE_HELD, "token": "t", "tier": "weak",
                                "expires_at": 999}
        state["nodes"]["n1"]["status"] = "alive"
        n.register(state, {"id": "n1", "endpoint": "unix:///n1",
                           "capacity": {"cpu": 2}}, 200)
        preempt = n.reassign(state, "z", 200, policy={"preempt_back": True})
        self.assertTrue(preempt["ok"])
        self.assertIn("preempt-back-allowed", preempt["steps"])


class NodeRoleViewMaskTest(unittest.TestCase):
    def test_view_exposes_masked_address_only(self):
        state = seed()
        n.register(state, {
            "id": "gw", "endpoint": "https://10.20.30.40:8443/path",
            "role": "entry", "public_exposed": True}, 100.0)

        rows = n.nodes_view(state, 100.0)
        by_id = {row["id"]: row for row in rows}
        self.assertEqual(by_id["n1"]["role"], "executor")
        self.assertTrue(by_id["n1"]["public_exposed"])
        self.assertNotIn("endpoint", by_id["n1"])
        self.assertEqual(by_id["n1"]["endpoint_masked"], "unix://***")
        self.assertNotIn("endpoint", by_id["gw"])
        self.assertEqual(by_id["gw"]["endpoint_masked"], "https://***")
        serialized = json.dumps(rows, ensure_ascii=False)
        self.assertNotIn("unix:///n1", serialized)
        self.assertNotIn("10.20.30.40", serialized)
        self.assertNotIn("8443", serialized)

    def test_mask_endpoint_hides_host_and_port(self):
        cases = {
            "http://10.0.0.1:8791/path": "http://***",
            "https://10.20.30.40:8443": "https://***",
            "unix:///tmp/ai_new/node.sock": "unix://***",
            "bare-endpoint": "***",
            "": "",
        }
        for raw, expected in cases.items():
            self.assertEqual(n.mask_endpoint(raw), expected)


if __name__ == "__main__":
    unittest.main()
