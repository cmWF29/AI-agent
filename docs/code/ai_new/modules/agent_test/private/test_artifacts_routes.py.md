---
source: ai_new/modules/agent_test/private/test_artifacts_routes.py
hash: 8f911d7b75dbcc817c8178cd53e6f44693a1c500fb3157d0abfb21afb0b36d39
symbols:
- __init__
- register
- call
- __init__
- register_demand
- make_ctx
- test_setup_registers_routes_and_demands
- test_cfg_helpers
- test_as_handler_injects_tpl
- test_explicit_project
- test_project_layer_ignores_ticket_record
- test_ticket_record_supplies_project
- test_missing_project_returns_404
- test_missing_project_without_template
- _no_tpl
- test_purge_project_and_ticket_entries
- test_purge_empty_project_paths_and_ticket_fallback
- test_project_purge_without_project_path
- test_base_failure_passthrough
- test_screen_skips_hidden_string_rows
- test_bad_doc_kind_rejected
- test_bad_source_rejected
- test_save_root_workspace_mirror
- test_ticket_layer_text_with_index_merge
- test_ticket_without_record_rejects_project
- test_base64_content
- test_project_layer_missing_scope
- test_ticket_layer_missing_ticket
- test_path_escape_rejected
- test_empty_path_rejected
- test_default_index_path_without_config
generated: gen_docs.py v1
updated_at: '2026-11-26T10:00:59'
---

# test_artifacts_routes.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

交付件路由单测：装配、分层归属解析、写入路径与索引合并。

## 符号

### `__init__`（method）— 源码第 21 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_artifacts_routes.py:21`

### `register`（method）— 源码第 32 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_artifacts_routes.py:32`

### `call`（method）— 源码第 35 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_artifacts_routes.py:35`

### `__init__`（method）— 源码第 74 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_artifacts_routes.py:74`

### `register_demand`（method）— 源码第 77 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_artifacts_routes.py:77`

### `make_ctx`（function）— 源码第 81 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_artifacts_routes.py:81`

### `test_setup_registers_routes_and_demands`（method）— 源码第 87 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_artifacts_routes.py:87`

### `test_cfg_helpers`（method）— 源码第 99 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_artifacts_routes.py:99`

### `test_as_handler_injects_tpl`（method）— 源码第 105 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_artifacts_routes.py:105`

### `test_explicit_project`（method）— 源码第 123 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_artifacts_routes.py:123`

### `test_project_layer_ignores_ticket_record`（method）— 源码第 128 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_artifacts_routes.py:128`

### `test_ticket_record_supplies_project`（method）— 源码第 134 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_artifacts_routes.py:134`

### `test_missing_project_returns_404`（method）— 源码第 140 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_artifacts_routes.py:140`

### `test_missing_project_without_template`（method）— 源码第 147 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_artifacts_routes.py:147`

### `_no_tpl`（function）— 源码第 154 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_artifacts_routes.py:154`

### `test_purge_project_and_ticket_entries`（method）— 源码第 163 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_artifacts_routes.py:163`

### `test_purge_empty_project_paths_and_ticket_fallback`（method）— 源码第 176 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_artifacts_routes.py:176`

### `test_project_purge_without_project_path`（method）— 源码第 190 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_artifacts_routes.py:190`

### `test_base_failure_passthrough`（method）— 源码第 203 行
- 职责: base 解析失败必须原样返回，不能拿空 base 继续算相对路径。
- 位置: `ai_new/modules/agent_test/private/test_artifacts_routes.py:203`

### `test_screen_skips_hidden_string_rows`（method）— 源码第 212 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_artifacts_routes.py:212`

### `test_bad_doc_kind_rejected`（method）— 源码第 216 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_artifacts_routes.py:216`

### `test_bad_source_rejected`（method）— 源码第 221 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_artifacts_routes.py:221`

### `test_save_root_workspace_mirror`（method）— 源码第 226 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_artifacts_routes.py:226`

### `test_ticket_layer_text_with_index_merge`（method）— 源码第 242 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_artifacts_routes.py:242`

### `test_ticket_without_record_rejects_project`（method）— 源码第 255 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_artifacts_routes.py:255`

### `test_base64_content`（method）— 源码第 261 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_artifacts_routes.py:261`

### `test_project_layer_missing_scope`（method）— 源码第 269 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_artifacts_routes.py:269`

### `test_ticket_layer_missing_ticket`（method）— 源码第 275 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_artifacts_routes.py:275`

### `test_path_escape_rejected`（method）— 源码第 281 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_artifacts_routes.py:281`

### `test_empty_path_rejected`（method）— 源码第 287 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_artifacts_routes.py:287`

### `test_default_index_path_without_config`（method）— 源码第 291 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_artifacts_routes.py:291`
