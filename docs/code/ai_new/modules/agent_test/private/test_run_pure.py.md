---
source: ai_new/modules/agent_test/private/test_run_pure.py
hash: b033e75ed7802b2ec0150c66b91712924ced95fddcfd4f6d843954b3e9ae22c5
symbols:
- test_append_mark
- test_finish_core
- test_wire_bundle_defaults
- test_trim_wires_keeps_latest_rounds
- test_mark_keeps_later_messages
- test_finish_restores_tail_dropped_by_rebuild
- test_finish_extra_no_match
- test_finish_keeps_task_appended_during_run
- test_finish_merge_idempotent
- test_finish_stage_approved_transition_not_rechecked
- test_finish_stage
- test_finish_stage_fallback_and_verdict
- test_resume
- test_stuck
- test_reply_stats_active
- test_waiting
- test_merge_unplaced_and_duplicate_keys
- test_merge_latest_never_resurrects_system
- test_evidence_skips_empty_text_but_keeps_calls
- test_reuse_rank_and_bad_order_values
- test_flow_not_terminal_with_unknown_stage_alert
- test_flow_repush_with_unknown_stage_goes_idle
- test_flow_pass_stalls_without_progress
- test_flow_pass_stalls_on_stage_cap
- test_stalled_text_fallbacks
- test_flow
- test_inline_pointer_and_broken_store
generated: gen_docs.py v1
updated_at: '2026-11-26T02:51:41'
---

# test_run_pure.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 职责/入参出参/副作用/依赖/不变量/关联需求由人工在下方补充；生成器只提取 docstring 与符号。

## 概览

sessions/private/_run_pure.py 全分支单测。

## 符号

### `test_append_mark`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_finish_core`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_wire_bundle_defaults`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_trim_wires_keeps_latest_rounds`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_mark_keeps_later_messages`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_finish_restores_tail_dropped_by_rebuild`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_finish_extra_no_match`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_finish_keeps_task_appended_during_run`（method）
- 职责: 回归 T-20261129-0001 AC1/AC3：一轮在跑期间复用会话追加的 user 任务，
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_finish_merge_idempotent`（method）
- 职责: AC2：同一快照重复收尾，结果一致，不产生重复、不改顺序。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_finish_stage_approved_transition_not_rechecked`（method）
- 职责: 动作点已放行的迁移：收尾复核不能拿源态清单把新阶段打回原态。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_finish_stage`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_finish_stage_fallback_and_verdict`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_resume`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_stuck`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_reply_stats_active`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_waiting`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_merge_unplaced_and_duplicate_keys`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_merge_latest_never_resurrects_system`（method）
- 职责: 盘上的旧人设/阶段块是历史快照，不能补回本轮视图。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_evidence_skips_empty_text_but_keeps_calls`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_reuse_rank_and_bad_order_values`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_flow_not_terminal_with_unknown_stage_alert`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_flow_repush_with_unknown_stage_goes_idle`（method）
- 职责: 回催但阶段非法：不派发，必须复位 idle，不能留 queued 等下一轮。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_flow_pass_stalls_without_progress`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_flow_pass_stalls_on_stage_cap`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_stalled_text_fallbacks`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_flow`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_inline_pointer_and_broken_store`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充
