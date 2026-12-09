---
source: ai_new/modules/agent_test/private/test_loop_guard.py
hash: 365382979f3c9246c30156aa3f9574ec2e3e3d220a6c15c30ae28a5ddc3ee658
symbols:
- _digest
- _sig
- test_success_or_empty_out_has_no_signature
- test_same_failure_same_signature_and_differs_by_error
- test_counts_accumulate_and_streak_follows_same_signature
- test_progress_or_new_signature_resets_streak_but_not_ledger
- test_progress_without_failure_clears_streak
- test_below_limit_or_unconfigured_never_loops
- test_at_limit_codes_env_broken_for_env_error
- test_at_limit_codes_loop_detected_for_other_error
- test_note_lists_repeated_failures_only
- test_note_empty_without_template_or_repeats
- test_note_caps_listed_failures
- test_claimed_signature_must_exist_with_enough_count
- test_reason_follows_error_code_class
- test_hold_reasons_block_and_others_pass
- test_hold_reasons_match_between_modules
- test_report_blocked_always_included
- test_result_carries_error_ledger
- test_ticket_is_single_source_of_truth
- test_empty_sides_degrade_without_lock
- test_mismatch_corrects_and_locks_then_self_heals
- test_adopt_and_unchecked_paths
- test_human_message_unlocks_mechanism_lock
- test_human_message_unlocks_manual_freeze
- test_note_message_does_not_unlock
- test_human_message_keeps_non_hold_block
- test_mechanism_lock_wins_over_check
- test_failed_run_with_evidence_code_is_blocked_not_failed
- test_plain_failure_still_failed
- test_failed_round_still_persists_error_ledger
- test_success_round_clears_stale_last_error_but_keeps_ledger
- test_locked_session_goes_stale_not_resume
- test_frozen_session_goes_stale_with_freeze_code
- test_run_hold_blocks_manual_freeze
- test_unlocked_session_still_resumes
- _call
- __init__
- __init__
- register
- acall
- call
- __init__
- acall
- cancelled
- stream_clear
- apply
- _ctx
- _payload
- test_locked_session_refuses_without_llm_call
- test_unlocked_session_runs
- test_same_error_twice_breaks_with_evidence
- test_fail_note_injected_into_payload
- test_verified_evidence_locks_with_model_reply
- test_fabricated_evidence_is_rejected_and_loop_continues
- test_bad_blocked_shape_is_rejected_with_code
- test_max_steps_zero_falls_back_to_config_cap
- test_acc_usage_merges_calls_and_bad_value_counts_zero
- test_acc_usage_keeps_acc_when_add_empty
- test_none_when_absent_and_bad_when_not_alone
generated: gen_docs.py v1
updated_at: '2026-12-08T03:40:22'
---

# test_loop_guard.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

空转治理专项：失败签名账本、循环探针、再驱动门禁、绑定单源化、report_blocked 防谎报。

## 符号

### `_digest`（function）— 源码第 28 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:28`

### `_sig`（function）— 源码第 32 行
- 职责: 按运行时同一约定造签名：失败文本指纹经 codec.digest 注入。
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:32`

### `test_success_or_empty_out_has_no_signature`（method）— 源码第 45 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:45`

### `test_same_failure_same_signature_and_differs_by_error`（method）— 源码第 50 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:50`

### `test_counts_accumulate_and_streak_follows_same_signature`（method）— 源码第 64 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:64`

### `test_progress_or_new_signature_resets_streak_but_not_ledger`（method）— 源码第 73 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:73`

### `test_progress_without_failure_clears_streak`（method）— 源码第 83 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:83`

### `test_below_limit_or_unconfigured_never_loops`（method）— 源码第 93 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:93`

### `test_at_limit_codes_env_broken_for_env_error`（method）— 源码第 99 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:99`

### `test_at_limit_codes_loop_detected_for_other_error`（method）— 源码第 105 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:105`

### `test_note_lists_repeated_failures_only`（method）— 源码第 113 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:113`

