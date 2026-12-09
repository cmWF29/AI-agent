---
source: ai_new/modules/agent_test/private/test_react_pure.py
hash: e87548d23dcf21f1524efbde4fbaa942e08ee763af3ab1d82a9a6a57863f0165
symbols:
- test_list_type_becomes_array_with_items
- test_no_tools_yields_empty_object
- test_schemas_maps_each_tool
- test_schemas_without_tools
- test_stage_schema_appended_only_when_allowed
- test_stage_schema_without_contract_has_free_target
- test_assistant_minimal
- test_assistant_full
- test_assistant_ignores_empty_wire
- test_assistant_questions
- test_toolnames_handles_shape_gaps
- test_args_only_dict
- test_toolmsg_defaults_and_stamp
- test_step_shape
- test_result_empty_messages
- test_result_with_messages
- test_summary_msg_blank_returns_none
- test_summary_msg_strips
- test_context_view_keeps_system_summary_and_last_user
- test_context_view_drops_stale_system_nudges
- test_context_view_dedupes_legacy_system_snapshots
- test_context_view_skips_other_stage_until_current
- test_context_view_without_stage_keeps_latest_nudge
- test_context_view_without_user_or_summary
- test_checkpoint_overlays_fields
- test_checkpoint_keeps_record_when_nothing_given
- test_checkpoint_none_summary_kept
- test_checkpoint_copies_input_list
- test_attach_protocol_without_protocol
- test_attach_protocol_appends_to_first_system
- test_attach_protocol_without_system
- test_below_threshold
- test_above_threshold
- test_missing_content
- test_plain_text
- test_multiline_with_language
- test_multiline_without_closing_fence
- test_single_line_with_content
- test_single_line_language_only
- test_single_line_empty_body
- test_trims_surrounding_prose
- test_no_braces
- test_reversed_braces_kept
- test_single_brace_kept
- test_structured_reply
- test_structured_tuple_list_and_bad_list
- test_structured_none_values
- test_unstructured_falls_back_to_content
- test_obj_not_dict
- test_textify_non_str
- test_questions_shape
- test_questions_only_structured
- test_questions_bad_container
- test_by_model_passthrough
- test_no_turns_returns_base
- test_fallback_compresses_turns
- test_base_merged_then_truncated
- _base
- test_no_latest_keeps_messages
- test_appended_message_is_kept
- test_own_checkpoint_message_not_duplicated
- test_tail_dropped_by_rebuild_is_restored
- test_shorter_latest_keeps_messages
generated: gen_docs.py v1
updated_at: '2026-11-26T09:53:21'
---

# test_react_pure.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

ReAct 纯函数单测：形状成形、上下文治理、收口解析与摘要兜底。

## 符号

### `test_list_type_becomes_array_with_items`（method）— 源码第 13 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:13`

### `test_no_tools_yields_empty_object`（method）— 源码第 29 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:29`

### `test_schemas_maps_each_tool`（method）— 源码第 34 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:34`

### `test_schemas_without_tools`（method）— 源码第 44 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:44`

### `test_stage_schema_appended_only_when_allowed`（method）— 源码第 48 行
- 职责: 迁移工具只在声明允许时进入工具表，目标枚举来自状态机。
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:48`

### `test_stage_schema_without_contract_has_free_target`（method）— 源码第 60 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:60`

### `test_assistant_minimal`（method）— 源码第 66 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:66`

### `test_assistant_full`（method）— 源码第 70 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:70`

### `test_assistant_ignores_empty_wire`（method）— 源码第 78 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:78`

### `test_assistant_questions`（method）— 源码第 82 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:82`

### `test_toolnames_handles_shape_gaps`（method）— 源码第 87 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:87`

### `test_args_only_dict`（method）— 源码第 92 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:92`

### `test_toolmsg_defaults_and_stamp`（method）— 源码第 97 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:97`

### `test_step_shape`（method）— 源码第 103 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:103`

