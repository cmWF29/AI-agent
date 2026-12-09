---
source: ai_new/modules/agent_test/private/test_api.py
hash: 972cc36810d1918f3c7673c9b4f2a22cfd5b48c90ebf0ea414c2e5cd0a77c366
symbols:
- __call__
- setUpClass
- tearDownClass
- _read_denied
- _exec_denied
- _ticket
- test_ticket_send_guards
- test_ticket_note_guards
- test_ticket_split_guards
- test_ticket_split_reads_global_limit_when_omitted
- test_project_create_empty_name_guard
- test_ticket_create_and_close_guards
- test_dotdot_traversal_rejected
- test_url_encoded_traversal_rejected
- test_double_encoded_traversal_rejected
- test_absolute_posix_path_rejected
- test_unc_path_rejected
- test_null_byte_rejected
- test_windows_reserved_names_rejected
- test_overlong_path_rejected
- test_module_traversal_rejected
- test_write_and_glob_guard_share_same_boundary
- _pip_install
- test_command_semicolon_rejected
- test_command_and_and_rejected
- test_command_pipe_rejected
- test_command_backtick_rejected
- test_command_dollar_paren_rejected
- test_command_newline_rejected
- test_legit_package_name_passes_validator
- test_broken_table_fails_closed
- setUpClass
- tearDownClass
- test_overview_response_within_size_budget
- test_overview_source_keys_are_whitelisted
- test_session_brief_drops_transcript_fields
- test_ticket_brief_drops_history_fields
- test_full_session_records_still_available_on_demand
- test_metric_sources_present
generated: gen_docs.py v1
updated_at: '2026-11-23T09:45:09'
---

# test_api.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

API 边界负向用例 + ops-overview 首屏瘦身回归。

## 符号

### `__call__`（method）— 源码第 32 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api.py:32`

### `setUpClass`（method）— 源码第 40 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api.py:40`

### `tearDownClass`（method）— 源码第 56 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api.py:56`

### `_read_denied`（method）— 源码第 65 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api.py:65`

### `_exec_denied`（method）— 源码第 71 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api.py:71`

### `_ticket`（method）— 源码第 78 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api.py:78`

### `test_ticket_send_guards`（method）— 源码第 82 行
- 职责: 缺单/空正文/非文本正文/未知目标都必须给出明确错误码。
- 位置: `ai_new/modules/agent_test/private/test_api.py:82`

### `test_ticket_note_guards`（method）— 源码第 88 行
- 职责: 备注走同一套守卫：缺单先 404；真实单据上空正文/非文本再 400。
- 位置: `ai_new/modules/agent_test/private/test_api.py:88`

### `test_ticket_split_guards`（method）— 源码第 101 行
- 职责: children 非列表/元素非对象/上限非整数/force 非布尔都必须 400。
- 位置: `ai_new/modules/agent_test/private/test_api.py:101`

### `test_ticket_split_reads_global_limit_when_omitted`（method）— 源码第 110 行
- 职责: 直调能力不传 max_children 时也要回读 config，不能绕过全局上限。
- 位置: `ai_new/modules/agent_test/private/test_api.py:110`

### `test_project_create_empty_name_guard`（method）— 源码第 124 行
- 职责: 空项目名必须在 store.id 之前拒绝，不能生成 item 这种假项目。
- 位置: `ai_new/modules/agent_test/private/test_api.py:124`

### `test_ticket_create_and_close_guards`（method）— 源码第 129 行
- 职责: 建单缺项目/结单缺单都必须结构化拒绝。
- 位置: `ai_new/modules/agent_test/private/test_api.py:129`

### `test_dotdot_traversal_rejected`（method）— 源码第 138 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api.py:138`

### `test_url_encoded_traversal_rejected`（method）— 源码第 142 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api.py:142`

### `test_double_encoded_traversal_rejected`（method）— 源码第 146 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api.py:146`

### `test_absolute_posix_path_rejected`（method）— 源码第 150 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api.py:150`

### `test_unc_path_rejected`（method）— 源码第 154 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api.py:154`

### `test_null_byte_rejected`（method）— 源码第 158 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api.py:158`

### `test_windows_reserved_names_rejected`（method）— 源码第 162 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api.py:162`

### `test_overlong_path_rejected`（method）— 源码第 167 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api.py:167`

### `test_module_traversal_rejected`（method）— 源码第 171 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api.py:171`

### `test_write_and_glob_guard_share_same_boundary`（method）— 源码第 176 行
- 职责: 写/glob 入口走同一道闸：穿越片段不许落到文件 IO。
- 位置: `ai_new/modules/agent_test/private/test_api.py:176`

### `_pip_install`（method）— 源码第 188 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api.py:188`

### `test_command_semicolon_rejected`（method）— 源码第 193 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api.py:193`

### `test_command_and_and_rejected`（method）— 源码第 198 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api.py:198`

### `test_command_pipe_rejected`（method）— 源码第 203 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api.py:203`

### `test_command_backtick_rejected`（method）— 源码第 208 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api.py:208`

### `test_command_dollar_paren_rejected`（method）— 源码第 213 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api.py:213`

### `test_command_newline_rejected`（method）— 源码第 218 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api.py:218`

### `test_legit_package_name_passes_validator`（method）— 源码第 223 行
- 职责: 对照：合法包名不被闸误伤（白名单不是一刀切拒绝）。
- 位置: `ai_new/modules/agent_test/private/test_api.py:223`

### `test_broken_table_fails_closed`（method）— 源码第 233 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api.py:233`

### `setUpClass`（method）— 源码第 260 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api.py:260`

### `tearDownClass`（method）— 源码第 279 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api.py:279`

### `test_overview_response_within_size_budget`（method）— 源码第 286 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api.py:286`

### `test_overview_source_keys_are_whitelisted`（method）— 源码第 291 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api.py:291`

### `test_session_brief_drops_transcript_fields`（method）— 源码第 296 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api.py:296`

### `test_ticket_brief_drops_history_fields`（method）— 源码第 302 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_api.py:302`

### `test_full_session_records_still_available_on_demand`（method）— 源码第 308 行
- 职责: 完整数据没被删：按会话清单按需接口仍能取回消息原文。
- 位置: `ai_new/modules/agent_test/private/test_api.py:308`

### `test_metric_sources_present`（method）— 源码第 316 行
- 职责: 统计条取数源都在概览回包里（gate_ops 核对的根不许缺）。
- 位置: `ai_new/modules/agent_test/private/test_api.py:316`
