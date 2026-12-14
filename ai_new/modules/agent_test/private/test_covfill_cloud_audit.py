"""Test cloud.audit_list without limit and require all entries (branch 855->857).

Exercise the false branch of raw_limit not in (None, "") at agent/cloud/__init__.py line 855 via the
registered route. Check all four audit fields, newest-first ordering and absence of truncation.
"""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from _covfill_harness import boot  # noqa: E402


class CloudAuditListRouteTest(unittest.TestCase):
    def setUp(self):
        self.audit_lines = []
        self.module, self.ctx = boot("ai_new.modules.agent.cloud", stubs={
            "store.read": lambda ctx, p: {"value": {}},
            "store.read_text": lambda ctx, p: {
                "value": "\n".join(self.audit_lines)},
            "codec.json_decode": lambda ctx, p: {
                "ok": True, "value": json.loads(p["text"])},
        })

    def _audit(self, at, action, **extra):
        row = {"at": at, "role": "admin", "action": action,
               "target_id": "p-1", "decision": "allow", "reason": "ok"}
        row.update(extra)
        self.audit_lines.append(json.dumps(row, ensure_ascii=False))

    def test_no_limit_returns_all_rows_sorted_desc(self):
        # With limit omitted, raw_limit=None takes branch 855->857. Keep every record.
        self._audit("2026-12-12T09:00:00+08:00", "profile_save")
        self._audit("2026-12-12T10:00:00+08:00", "sync_run")
        self._audit("2026-12-12T11:00:00+08:00", "profile_delete")
        out = self.ctx.api.call("cloud.audit_list", {})
        self.assertEqual(len(out["items"]), 3)
        # Newest first
        self.assertEqual([i["action"] for i in out["items"]],
                         ["profile_delete", "sync_run", "profile_save"])
        for item in out["items"]:
            self.assertEqual(set(item.keys()), {"at", "actor", "action", "detail"})
            self.assertNotIn("secret", json.dumps(item, ensure_ascii=False))

    def test_empty_limit_string_also_means_no_slice(self):
        self._audit("2026-12-12T09:00:00+08:00", "profile_save")
        out = self.ctx.api.call("cloud.audit_list", {"limit": ""})
        self.assertEqual(len(out["items"]), 1)

    def test_limit_slices_first_n_after_sort(self):
        self._audit("2026-12-12T09:00:00+08:00", "a")
        self._audit("2026-12-12T10:00:00+08:00", "b")
        self._audit("2026-12-12T11:00:00+08:00", "c")
        out = self.ctx.api.call("cloud.audit_list", {"limit": 1})
        self.assertEqual([i["action"] for i in out["items"]], ["c"])

    def test_empty_audit_file_returns_empty_items(self):
        out = self.ctx.api.call("cloud.audit_list", {"limit": 10})
        self.assertEqual(out["items"], [])


if __name__ == "__main__":
    unittest.main()
