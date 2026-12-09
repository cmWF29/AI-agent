---
source: ai_new/modules/agent_test/private/test_run_pure.py
hash: 5b311208dc306cdacbf2dafdcf79dfec642c9d2522914f5d67ecd68a0fefac86
symbols:
- test_append_mark
- test_finish_core
- test_wire_layout_pins_dir_and_prefix
- test_wire_prune_keeps_newest_and_drops_rest
- test_wire_prune_bytes_cap_drops_oldest_over_budget
- test_wire_prune_is_order_insensitive_and_handles_edges
- test_wire_prune_keep_zero_drops_all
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
- test_resume_picks_done_but_working
- test_resume_skips_active_and_freeze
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
- test_flow_pass_progress_not_stalled
- test_flow_no_stage_cap_babysitting
- test_stalled_text_fallbacks
- test_flow
- test_inline_pointer_and_broken_store
- _sig_of
- test_tail_text_ignores_summary_and_empty
- test_text_progress_changes_signature
- test_repeat_text_is_stall
- test_summary_rewrite_not_progress
- test_auto_step_text_round_not_stalled
- test_finish_persists_usage
- test_finish_without_usage_keeps_prior
- _rec
- _p
- test_waiting_on_working_role_not_stalled
- test_stall_fires_when_roles_terminal
- test_self_role_row_does_not_count
- test_noop_without_authority_or_same_project
- test_syncs_project_and_keeps_bind_fix_evidence
generated: gen_docs.py v1
updated_at: '2026-11-26T02:51:41'
---

# test_run_pure.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

sessions/private/_run_pure.py 全分支单测。

## 符号

### `test_append_mark`（method）— 源码第 14 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_run_pure.py:14`

### `test_finish_core`（method）— 源码第 42 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_run_pure.py:42`

### `test_wire_layout_pins_dir_and_prefix`（method）— 源码第 76 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_run_pure.py:76`

### `test_wire_prune_keeps_newest_and_drops_rest`（method）— 源码第 81 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_run_pure.py:81`

### `test_wire_prune_bytes_cap_drops_oldest_over_budget`（method）— 源码第 89 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_run_pure.py:89`

### `test_wire_prune_is_order_insensitive_and_handles_edges`（method）— 源码第 100 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_run_pure.py:100`

### `test_wire_prune_keep_zero_drops_all`（method）— 源码第 107 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_run_pure.py:107`

### `test_wire_bundle_defaults`（method）— 源码第 112 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_run_pure.py:112`

### `test_trim_wires_keeps_latest_rounds`（method）— 源码第 118 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_run_pure.py:118`

### `test_mark_keeps_later_messages`（method）— 源码第 130 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_run_pure.py:130`

### `test_finish_restores_tail_dropped_by_rebuild`（method）— 源码第 143 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_run_pure.py:143`

### `test_finish_extra_no_match`（method）— 源码第 153 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_run_pure.py:153`

### `test_finish_keeps_task_appended_during_run`（method）— 源码第 160 行
- 职责: 回归 T-20261129-0001 AC1/AC3：一轮在跑期间复用会话追加的 user 任务，
- 位置: `ai_new/modules/agent_test/private/test_run_pure.py:160`

### `test_finish_merge_idempotent`（method）— 源码第 179 行
- 职责: AC2：同一快照重复收尾，结果一致，不产生重复、不改顺序。
- 位置: `ai_new/modules/agent_test/private/test_run_pure.py:179`

### `test_finish_stage_approved_transition_not_rechecked`（method）— 源码第 191 行
- 职责: 动作点已放行的迁移：收尾复核不能拿源态清单把新阶段打回原态。
- 位置: `ai_new/modules/agent_test/private/test_run_pure.py:191`

### `test_finish_stage`（method）— 源码第 202 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_run_pure.py:202`

### `test_finish_stage_fallback_and_verdict`（method）— 源码第 260 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_run_pure.py:260`

### `test_resume`（method）— 源码第 273 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_run_pure.py:273`

### `test_resume_picks_done_but_working`（method）— 源码第 286 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_run_pure.py:286`

### `test_resume_skips_active_and_freeze`（method）— 源码第 304 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_run_pure.py:304`

### `test_stuck`（method）— 源码第 317 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_run_pure.py:317`

### `test_reply_stats_active`（method）— 源码第 333 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_run_pure.py:333`

### `test_waiting`（method）— 源码第 348 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_run_pure.py:348`

### `test_merge_unplaced_and_duplicate_keys`（method）— 源码第 360 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_run_pure.py:360`

### `test_merge_latest_never_resurrects_system`（method）— 源码第 368 行
- 职责: 盘上的旧人设/阶段块是历史快照，不能补回本轮视图。
- 位置: `ai_new/modules/agent_test/private/test_run_pure.py:368`

### `test_evidence_skips_empty_text_but_keeps_calls`（method）— 源码第 383 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_run_pure.py:383`

### `test_reuse_rank_and_bad_order_values`（method）— 源码第 401 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_run_pure.py:401`

### `test_flow_not_terminal_with_unknown_stage_alert`（method）— 源码第 408 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_run_pure.py:408`

### `test_flow_repush_with_unknown_stage_goes_idle`（method）— 源码第 415 行
- 职责: 回催但阶段非法：不派发，必须复位 idle，不能留 queued 等下一轮。
- 位置: `ai_new/modules/agent_test/private/test_run_pure.py:415`

### `test_flow_pass_stalls_without_progress`（method）— 源码第 427 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_run_pure.py:427`

### `test_flow_pass_progress_not_stalled`（method）— 源码第 447 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_run_pure.py:447`

### `test_flow_no_stage_cap_babysitting`（method）— 源码第 461 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_run_pure.py:461`

### `test_stalled_text_fallbacks`（method）— 源码第 469 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_run_pure.py:469`

### `test_flow`（method）— 源码第 474 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_run_pure.py:474`

### `test_inline_pointer_and_broken_store`（method）— 源码第 526 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_run_pure.py:526`

### `_sig_of`（method）— 源码第 553 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_run_pure.py:553`

### `test_tail_text_ignores_summary_and_empty`（method）— 源码第 558 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_run_pure.py:558`

### `test_text_progress_changes_signature`（method）— 源码第 566 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_run_pure.py:566`

### `test_repeat_text_is_stall`（method）— 源码第 573 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_run_pure.py:573`

### `test_summary_rewrite_not_progress`（method）— 源码第 578 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_run_pure.py:578`

### `test_auto_step_text_round_not_stalled`（method）— 源码第 584 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_run_pure.py:584`

### `test_finish_persists_usage`（method）— 源码第 598 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_run_pure.py:598`

### `test_finish_without_usage_keeps_prior`（method）— 源码第 609 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_run_pure.py:609`

### `_rec`（method）— 源码第 620 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_run_pure.py:620`

### `_p`（method）— 源码第 624 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_run_pure.py:624`

### `test_waiting_on_working_role_not_stalled`（method）— 源码第 628 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_run_pure.py:628`

### `test_stall_fires_when_roles_terminal`（method）— 源码第 637 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_run_pure.py:637`

### `test_self_role_row_does_not_count`（method）— 源码第 646 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_run_pure.py:646`

### `test_noop_without_authority_or_same_project`（method）— 源码第 658 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_run_pure.py:658`

### `test_syncs_project_and_keeps_bind_fix_evidence`（method）— 源码第 668 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_run_pure.py:668`
