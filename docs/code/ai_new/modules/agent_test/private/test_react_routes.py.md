---
source: ai_new/modules/agent_test/private/test_react_routes.py
hash: 293245d3ad1455875e99491c0cfd80296940e539fc6df2979caca321f0d3ae72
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
> 职责/入参出参/副作用/依赖/不变量/关联需求由人工在下方补充；生成器只提取 docstring 与符号。

## 概览

ReAct 路由单测：装配注册、工具分级落盘、检查点与闭环（模型→工具→收口）。

## 符号

### `__init__`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `__init__`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `register`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `acall`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `call`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `__init__`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `acall`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `calls_llm`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `answers_of_llm`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `cancelled`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `stream_clear`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `apply`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `make_ctx`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_setup_registers_all_names`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_msg_tpl_reads_store_and_degrades`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_fold_returns_llm_state_and_skips_system`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_fold_degrades_without_instruction_or_answer`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_route_folds_after_three_tool_steps`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_route_skips_fold_below_threshold`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_route_fold_empty_keeps_archive`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_fold_bad_answer_and_compact_view_edges`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_template_with_project`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_template_without_project_drops_segment`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_collapses_double_slash`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_empty_template_or_empty_result_falls_back`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_broken_template_falls_back_instead_of_raising`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_default_budget_keeps_control_plane_results_inline`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_stash_note_does_not_advertise_artifact_read`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_small_output_passes_through`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_large_output_stashed_with_note`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_large_output_without_ids_uses_stamp`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_apply_failure_falls_back_to_full_text`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_apply_returns_none_treated_as_empty`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_tool_then_final`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_artifact_path_does_not_shadow_session_path`（method）
- 职责: 交付件回执的 path 不能覆盖会话路径：检查点必须只写会话记录。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_checkpoint_once_per_tool_batch`（method）
- 职责: 同一批工具结果只落一次检查点：写盘次数 1+N 收到 1+1，内容不变。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_missing_react_cap_fails_loud`（method）
- 职责: 轮次上限缺失不是“零步跑完”：显式报配置错误，不能让会话静默空转。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_tool_without_ok_true_is_not_stage_evidence`（method）
- 职责: 动作证据只认 ok is True：业务错误码或缺失 ok 都不能冒充“本阶段已执行”。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_tool_with_ok_true_is_stage_evidence`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_failed_checkpoint_leaves_trace`（method）
- 职责: 检查点写盘失败不能完全无痕：会话快照里要留下次数与原因。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_stage_transition_bad_arguments_returns_tool_error`（method）
- 职责: 迁移参数坏掉不能静默改阶段：回一条工具错误，模型看到后自行修正。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_stage_transition_non_object_arguments_are_rejected`（method）
- 职责: 迁移参数不是对象时不改阶段：同样只回工具错误，不写坏阶段。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_stage_transition_mixed_with_business_tool_is_rejected`（method）
- 职责: 迁移必须独占响应：和业务工具混发只回错误，两者都不落。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_stage_transition_tool_is_the_structured_move`（method）
- 职责: 阶段迁移是动作调用：系统校验后落阶段，不把调用当业务工具执行。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_write_action_is_blocked_at_execution_point`（method）
- 职责: 停在禁写阶段时，shell 写动作在执行点被拒，不能先改完再等迁移发现。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_plain_text_without_stage_finishes_without_second_call`（method）
- 职责: 没有工具调用就是终点：缺失 stage 不再回灌第二次模型调用。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_plain_text_ends_even_when_previous_turns_lack_stage`（method）
- 职责: 连续纯文本不再被反复催：每一轮都只调一次模型，阶段由会话层继承。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_tool_outside_stage_is_not_executed`（method）
- 职责: 阶段外工具即使被模型硬报也不执行：裁剪不是只从 schema 里消失。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_tool_outside_stage_without_template_still_explains`（method）
- 职责: 模板缺失也不能回一条空错误：必须告诉模型为什么被拦、下一步怎么做。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_stage_transition_reads_session_todos`（method）
- 职责: todo_min 门禁读会话 todos，不是永远空表；有清单才能过计划/理解态。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_stage_required_tool_tracks_successful_calls`（method）
- 职责: required_tools 由状态机声明：没调过就拒；工具成功后下一轮才放行。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_plain_text_invalid_stage_finishes_without_nudge`（method）
- 职责: 纯文本声称不可达阶段：会话层校验拒绝，但 react 不再回灌第二次模型调用。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_answer_not_dict_treated_as_empty`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_llm_failure_marks_failed_and_cancelled`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_gate_cancelled_before_call`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_max_steps_override_stops_after_tool_step`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_cap_from_config_when_no_max_steps`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_tool_unexpected_error_becomes_observation`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_tool_error_becomes_observation`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_pointer_and_fallback`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_missing_path_or_session_skips`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_clock_failure_swallowed`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_writes_record`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_payload_wins`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `__init__`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `call`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `acall`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_git_ctx`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_cfg_list_only_accepts_list_of_text`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_git_branch_reads_current_branch`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_git_run_returns_output_or_none`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_snapshot_is_status_plus_fingerprints`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_snapshot_skips_hashing_when_nothing_changed`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_snapshot_unavailable_shapes`（method）
- 职责: 取不到证据的各种形状都回 None：原因由上层标 unchecked，不在这里猜。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_baseline_captured_on_stage_entry_only`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_evidence_is_current_minus_baseline`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_evidence_unchecked_is_explicit`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_route_run_captures_baseline_before_any_action`（method）
- 职责: 主循环每轮开始先留快照；没有项目根的会话取不到证据也不报错。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充
