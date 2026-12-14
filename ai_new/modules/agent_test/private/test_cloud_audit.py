"""Check that cloud.audit_list returns only at, actor, action and detail.

Document the view-cloud-info audit table mismatch. Its three column bindings use row.target_id,
decision and reason, but shape_audit_entry folds these values into detail via _fold and
omits them from the top level. Bind row.detail or display the four returned fields.

The main audit test is test_audit_list_shapes_four_fields_and_strips_credentials
in test_cloud.py. This independent contract test supplies the required
test_cloud_audit module so run_tests --modules test_cloud_audit can load it.
"""
from __future__ import annotations

import json
import unittest

from _public_contract import PublicApiCase


class CloudAuditContractTest(PublicApiCase):
    def _write_audit(self, lines):
        self.ctx.runtime.apply({"effect": [{
            "kind": "write_text", "module": "agent/cloud", "path": "audit.jsonl",
            "text": "\n".join(lines) + "\n"}]})

    def test_audit_items_four_keys_and_fold_target_decision_reason(self):
        secret = "REAL-SECRET-9f3"
        self._write_audit([
            json.dumps({
                "at": "2026-12-12T10:00:00+08:00", "role": "admin",
                "caller_scope": "global", "caller_session": "s1",
                "action": "profile_save", "target_id": "p-audit",
                "decision": "allow", "reason": "saved"}, ensure_ascii=False),
            json.dumps({
                "at": "2026-12-12T10:01:00+08:00", "role": "admin",
                "action": "profile_save",
                "credentials": {"secret_key": secret},
                "access_key": "AKIA-X", "secret": secret}, ensure_ascii=False),
        ])
        out = self.call("cloud.audit_list", {"limit": 50})
        items = out["items"]
        self.assertEqual(len(items), 2)
        # Each item contains only the four declared keys, leaving the three separate view bindings empty.
        for item in items:
            self.assertEqual(set(item.keys()), {"at", "actor", "action", "detail"})

        normal = next(i for i in items if i["at"].endswith("10:00:00+08:00"))
        self.assertEqual(normal["action"], "profile_save")
        self.assertIn("target=p-audit", normal["detail"])
        self.assertIn("decision=allow", normal["detail"])
        self.assertIn("reason=saved", normal["detail"])

        # The key set above excludes the three columns. Credential field names and values must also be absent.
        # Only forbid credentials here because detail can include target, decision and reason as k=v.
        dumped = json.dumps(items, ensure_ascii=False)
        for banned in ("credentials", "secret_key", "access_key", "password",
                      "token", secret, "AKIA-X"):
            self.assertNotIn(banned, dumped)

        # Even credential-bearing rows yield four fields. Without a decision or reason, detail stays empty.
        leaked = next(i for i in items if i["at"].endswith("10:01:00+08:00"))
        self.assertEqual(leaked["detail"], "")

    def test_audit_empty_file_returns_empty_items(self):
        self._write_audit([])
        out = self.call("cloud.audit_list", {"limit": 10})
        self.assertEqual(out["items"], [])


if __name__ == "__main__":
    unittest.main()
