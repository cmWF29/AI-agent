---
source: ai_new/modules/agent_test/private/test_pure_edges.py
hash: 86c6414e3d08b2b5b01dd079399f77efb49980344aa48a2e095450d9eb8d668b
symbols:
- test_glob_one_star_question_literal
- test_glob_double_star_and_empty_segments
- test_note_ok_dict_text_and_event
- test_check_desc_variants
- test_three_verdicts
- test_append_keeps_old_and_adds_rule
- test_replace_replaces_whole_prompt
- _seed
- test_pm_execute_has_dispatch_and_prompt_governance
- test_pm_top_tools_include_knowledge_and_prompt_write
- test_pm_prompt_declares_authority_and_budget
- _states
- test_flatten_children_and_ref
- test_transition_guards
- test_terminal_stay_is_verified_without_redeclaring_target
- test_transition_parallel_and_terminal_drop
- test_transition_lists_start_and_in_place
- test_branch_matrix
- test_minimal_templates_terminal
- test_apply_overrides_add_remove_edges
- test_apply_overrides_keeps_ref_nodes
- test_collect_skips_bad_nodes_and_rewrites_ref_next
- test_refs_and_flow_to_states
- test_conditions_and_tools
- test_wrapper_tools_give_up_beyond_hop_limit
- test_stage_block_and_flow_context
- test_gaps_and_prompt_blocks
- test_hard_forbidden_all_rule_kinds
- test_stage_transition_recorded_artifacts_and_duplicate_must
- test_bind_tools_and_position
- test_positions_list_get_design_summary
- test_prompt_and_checkp
- test_kind_file_prompt_path_save
- test_skills_list_status_uninstall
- test_react_structural_check_skips_files
- test_stage_slice_skips_non_dict_items
- test_git_sub_global_options_variants
- test_open_write_targets_edge_parsing
- test_need_item_min_count_and_need_line_no_need
- test_parallel_targets_both_merge_into_kept
- test_condition_unmet_renders_artifact_and_contains
- test_forbiddenp_git_guard_skips_non_shell_tool
- test_stage_blockp_renders_evidence_command_hint
- test_git_status_entries_parses_nul_format
- test_workspace_changes_is_difference_minus_data_layer
- test_transition_echoes_unchecked_evidence
- test_hash_paths_skips_deleted_unmerged_and_dirs
- test_fingerprints_must_line_up_with_paths
- test_git_branch_parses_abbrev_ref
- test_work_branch_truth_table
- test_must_branch_evidence_accepts_existing_branch
- test_command_evidence_kinds_are_the_declared_ones
generated: gen_docs.py v1
updated_at: '2026-11-25T22:42:28'
---

# test_pure_edges.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

岗位库/拆解纯函数边界：通配、状态机契约、评审三态、岗位清单与 Skill 级联。

## 符号

### `test_glob_one_star_question_literal`（method）— 源码第 17 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_edges.py:17`

### `test_glob_double_star_and_empty_segments`（method）— 源码第 27 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_edges.py:27`

### `test_note_ok_dict_text_and_event`（method）— 源码第 36 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_edges.py:36`

### `test_check_desc_variants`（method）— 源码第 42 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_edges.py:42`

### `test_three_verdicts`（method）— 源码第 56 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_edges.py:56`

### `test_append_keeps_old_and_adds_rule`（method）— 源码第 70 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_edges.py:70`

### `test_replace_replaces_whole_prompt`（method）— 源码第 77 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_edges.py:77`

### `_seed`（method）— 源码第 83 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_edges.py:83`

### `test_pm_execute_has_dispatch_and_prompt_governance`（method）— 源码第 88 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_edges.py:88`

### `test_pm_top_tools_include_knowledge_and_prompt_write`（method）— 源码第 98 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_edges.py:98`

### `test_pm_prompt_declares_authority_and_budget`（method）— 源码第 105 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_edges.py:105`

### `_states`（method）— 源码第 114 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_edges.py:114`

### `test_flatten_children_and_ref`（method）— 源码第 123 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_edges.py:123`

### `test_transition_guards`（method）— 源码第 132 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_edges.py:132`

### `test_terminal_stay_is_verified_without_redeclaring_target`（method）— 源码第 159 行
- 职责: 已在终态时纯正文结束不能白拿完成：系统按当前终态原地核验交付件。
- 位置: `ai_new/modules/agent_test/private/test_pure_edges.py:159`

