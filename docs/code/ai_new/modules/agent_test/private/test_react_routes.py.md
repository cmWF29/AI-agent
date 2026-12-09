---
source: ai_new/modules/agent_test/private/test_react_routes.py
hash: b4efbc90169cf9cb8fe0151966cf6b41d825969414f798e415bfcfba7e473f5a
symbols:
- __init__
- __init__
- register
- acall
- call
- __init__
- acall
- calls_llm
- answers_of_llm
- cancelled
- stream_clear
- apply
- make_ctx
- test_setup_registers_all_names
- test_msg_tpl_reads_store_and_degrades
- test_fold_returns_llm_state_and_skips_system
- test_fold_degrades_without_instruction_or_answer
- test_route_folds_after_three_tool_steps
- test_route_skips_fold_below_threshold
- test_route_fold_empty_keeps_archive
- test_fold_bad_answer_and_compact_view_edges
- test_template_with_project
- test_template_without_project_drops_segment
- test_collapses_double_slash
- test_empty_template_or_empty_result_falls_back
- test_broken_template_falls_back_instead_of_raising
- test_default_budget_keeps_control_plane_results_inline
- test_stash_note_does_not_advertise_artifact_read
- test_small_output_passes_through
- test_large_output_stashed_with_note
- test_large_output_without_ids_uses_stamp
- test_apply_failure_falls_back_to_full_text
- test_apply_returns_none_treated_as_empty
- test_tool_then_final
- test_artifact_path_does_not_shadow_session_path
- test_checkpoint_once_per_tool_batch
- test_missing_react_cap_fails_loud
- test_tool_without_ok_true_is_not_stage_evidence
- test_tool_with_ok_true_is_stage_evidence
- test_failed_checkpoint_leaves_trace
- test_stage_transition_bad_arguments_returns_tool_error
- test_stage_transition_non_object_arguments_are_rejected
- test_stage_transition_mixed_with_business_tool_is_rejected
- test_stage_transition_tool_is_the_structured_move
- test_write_action_is_blocked_at_execution_point
- test_plain_text_without_stage_finishes_without_second_call
- test_plain_text_ends_even_when_previous_turns_lack_stage
- test_tool_outside_stage_is_not_executed
- test_tool_outside_stage_without_template_still_explains
- test_stage_transition_reads_session_todos
- test_stage_required_tool_tracks_successful_calls
- test_plain_text_invalid_stage_finishes_without_nudge
- test_answer_not_dict_treated_as_empty
- test_llm_failure_marks_failed_and_cancelled
- test_gate_cancelled_before_call
- test_max_steps_override_stops_after_tool_step
- test_cap_from_config_when_no_max_steps
- test_tool_unexpected_error_becomes_observation
- test_tool_error_becomes_observation
- test_pointer_and_fallback
- test_missing_path_or_session_skips
- test_clock_failure_swallowed
- test_writes_record
- test_payload_wins
- __init__
- call
- acall
- _git_ctx
- test_cfg_list_only_accepts_list_of_text
- test_git_branch_reads_current_branch
- test_git_run_returns_output_or_none
- test_snapshot_is_status_plus_fingerprints
- test_snapshot_skips_hashing_when_nothing_changed
- test_snapshot_unavailable_shapes
- test_baseline_captured_on_stage_entry_only
- test_evidence_is_current_minus_baseline
- test_evidence_unchecked_is_explicit
- test_route_run_captures_baseline_before_any_action
generated: gen_docs.py v1
updated_at: '2026-11-26T09:53:21'
---

# test_react_routes.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

ReAct 路由单测：装配注册、工具分级落盘、检查点与闭环（模型→工具→收口）。

## 符号

### `__init__`（method）— 源码第 22 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:22`

### `__init__`（method）— 源码第 30 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:30`

### `register`（method）— 源码第 46 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:46`

### `acall`（method）— 源码第 49 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:49`

### `call`（method）— 源码第 55 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:55`

### `__init__`（method）— 源码第 96 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:96`

### `acall`（method）— 源码第 105 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:105`

### `calls_llm`（method）— 源码第 111 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:111`

