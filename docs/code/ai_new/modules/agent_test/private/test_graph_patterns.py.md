---
source: ai_new/modules/agent_test/private/test_graph_patterns.py
hash: 1e878f895b12efb8e14a0bd123e31a0f85fe85225aecb451c3977524c3402219
symbols:
- test_replace_scalar
- test_append_list_dedupe
- test_union_active_states
- test_conflict_keeps_left_and_records
- test_default_policy_list_append
- test_non_dict_updates_ignored
- test_unknown_policy_raises
- test_running_under_cap
- test_exhausted_at_cap
- test_unlimited_when_cap_zero
- test_steps_coerced_int
- test_forbid_and_missing_resolve_text
- test_dict_violation_passthrough
- test_empty
- test_child_gates_owned_and_rollup
- test_no_ref_empty
- test_active_union_then_close_at_cap
- test_gate_reasons_feed_rejection_shape
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:23'
---

# test_graph_patterns.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

图模式纯规则测试：并行分支合并、步数上限语义、门禁拒绝原因、子流程清单归属。

## 符号

### `test_replace_scalar`（method）— 源码第 21 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_graph_patterns.py:21`

### `test_append_list_dedupe`（method）— 源码第 28 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_graph_patterns.py:28`

### `test_union_active_states`（method）— 源码第 34 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_graph_patterns.py:34`

### `test_conflict_keeps_left_and_records`（method）— 源码第 41 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_graph_patterns.py:41`

### `test_default_policy_list_append`（method）— 源码第 51 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_graph_patterns.py:51`

### `test_non_dict_updates_ignored`（method）— 源码第 57 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_graph_patterns.py:57`

### `test_unknown_policy_raises`（method）— 源码第 62 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_graph_patterns.py:62`

### `test_running_under_cap`（method）— 源码第 70 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_graph_patterns.py:70`

### `test_exhausted_at_cap`（method）— 源码第 77 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_graph_patterns.py:77`

### `test_unlimited_when_cap_zero`（method）— 源码第 84 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_graph_patterns.py:84`

### `test_steps_coerced_int`（method）— 源码第 90 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_graph_patterns.py:90`

### `test_forbid_and_missing_resolve_text`（method）— 源码第 108 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_graph_patterns.py:108`

### `test_dict_violation_passthrough`（method）— 源码第 122 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_graph_patterns.py:122`

### `test_empty`（method）— 源码第 131 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_graph_patterns.py:131`

### `test_child_gates_owned_and_rollup`（method）— 源码第 147 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_graph_patterns.py:147`

### `test_no_ref_empty`（method）— 源码第 156 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_graph_patterns.py:156`

### `test_active_union_then_close_at_cap`（method）— 源码第 166 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_graph_patterns.py:166`

### `test_gate_reasons_feed_rejection_shape`（method）— 源码第 181 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_graph_patterns.py:181`
