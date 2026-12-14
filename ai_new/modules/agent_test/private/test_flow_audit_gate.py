"""Run the flow contract audit rules in unit tests as well as CI."""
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

    def test_evidence_rule_rejects_unsupported_kinds(self):
        """审计的证据校验：合法三类放行，未声明类型与未实现 command 种类必须拦下。"""
        e = audit_mod.evidence_error
        self.assertEqual(e("g", {"tool": "shell"}), "")
        self.assertEqual(e("g", {"artifact": True}), "")
        self.assertEqual(e("g", {"artifact": True, "min_bytes": 40}), "")
        for kind in ("branch", "write", "commit"):
            self.assertEqual(e("g", {"command": kind}), "", kind)
        self.assertEqual(e("g", None), "必交项 g 没有系统证据规则")
        self.assertEqual(e("g", {}), "必交项 g 没有系统证据规则")
        self.assertEqual(e("g", "tool"), "必交项 g 没有系统证据规则")
        self.assertIn("不受支持", e("g", {"deploy": True}))
        self.assertEqual(e("g", {"min_bytes": 40}), "必交项 g 没有系统证据规则")
        self.assertIn("command 证据种类不受支持", e("g", {"command": "deploy"}))


if __name__ == "__main__":
    unittest.main()
