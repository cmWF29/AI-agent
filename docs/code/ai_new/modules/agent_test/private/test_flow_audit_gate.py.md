---
source: ai_new/modules/agent_test/private/test_flow_audit_gate.py
hash: 1db38e1a0054872363adf15019024702de6da81bd3df949bef83ece510c93747
symbols:
- test_no_violation_across_all_roles
- test_evidence_rule_rejects_unsupported_kinds
generated: gen_docs.py v1
updated_at: '2026-12-02T09:41:21'
---

# test_flow_audit_gate.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

契约审计入闸：审计规则本身也进单测，避免脚本只挂在 CI 上没人跑。

## 符号

### `test_no_violation_across_all_roles`（method）— 源码第 16 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_flow_audit_gate.py:16`

### `test_evidence_rule_rejects_unsupported_kinds`（method）— 源码第 21 行
- 职责: 审计的证据校验：合法三类放行，未声明类型与未实现 command 种类必须拦下。
- 位置: `ai_new/modules/agent_test/private/test_flow_audit_gate.py:21`