### `answers_of_llm`（method）— 源码第 114 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:114`

### `cancelled`（method）— 源码第 117 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:117`

### `stream_clear`（method）— 源码第 120 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:120`

### `apply`（method）— 源码第 123 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:123`

### `make_ctx`（function）— 源码第 128 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:128`

### `test_setup_registers_all_names`（method）— 源码第 142 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:142`

### `test_msg_tpl_reads_store_and_degrades`（method）— 源码第 149 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:149`

### `test_fold_returns_llm_state_and_skips_system`（method）— 源码第 159 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:159`

### `test_fold_degrades_without_instruction_or_answer`（method）— 源码第 173 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:173`

### `test_route_folds_after_three_tool_steps`（method）— 源码第 181 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:181`

### `test_route_skips_fold_below_threshold`（method）— 源码第 198 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:198`

### `test_route_fold_empty_keeps_archive`（method）— 源码第 213 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:213`

### `test_fold_bad_answer_and_compact_view_edges`（method）— 源码第 229 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:229`

### `test_template_with_project`（method）— 源码第 240 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:240`

### `test_template_without_project_drops_segment`（method）— 源码第 244 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:244`

### `test_collapses_double_slash`（method）— 源码第 249 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:249`

### `test_empty_template_or_empty_result_falls_back`（method）— 源码第 252 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:252`

### `test_broken_template_falls_back_instead_of_raising`（method）— 源码第 256 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:256`

### `test_default_budget_keeps_control_plane_results_inline`（method）— 源码第 264 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:264`

### `test_stash_note_does_not_advertise_artifact_read`（method）— 源码第 272 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:272`

### `test_small_output_passes_through`（method）— 源码第 283 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:283`

### `test_large_output_stashed_with_note`（method）— 源码第 288 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:288`

### `test_large_output_without_ids_uses_stamp`（method）— 源码第 300 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:300`

### `test_apply_failure_falls_back_to_full_text`（method）— 源码第 308 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:308`

### `test_apply_returns_none_treated_as_empty`（method）— 源码第 313 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:313`

### `test_tool_then_final`（method）— 源码第 321 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:321`

### `test_artifact_path_does_not_shadow_session_path`（method）— 源码第 353 行
- 职责: 交付件回执的 path 不能覆盖会话路径：检查点必须只写会话记录。
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:353`

### `test_checkpoint_once_per_tool_batch`（method）— 源码第 382 行
- 职责: 同一批工具结果只落一次检查点：写盘次数 1+N 收到 1+1，内容不变。
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:382`

### `test_missing_react_cap_fails_loud`（method）— 源码第 399 行
- 职责: 轮次上限缺失不是“零步跑完”：显式报配置错误，不能让会话静默空转。
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:399`

### `test_tool_without_ok_true_is_not_stage_evidence`（method）— 源码第 411 行
- 职责: 动作证据只认 ok is True：业务错误码或缺失 ok 都不能冒充“本阶段已执行”。
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:411`

### `test_tool_with_ok_true_is_stage_evidence`（method）— 源码第 422 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:422`

### `test_failed_checkpoint_leaves_trace`（method）— 源码第 430 行
- 职责: 检查点写盘失败不能完全无痕：会话快照里要留下次数与原因。
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:430`

### `test_stage_transition_bad_arguments_returns_tool_error`（method）— 源码第 439 行
- 职责: 迁移参数坏掉不能静默改阶段：回一条工具错误，模型看到后自行修正。
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:439`

### `test_stage_transition_non_object_arguments_are_rejected`（method）— 源码第 455 行
- 职责: 迁移参数不是对象时不改阶段：同样只回工具错误，不写坏阶段。
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:455`

### `test_stage_transition_mixed_with_business_tool_is_rejected`（method）— 源码第 470 行
- 职责: 迁移必须独占响应：和业务工具混发只回错误，两者都不落。
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:470`

