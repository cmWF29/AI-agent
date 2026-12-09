---
source: ai_new/modules/agent_test/private/test_role_state.py
hash: e1ca3efad37f0f32dd639f9df88f2c39d3a82e7c9ed010a3bc08566ff75ad524
symbols:
- _terminal_contract
- test_enter_terminal_requires_terminal_gate
- test_enter_terminal_with_evidence_passes
- test_enter_terminal_empty_report_is_condition_unmet
- test_enter_terminal_without_report_is_condition_unmet
- test_terminal_must_evidence_replaces_model_checklist
- test_terminal_must_evidence_rejects_short_artifact_even_if_checked
- test_terminal_must_evidence_tool_requires_real_call
- test_artifact_check_accepts_only_sized_receipts
- test_stage_block_marks_evidence_musts
- test_hard_git_guard_blocks_direct_commit_and_force_push
- test_hard_review_guard_requires_other_completed_role
- test_hard_install_and_code_guards
- test_hard_ci_guard_and_artifact_min
- test_hard_tool_forbid
- test_write_command_classifier_covers_shell_shapes
- test_hard_no_shell_write_blocks_test_file_edits
- test_ticket_paths_ignores_non_dict_items
- test_report_size_evidence_is_objective
- test_contract_edit_ignores_bad_nodes_and_replaces_duplicate_add
- test_enter_terminal_without_check_on_enter_only_needs_source_gate
- test_terminal_completed_only_with_passed_gate
- test_terminal_without_progress_blocks_after_two_turns
- test_terminal_gate_rejection_is_blocked
- test_failed_run_is_failed
- test_blocked_role_does_not_auto_redispatch
- test_finish_persists_completed_state
- test_finish_persists_blocked_state
- test_ticket_role_row_receives_system_state
- test_ticket_role_row_receives_explicit_role
- test_usage_mark_non_int_usage_counts_zero
generated: gen_docs.py v1
updated_at: '2026-12-04T12:39:52'
---

# test_role_state.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

岗位终态与角色状态裁决：系统判定，不让模型自称完成。

## 符号

### `_terminal_contract`（function）— 源码第 16 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_state.py:16`

### `test_enter_terminal_requires_terminal_gate`（method）— 源码第 31 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_state.py:31`

### `test_enter_terminal_with_evidence_passes`（method）— 源码第 41 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_state.py:41`

### `test_enter_terminal_empty_report_is_condition_unmet`（method）— 源码第 50 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_state.py:50`

### `test_enter_terminal_without_report_is_condition_unmet`（method）— 源码第 60 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_state.py:60`

### `test_terminal_must_evidence_replaces_model_checklist`（method）— 源码第 69 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_state.py:69`

### `test_terminal_must_evidence_rejects_short_artifact_even_if_checked`（method）— 源码第 83 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_state.py:83`

### `test_terminal_must_evidence_tool_requires_real_call`（method）— 源码第 99 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_state.py:99`

### `test_artifact_check_accepts_only_sized_receipts`（method）— 源码第 115 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_state.py:115`

### `test_stage_block_marks_evidence_musts`（method）— 源码第 125 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_state.py:125`

### `test_hard_git_guard_blocks_direct_commit_and_force_push`（method）— 源码第 144 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_state.py:144`

### `test_hard_review_guard_requires_other_completed_role`（method）— 源码第 172 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_state.py:172`

### `test_hard_install_and_code_guards`（method）— 源码第 194 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_state.py:194`

### `test_hard_ci_guard_and_artifact_min`（method）— 源码第 218 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_state.py:218`

### `test_hard_tool_forbid`（method）— 源码第 235 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_state.py:235`

### `test_write_command_classifier_covers_shell_shapes`（method）— 源码第 248 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_state.py:248`

### `test_hard_no_shell_write_blocks_test_file_edits`（method）— 源码第 283 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_state.py:283`

### `test_ticket_paths_ignores_non_dict_items`（method）— 源码第 296 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_state.py:296`

### `test_report_size_evidence_is_objective`（method）— 源码第 300 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_state.py:300`

### `test_contract_edit_ignores_bad_nodes_and_replaces_duplicate_add`（method）— 源码第 314 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_state.py:314`

### `test_enter_terminal_without_check_on_enter_only_needs_source_gate`（method）— 源码第 321 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_state.py:321`

### `test_terminal_completed_only_with_passed_gate`（method）— 源码第 331 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_state.py:331`

### `test_terminal_without_progress_blocks_after_two_turns`（method）— 源码第 337 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_state.py:337`

### `test_terminal_gate_rejection_is_blocked`（method）— 源码第 344 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_state.py:344`

### `test_failed_run_is_failed`（method）— 源码第 350 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_state.py:350`

### `test_blocked_role_does_not_auto_redispatch`（method）— 源码第 355 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_state.py:355`

### `test_finish_persists_completed_state`（method）— 源码第 365 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_state.py:365`

### `test_finish_persists_blocked_state`（method）— 源码第 374 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_state.py:374`

### `test_ticket_role_row_receives_system_state`（method）— 源码第 384 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_state.py:384`

### `test_ticket_role_row_receives_explicit_role`（method）— 源码第 394 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_state.py:394`

### `test_usage_mark_non_int_usage_counts_zero`（method）— 源码第 401 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_state.py:401`
