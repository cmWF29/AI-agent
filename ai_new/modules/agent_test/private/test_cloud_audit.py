"""cloud.audit_list 公共路由契约：审计成形为 at/actor/action/detail 四要素。

锁定 view-cloud-info 审计表「目标/结果/原因」三列（row.target_id/decision/reason）
的需求侧债务：后端 shape_audit_entry 只输出四键，原始 target_id/decision/reason 被
_fold 进 detail 字符串，顶层不存在这三个键；视图应改绑 row.detail（或拆四列）。

本模块名对应任务指定的 test_cloud_audit（审计主体用例在 test_cloud.py
test_audit_list_shapes_four_fields_and_strips_credentials）；此处补一条独立的公共路由
契约锁，避免 run_tests --modules test_cloud_audit 因模块缺失而 loader 失败。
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
        # 每条 item 严格只有需求声明的四个键（view 三独立列绑定因此为空）。
        for item in items:
            self.assertEqual(set(item.keys()), {"at", "actor", "action", "detail"})

        normal = next(i for i in items if i["at"].endswith("10:00:00+08:00"))
        self.assertEqual(normal["action"], "profile_save")
        self.assertIn("target=p-audit", normal["detail"])
        self.assertIn("decision=allow", normal["detail"])
        self.assertIn("reason=saved", normal["detail"])

        # 三独立列不是顶层键（上面的四键集合断言已锁定）；凭证字段名/明文也不得出现。
        # 注意 target/decision/reason 会以 "k=v" 形式折叠进 detail 字符串，故此处只禁凭证。
        dumped = json.dumps(items, ensure_ascii=False)
        for banned in ("credentials", "secret_key", "access_key", "password",
                      "token", secret, "AKIA-X"):
            self.assertNotIn(banned, dumped)

        # 凭证污染行仍成形为四要素，无结果/原因时 detail 为空。
        leaked = next(i for i in items if i["at"].endswith("10:01:00+08:00"))
        self.assertEqual(leaked["detail"], "")

    def test_audit_empty_file_returns_empty_items(self):
        self._write_audit([])
        out = self.call("cloud.audit_list", {"limit": 10})
        self.assertEqual(out["items"], [])


if __name__ == "__main__":
    unittest.main()