### `test_transition_parallel_and_terminal_drop`（method）— 源码第 179 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_edges.py:179`

### `test_transition_lists_start_and_in_place`（method）— 源码第 188 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_edges.py:188`

### `test_branch_matrix`（method）— 源码第 215 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_edges.py:215`

### `test_minimal_templates_terminal`（method）— 源码第 263 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_edges.py:263`

### `test_apply_overrides_add_remove_edges`（method）— 源码第 271 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_edges.py:271`

### `test_apply_overrides_keeps_ref_nodes`（method）— 源码第 280 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_edges.py:280`

### `test_collect_skips_bad_nodes_and_rewrites_ref_next`（method）— 源码第 290 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_edges.py:290`

### `test_refs_and_flow_to_states`（method）— 源码第 297 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_edges.py:297`

### `test_conditions_and_tools`（method）— 源码第 307 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_edges.py:307`

### `test_wrapper_tools_give_up_beyond_hop_limit`（method）— 源码第 329 行
- 职责: 包装态沿 next 连跳超过上限仍无 tools：不死循环，回退调用方清单。
- 位置: `ai_new/modules/agent_test/private/test_pure_edges.py:329`

### `test_stage_block_and_flow_context`（method）— 源码第 341 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_edges.py:341`

### `test_gaps_and_prompt_blocks`（method）— 源码第 369 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_edges.py:369`

### `test_hard_forbidden_all_rule_kinds`（method）— 源码第 397 行
- 职责: 硬红线每种规则都要有“命中/不命中”两路，不能因为没测到就留裸露分支。
- 位置: `ai_new/modules/agent_test/private/test_pure_edges.py:397`

### `test_stage_transition_recorded_artifacts_and_duplicate_must`（method）— 源码第 481 行
- 职责: 本轮动作/写盘账本要并进证据；同一条 must 重复出现只记一次缺口。
- 位置: `ai_new/modules/agent_test/private/test_pure_edges.py:481`

### `test_bind_tools_and_position`（method）— 源码第 503 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_edges.py:503`

### `test_positions_list_get_design_summary`（method）— 源码第 513 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_edges.py:513`

### `test_prompt_and_checkp`（method）— 源码第 551 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_edges.py:551`

### `test_kind_file_prompt_path_save`（method）— 源码第 583 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_edges.py:583`

### `test_skills_list_status_uninstall`（method）— 源码第 600 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_edges.py:600`

### `test_react_structural_check_skips_files`（method）— 源码第 646 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_edges.py:646`

### `test_stage_slice_skips_non_dict_items`（method）— 源码第 664 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_edges.py:664`

### `test_git_sub_global_options_variants`（method）— 源码第 668 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_edges.py:668`

### `test_open_write_targets_edge_parsing`（method）— 源码第 675 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_edges.py:675`

### `test_need_item_min_count_and_need_line_no_need`（method）— 源码第 685 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_edges.py:685`

### `test_parallel_targets_both_merge_into_kept`（method）— 源码第 691 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_edges.py:691`

### `test_condition_unmet_renders_artifact_and_contains`（method）— 源码第 702 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_edges.py:702`

### `test_forbiddenp_git_guard_skips_non_shell_tool`（method）— 源码第 715 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_edges.py:715`

### `test_stage_blockp_renders_evidence_command_hint`（method）— 源码第 723 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_edges.py:723`

### `test_git_status_entries_parses_nul_format`（method）— 源码第 739 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_edges.py:739`

### `test_workspace_changes_is_difference_minus_data_layer`（method）— 源码第 748 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_edges.py:748`

### `test_transition_echoes_unchecked_evidence`（method）— 源码第 782 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_edges.py:782`

### `test_hash_paths_skips_deleted_unmerged_and_dirs`（method）— 源码第 809 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_edges.py:809`

### `test_fingerprints_must_line_up_with_paths`（method）— 源码第 816 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_edges.py:816`

### `test_git_branch_parses_abbrev_ref`（method）— 源码第 839 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_edges.py:839`

### `test_work_branch_truth_table`（method）— 源码第 852 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_edges.py:852`

### `test_must_branch_evidence_accepts_existing_branch`（method）— 源码第 867 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_edges.py:867`

### `test_command_evidence_kinds_are_the_declared_ones`（method）— 源码第 889 行
- 职责: 表与实现同源：声明的每种 command 证据都能被实现识别，未声明的不会被误认。
- 位置: `ai_new/modules/agent_test/private/test_pure_edges.py:889`
