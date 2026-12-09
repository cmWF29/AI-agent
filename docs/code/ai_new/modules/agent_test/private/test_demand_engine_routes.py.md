---
source: ai_new/modules/agent_test/private/test_demand_engine_routes.py
hash: 2e93f55809b6b4b62140db6287ab7435969b7675cbfa2c71b83211a1c0e4edf2
symbols:
- __init__
- __init__
- arun_callable
- view_index
- view_spec
- console
- screens
- inventory
- items
- manifest
- chrome
- __init__
- own
- list_dir
- stat_size
- stat_mtime
- json_read
- json_write
- yaml_read
- yaml_write
- repo_text
- __init__
- run
- test_run_accepts_valid_payload_and_defaults_input
- test_run_rejects_blank_id
- test_run_rejects_non_object_input
- test_batch_returns_each_item_and_isolates_failure
- test_batch_rejects_non_list_and_tolerates_empty
- test_batch_tolerates_non_dict_call_items
- test_dig_handles_dict_list_and_scalars
- test_value_reads_route_data_cache_and_bare_sources
- test_fill_handles_braces_bare_paths_containers_and_literals
- test_refs_collects_dependencies_from_every_shape
- test_unwrap_handles_nested_and_plain_shapes
- test_index_and_spec_routes_delegate
- test_resolve_known_view_runs_dependencies_in_layers
- test_resolve_falls_back_to_default_for_unknown_view
- test_resolve_raises_when_no_view_can_be_resolved
- test_resolve_returns_empty_state_for_missing_required_params
- test_resolve_rejects_non_object_params
- test_resolve_only_filter_keeps_requested_sources
- test_resolve_wraps_shell_and_views_when_requested
- test_resolve_breaks_dependency_cycle_by_declaration_order
- test_resolve_raises_data_fail_with_source_name
- test_resolve_unknown_view_without_any_default_uses_first
- test_flatten_filters_invalid_groups_and_docs
- test_path_nodes_splits_dirs_and_files
- test_find_doc_matches_source_or_doc_path
- test_code_docs_route_returns_root_and_group
- test_code_docs_read_returns_text_or_error
- test_click_machine_counts_edges_from_transitions
- test_noop_returns_none
- test_dispatch_delegates_to_engine
- test_setup_registers_every_demand_engine_route
generated: gen_docs.py v1
updated_at: '2026-11-25T13:07:48'
---

# test_demand_engine_routes.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

需求引擎路由层：整页取数、批处理、视图回退、代码文档索引。

## 符号

### `__init__`（method）— 源码第 18 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_routes.py:18`

### `__init__`（method）— 源码第 25 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_routes.py:25`

### `arun_callable`（method）— 源码第 29 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_routes.py:29`

### `view_index`（method）— 源码第 38 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_routes.py:38`

### `view_spec`（method）— 源码第 42 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_routes.py:42`

### `console`（method）— 源码第 46 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_routes.py:46`

### `screens`（method）— 源码第 49 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_routes.py:49`

### `inventory`（method）— 源码第 52 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_routes.py:52`

### `items`（method）— 源码第 55 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_routes.py:55`

### `manifest`（method）— 源码第 58 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_routes.py:58`

### `chrome`（method）— 源码第 61 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_routes.py:61`

### `__init__`（method）— 源码第 66 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_routes.py:66`

### `own`（method）— 源码第 70 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_routes.py:70`

### `list_dir`（method）— 源码第 73 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_routes.py:73`

### `stat_size`（method）— 源码第 76 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_routes.py:76`

### `stat_mtime`（method）— 源码第 79 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_routes.py:79`

### `json_read`（method）— 源码第 82 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_routes.py:82`

### `json_write`（method）— 源码第 85 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_routes.py:85`

### `yaml_read`（method）— 源码第 88 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_routes.py:88`

### `yaml_write`（method）— 源码第 91 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_routes.py:91`

### `repo_text`（method）— 源码第 94 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_routes.py:94`

### `__init__`（method）— 源码第 101 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_routes.py:101`

### `run`（function）— 源码第 106 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_routes.py:106`

### `test_run_accepts_valid_payload_and_defaults_input`（method）— 源码第 111 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_routes.py:111`

### `test_run_rejects_blank_id`（method）— 源码第 117 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_routes.py:117`

### `test_run_rejects_non_object_input`（method）— 源码第 124 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_routes.py:124`

### `test_batch_returns_each_item_and_isolates_failure`（method）— 源码第 131 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_routes.py:131`

### `test_batch_rejects_non_list_and_tolerates_empty`（method）— 源码第 143 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_routes.py:143`

### `test_batch_tolerates_non_dict_call_items`（method）— 源码第 149 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_routes.py:149`

### `test_dig_handles_dict_list_and_scalars`（method）— 源码第 156 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_routes.py:156`

### `test_value_reads_route_data_cache_and_bare_sources`（method）— 源码第 165 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_routes.py:165`

### `test_fill_handles_braces_bare_paths_containers_and_literals`（method）— 源码第 177 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_routes.py:177`

### `test_refs_collects_dependencies_from_every_shape`（method）— 源码第 190 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_routes.py:190`

### `test_unwrap_handles_nested_and_plain_shapes`（method）— 源码第 200 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_routes.py:200`

### `test_index_and_spec_routes_delegate`（method）— 源码第 208 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_routes.py:208`

### `test_resolve_known_view_runs_dependencies_in_layers`（method）— 源码第 216 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_routes.py:216`

### `test_resolve_falls_back_to_default_for_unknown_view`（method）— 源码第 230 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_routes.py:230`

### `test_resolve_raises_when_no_view_can_be_resolved`（method）— 源码第 238 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_routes.py:238`

### `test_resolve_returns_empty_state_for_missing_required_params`（method）— 源码第 245 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_routes.py:245`

### `test_resolve_rejects_non_object_params`（method）— 源码第 252 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_routes.py:252`

### `test_resolve_only_filter_keeps_requested_sources`（method）— 源码第 257 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_routes.py:257`

### `test_resolve_wraps_shell_and_views_when_requested`（method）— 源码第 267 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_routes.py:267`

### `test_resolve_breaks_dependency_cycle_by_declaration_order`（method）— 源码第 275 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_routes.py:275`

### `test_resolve_raises_data_fail_with_source_name`（method）— 源码第 285 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_routes.py:285`

### `test_resolve_unknown_view_without_any_default_uses_first`（method）— 源码第 295 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_routes.py:295`

### `test_flatten_filters_invalid_groups_and_docs`（method）— 源码第 310 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_routes.py:310`

### `test_path_nodes_splits_dirs_and_files`（method）— 源码第 316 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_routes.py:316`

### `test_find_doc_matches_source_or_doc_path`（method）— 源码第 326 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_routes.py:326`

### `test_code_docs_route_returns_root_and_group`（method）— 源码第 330 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_routes.py:330`

### `test_code_docs_read_returns_text_or_error`（method）— 源码第 339 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_routes.py:339`

### `test_click_machine_counts_edges_from_transitions`（method）— 源码第 348 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_routes.py:348`

### `test_noop_returns_none`（method）— 源码第 354 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_routes.py:354`

### `test_dispatch_delegates_to_engine`（method）— 源码第 359 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_routes.py:359`

### `test_setup_registers_every_demand_engine_route`（method）— 源码第 373 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_routes.py:373`