### `test_stage_transition_tool_is_the_structured_move`（method）— 源码第 488 行
- 职责: 阶段迁移是动作调用：系统校验后落阶段，不把调用当业务工具执行。
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:488`

### `test_write_action_is_blocked_at_execution_point`（method）— 源码第 511 行
- 职责: 停在禁写阶段时，shell 写动作在执行点被拒，不能先改完再等迁移发现。
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:511`

### `test_plain_text_without_stage_finishes_without_second_call`（method）— 源码第 531 行
- 职责: 没有工具调用就是终点：缺失 stage 不再回灌第二次模型调用。
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:531`

### `test_plain_text_ends_even_when_previous_turns_lack_stage`（method）— 源码第 540 行
- 职责: 连续纯文本不再被反复催：每一轮都只调一次模型，阶段由会话层继承。
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:540`

### `test_tool_outside_stage_is_not_executed`（method）— 源码第 551 行
- 职责: 阶段外工具即使被模型硬报也不执行：裁剪不是只从 schema 里消失。
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:551`

### `test_tool_outside_stage_without_template_still_explains`（method）— 源码第 565 行
- 职责: 模板缺失也不能回一条空错误：必须告诉模型为什么被拦、下一步怎么做。
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:565`

### `test_stage_transition_reads_session_todos`（method）— 源码第 579 行
- 职责: todo_min 门禁读会话 todos，不是永远空表；有清单才能过计划/理解态。
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:579`

### `test_stage_required_tool_tracks_successful_calls`（method）— 源码第 594 行
- 职责: required_tools 由状态机声明：没调过就拒；工具成功后下一轮才放行。
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:594`

### `test_plain_text_invalid_stage_finishes_without_nudge`（method）— 源码第 621 行
- 职责: 纯文本声称不可达阶段：会话层校验拒绝，但 react 不再回灌第二次模型调用。
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:621`

### `test_answer_not_dict_treated_as_empty`（method）— 源码第 635 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:635`

### `test_llm_failure_marks_failed_and_cancelled`（method）— 源码第 641 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:641`

### `test_gate_cancelled_before_call`（method）— 源码第 649 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:649`

### `test_max_steps_override_stops_after_tool_step`（method）— 源码第 658 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:658`

### `test_cap_from_config_when_no_max_steps`（method）— 源码第 667 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:667`

### `test_tool_unexpected_error_becomes_observation`（method）— 源码第 674 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:674`

### `test_tool_error_becomes_observation`（method）— 源码第 690 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:690`

### `test_pointer_and_fallback`（method）— 源码第 708 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:708`

### `test_missing_path_or_session_skips`（method）— 源码第 721 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:721`

### `test_clock_failure_swallowed`（method）— 源码第 728 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:728`

### `test_writes_record`（method）— 源码第 735 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:735`

### `test_payload_wins`（method）— 源码第 746 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:746`

### `__init__`（method）— 源码第 760 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:760`

### `call`（method）— 源码第 772 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:772`

### `acall`（method）— 源码第 783 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:783`

### `_git_ctx`（function）— 源码第 802 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:802`

### `test_cfg_list_only_accepts_list_of_text`（method）— 源码第 815 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:815`

### `test_git_branch_reads_current_branch`（method）— 源码第 822 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:822`

### `test_git_run_returns_output_or_none`（method）— 源码第 839 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:839`

### `test_snapshot_is_status_plus_fingerprints`（method）— 源码第 848 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:848`

### `test_snapshot_skips_hashing_when_nothing_changed`（method）— 源码第 858 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:858`

### `test_snapshot_unavailable_shapes`（method）— 源码第 864 行
- 职责: 取不到证据的各种形状都回 None：原因由上层标 unchecked，不在这里猜。
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:864`

### `test_baseline_captured_on_stage_entry_only`（method）— 源码第 885 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:885`

### `test_evidence_is_current_minus_baseline`（method）— 源码第 912 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:912`

### `test_evidence_unchecked_is_explicit`（method）— 源码第 925 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:925`

### `test_route_run_captures_baseline_before_any_action`（method）— 源码第 939 行
- 职责: 主循环每轮开始先留快照；没有项目根的会话取不到证据也不报错。
- 位置: `ai_new/modules/agent_test/private/test_react_routes.py:939`