### `test_result_empty_messages`（method）— 源码第 107 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:107`

### `test_result_with_messages`（method）— 源码第 114 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:114`

### `test_summary_msg_blank_returns_none`（method）— 源码第 124 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:124`

### `test_summary_msg_strips`（method）— 源码第 128 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:128`

### `test_context_view_keeps_system_summary_and_last_user`（method）— 源码第 132 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:132`

### `test_context_view_drops_stale_system_nudges`（method）— 源码第 141 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:141`

### `test_context_view_dedupes_legacy_system_snapshots`（method）— 源码第 154 行
- 职责: 旧存档回灌的多份人设/流程块：只留首份人设和当前阶段流程块。
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:154`

### `test_context_view_skips_other_stage_until_current`（method）— 源码第 173 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:173`

### `test_context_view_without_stage_keeps_latest_nudge`（method）— 源码第 180 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:180`

### `test_context_view_without_user_or_summary`（method）— 源码第 187 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:187`

### `test_checkpoint_overlays_fields`（method）— 源码第 191 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:191`

### `test_checkpoint_keeps_record_when_nothing_given`（method）— 源码第 199 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:199`

### `test_checkpoint_none_summary_kept`（method）— 源码第 203 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:203`

### `test_checkpoint_copies_input_list`（method）— 源码第 208 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:208`

### `test_attach_protocol_without_protocol`（method）— 源码第 214 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:214`

### `test_attach_protocol_appends_to_first_system`（method）— 源码第 218 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:218`

### `test_attach_protocol_without_system`（method）— 源码第 225 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:225`

### `test_below_threshold`（method）— 源码第 231 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:231`

### `test_above_threshold`（method）— 源码第 235 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:235`

### `test_missing_content`（method）— 源码第 238 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:238`

### `test_plain_text`（method）— 源码第 244 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:244`

### `test_multiline_with_language`（method）— 源码第 247 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:247`

### `test_multiline_without_closing_fence`（method）— 源码第 251 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:251`

### `test_single_line_with_content`（method）— 源码第 255 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:255`

### `test_single_line_language_only`（method）— 源码第 258 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:258`

### `test_single_line_empty_body`（method）— 源码第 261 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:261`

### `test_trims_surrounding_prose`（method）— 源码第 266 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:266`

### `test_no_braces`（method）— 源码第 269 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:269`

### `test_reversed_braces_kept`（method）— 源码第 272 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:272`

### `test_single_brace_kept`（method）— 源码第 275 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:275`

### `test_structured_reply`（method）— 源码第 280 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:280`

### `test_structured_tuple_list_and_bad_list`（method）— 源码第 291 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:291`

### `test_structured_none_values`（method）— 源码第 297 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:297`

### `test_unstructured_falls_back_to_content`（method）— 源码第 302 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:302`

### `test_obj_not_dict`（method）— 源码第 308 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:308`

### `test_textify_non_str`（method）— 源码第 311 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:311`

### `test_questions_shape`（method）— 源码第 314 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:314`

### `test_questions_only_structured`（method）— 源码第 334 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:334`

### `test_questions_bad_container`（method）— 源码第 339 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:339`

### `test_by_model_passthrough`（method）— 源码第 345 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:345`

### `test_no_turns_returns_base`（method）— 源码第 349 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:349`

### `test_fallback_compresses_turns`（method）— 源码第 353 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:353`

### `test_base_merged_then_truncated`（method）— 源码第 367 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:367`

### `_base`（method）— 源码第 381 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:381`

### `test_no_latest_keeps_messages`（method）— 源码第 384 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:384`

### `test_appended_message_is_kept`（method）— 源码第 389 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:389`

### `test_own_checkpoint_message_not_duplicated`（method）— 源码第 397 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:397`

### `test_tail_dropped_by_rebuild_is_restored`（method）— 源码第 404 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:404`

### `test_shorter_latest_keeps_messages`（method）— 源码第 411 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_react_pure.py:411`
