---
source: ai_new/modules/agent_test/private/test_react_mechanisms.py
hash: 394fedf32cec9249b53af1a71692c071ac3fb25428a7d76d6c4594c093c0715f
symbols:
- _contract
- test_flow_legal_start_and_illegal_edges
- test_flow_checklist_blocks_until_all_must_items_checked
- test_flow_parallel_fanout_keeps_sibling_and_drops_terminal
- test_flow_contract_survives_json_roundtrip
- test_checklist_crud_is_deterministic_and_bounded
- test_checklist_context_is_complete_after_compaction
- test_context_view_keeps_system_summary_and_last_user_only
- test_round_summary_prefers_model_then_bounded_fallback
- test_checklist_hard_cap_and_noop_update_do_not_emit_patch
generated: gen_docs.py v1
updated_at: '2026-11-25T00:25:47'
---

# test_react_mechanisms.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

React 核心机制专项：流程状态机、清单状态机、逐轮压缩。

## 符号

### `_contract`（function）— 源码第 18 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_mechanisms.py:18`

### `test_flow_legal_start_and_illegal_edges`（function）— 源码第 32 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_mechanisms.py:32`

### `test_flow_checklist_blocks_until_all_must_items_checked`（function）— 源码第 54 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_mechanisms.py:54`

### `test_flow_parallel_fanout_keeps_sibling_and_drops_terminal`（function）— 源码第 68 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_mechanisms.py:68`

### `test_flow_contract_survives_json_roundtrip`（function）— 源码第 83 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_mechanisms.py:83`

### `test_checklist_crud_is_deterministic_and_bounded`（function）— 源码第 100 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_mechanisms.py:100`

### `test_checklist_context_is_complete_after_compaction`（function）— 源码第 128 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_mechanisms.py:128`

### `test_context_view_keeps_system_summary_and_last_user_only`（function）— 源码第 140 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_mechanisms.py:140`

### `test_round_summary_prefers_model_then_bounded_fallback`（function）— 源码第 156 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_mechanisms.py:156`

### `test_checklist_hard_cap_and_noop_update_do_not_emit_patch`（function）— 源码第 173 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_mechanisms.py:173`
