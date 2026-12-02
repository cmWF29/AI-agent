"""契约审计入闸：审计规则本身也进单测，避免脚本只挂在 CI 上没人跑。"""
from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
spec = importlib.util.spec_from_file_location(
    "audit_flow_contract", ROOT / "scripts" / "audit_flow_contract.py")
audit_mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit_mod)


class FlowAuditGateTest(unittest.TestCase):
    def test_no_violation_across_all_roles(self):
        contracts, bad = audit_mod.audit()
        self.assertGreaterEqual(len(contracts), 10)
        self.assertEqual(bad, [], "\n".join(bad))


if __name__ == "__main__":
    unittest.main()
