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
> 职责/入参出参/副作用/依赖/不变量/关联需求由人工在下方补充；生成器只提取 docstring 与符号。

## 概览

契约审计入闸：审计规则本身也进单测，避免脚本只挂在 CI 上没人跑。

## 符号

### `test_no_violation_across_all_roles`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_evidence_rule_rejects_unsupported_kinds`（method）
- 职责: 审计的证据校验：合法三类放行，未声明类型与未实现 command 种类必须拦下。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充