### `test_note_empty_without_template_or_repeats`（method）— 源码第 119 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:119`

### `test_note_caps_listed_failures`（method）— 源码第 124 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:124`

### `test_claimed_signature_must_exist_with_enough_count`（method）— 源码第 131 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:131`

### `test_reason_follows_error_code_class`（method）— 源码第 138 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:138`

### `test_hold_reasons_block_and_others_pass`（method）— 源码第 147 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:147`

### `test_hold_reasons_match_between_modules`（method）— 源码第 153 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:153`

### `test_report_blocked_always_included`（method）— 源码第 158 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:158`

### `test_result_carries_error_ledger`（method）— 源码第 166 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:166`

### `test_ticket_is_single_source_of_truth`（method）— 源码第 175 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:175`

### `test_empty_sides_degrade_without_lock`（method）— 源码第 185 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:185`

### `test_mismatch_corrects_and_locks_then_self_heals`（method）— 源码第 197 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:197`

### `test_adopt_and_unchecked_paths`（method）— 源码第 212 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:212`

### `test_human_message_unlocks_mechanism_lock`（method）— 源码第 223 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:223`

### `test_human_message_unlocks_manual_freeze`（method）— 源码第 232 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:232`

### `test_note_message_does_not_unlock`（method）— 源码第 239 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:239`

### `test_human_message_keeps_non_hold_block`（method）— 源码第 245 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:245`

### `test_mechanism_lock_wins_over_check`（method）— 源码第 253 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:253`

### `test_failed_run_with_evidence_code_is_blocked_not_failed`（method）— 源码第 258 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:258`

### `test_plain_failure_still_failed`（method）— 源码第 264 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:264`

### `test_failed_round_still_persists_error_ledger`（method）— 源码第 271 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:271`

### `test_success_round_clears_stale_last_error_but_keeps_ledger`（method）— 源码第 286 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:286`

### `test_locked_session_goes_stale_not_resume`（method）— 源码第 301 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:301`

### `test_frozen_session_goes_stale_with_freeze_code`（method）— 源码第 311 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:311`

### `test_run_hold_blocks_manual_freeze`（method）— 源码第 322 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:322`

### `test_unlocked_session_still_resumes`（method）— 源码第 325 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:325`

### `_call`（function）— 源码第 337 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:337`

### `__init__`（method）— 源码第 342 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:342`

### `__init__`（method）— 源码第 350 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:350`

### `register`（method）— 源码第 368 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:368`

### `acall`（method）— 源码第 371 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:371`

### `call`（method）— 源码第 377 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:377`

### `__init__`（method）— 源码第 412 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:412`

### `acall`（method）— 源码第 416 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:416`

### `cancelled`（method）— 源码第 422 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:422`

### `stream_clear`（method）— 源码第 425 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:425`

### `apply`（method）— 源码第 428 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:428`

### `_ctx`（function）— 源码第 432 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:432`

### `_payload`（function）— 源码第 444 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:444`

### `test_locked_session_refuses_without_llm_call`（method）— 源码第 454 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:454`

### `test_unlocked_session_runs`（method）— 源码第 464 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:464`

### `test_same_error_twice_breaks_with_evidence`（method）— 源码第 472 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:472`

### `test_fail_note_injected_into_payload`（method）— 源码第 483 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:483`

### `test_verified_evidence_locks_with_model_reply`（method）— 源码第 502 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:502`

### `test_fabricated_evidence_is_rejected_and_loop_continues`（method）— 源码第 514 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:514`

### `test_bad_blocked_shape_is_rejected_with_code`（method）— 源码第 528 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:528`

### `test_max_steps_zero_falls_back_to_config_cap`（method）— 源码第 538 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:538`

### `test_acc_usage_merges_calls_and_bad_value_counts_zero`（method）— 源码第 548 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:548`

### `test_acc_usage_keeps_acc_when_add_empty`（method）— 源码第 555 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:555`

### `test_none_when_absent_and_bad_when_not_alone`（method）— 源码第 561 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_loop_guard.py:561`
