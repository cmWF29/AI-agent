---
source: ai_new/modules/agent_test/private/test_demand_engine.py
hash: 604fc4e763e7c43530d701a40ecbbffd2bfdf7e9b641bb4b67ac9b14a16d7fd0
symbols:
- __init__
- call
- acall
- notify
- __init__
- own
- list_dir
- json_read
- json_write
- yaml_read
- yaml_write
- stat_size
- stat_mtime
- __init__
- _demand
- test_async_when_foreach_append_send_and_nested
- test_async_append_without_name_and_bad_effect_with_as
- test_async_non_object_statement_records
- test_call_gets_payload_from_event
- test_rejected_operators_raise
- test_when_runs_block_only_when_truthy
- test_foreach_runs_body_for_each_item
- test_unknown_control_statement_stops_sequence
- test_failure_is_recorded_not_raised_and_stops_sequence
- test_append_collects_explicit_results
- test_optional_failure_is_recorded_and_allows_cleanup
- test_sync_non_object_and_bad_effect_with_as
- test_append_without_name_is_recorded
- test_effect_kind_list_shapes_and_non_object
- test_business_failure_stops_before_later_write
- test_runtime_apply_runs_after_business_failure_to_persist_audit
- test_runtime_apply_rejects_uncontracted_effects
- test_runtime_apply_requires_declared_modules
- test_routes_of_lists_sequential_calls
- test_dispatch_only_runs_matching_demands
- test_on_accepts_single_string
- test_items_do_not_carry_a_demand_level_guard
- test_disable_takes_effect_immediately
- test_items_expose_routes_for_static_reading
- test_view_index_ships_forms_of_keyless_pages
- test_manifest_counts_steps_views_callable_and_drift
- test_view_spec_and_missing_view
- test_console_menus_group_order_and_short_name
- test_screens_builds_pages_routes_controls_and_overlays
- test_callable_run_error_paths
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:23'
---

# test_demand_engine.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

需求语言与需求引擎：语法、求值、守卫、循环、插拔。

## 符号

### `__init__`（method）— 源码第 19 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine.py:19`

### `call`（method）— 源码第 24 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine.py:24`

### `acall`（method）— 源码第 32 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine.py:32`

### `notify`（method）— 源码第 35 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine.py:35`

### `__init__`（method）— 源码第 43 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine.py:43`

### `own`（method）— 源码第 46 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine.py:46`

### `list_dir`（method）— 源码第 49 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine.py:49`

### `json_read`（method）— 源码第 52 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine.py:52`

### `json_write`（method）— 源码第 56 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine.py:56`

### `yaml_read`（method）— 源码第 60 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine.py:60`

### `yaml_write`（method）— 源码第 63 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine.py:63`

### `stat_size`（method）— 源码第 66 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine.py:66`

### `stat_mtime`（method）— 源码第 69 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine.py:69`

### `__init__`（method）— 源码第 80 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine.py:80`

### `_demand`（function）— 源码第 85 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine.py:85`

### `test_async_when_foreach_append_send_and_nested`（method）— 源码第 92 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine.py:92`

### `test_async_append_without_name_and_bad_effect_with_as`（method）— 源码第 117 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine.py:117`

### `test_async_non_object_statement_records`（method）— 源码第 122 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine.py:122`

### `test_call_gets_payload_from_event`（method）— 源码第 131 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine.py:131`

### `test_rejected_operators_raise`（method）— 源码第 138 行
- 职责: 判断/逻辑/集合/度量运算符已下沉模块纯函数，需求表达式求值必须拒绝。
- 位置: `ai_new/modules/agent_test/private/test_demand_engine.py:138`

### `test_when_runs_block_only_when_truthy`（method）— 源码第 144 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine.py:144`

### `test_foreach_runs_body_for_each_item`（method）— 源码第 155 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine.py:155`

### `test_unknown_control_statement_stops_sequence`（method）— 源码第 163 行
- 职责: 未授权控制流（until）仍在语法外：记失败并终止后续语句。
- 位置: `ai_new/modules/agent_test/private/test_demand_engine.py:163`

### `test_failure_is_recorded_not_raised_and_stops_sequence`（method）— 源码第 173 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine.py:173`

### `test_append_collects_explicit_results`（method）— 源码第 181 行
- 职责: foreach 里的 append 显式收集每轮结果，不靠模块内存聚合。
- 位置: `ai_new/modules/agent_test/private/test_demand_engine.py:181`

### `test_optional_failure_is_recorded_and_allows_cleanup`（method）— 源码第 192 行
- 职责: optional 步骤失败只记录并留给 as，后续收尾步照常执行。
- 位置: `ai_new/modules/agent_test/private/test_demand_engine.py:192`

### `test_sync_non_object_and_bad_effect_with_as`（method）— 源码第 203 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine.py:203`

### `test_append_without_name_is_recorded`（method）— 源码第 214 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine.py:214`

### `test_effect_kind_list_shapes_and_non_object`（method）— 源码第 219 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine.py:219`

### `test_business_failure_stops_before_later_write`（method）— 源码第 227 行
- 职责: 能力返回 ok:false 是业务拒绝，后续写步骤绝不能继续执行。
- 位置: `ai_new/modules/agent_test/private/test_demand_engine.py:227`

### `test_runtime_apply_runs_after_business_failure_to_persist_audit`（method）— 源码第 239 行
- 职责: 失败能力携带的审计 effects 必须由 runtime.apply 落盘，之后不再跑正常步骤。
- 位置: `ai_new/modules/agent_test/private/test_demand_engine.py:239`

### `test_runtime_apply_rejects_uncontracted_effects`（method）— 源码第 256 行
- 职责: 需求没声明的模块/嵌套需求，runtime.apply 必须拒绝且不落盘。
- 位置: `ai_new/modules/agent_test/private/test_demand_engine.py:256`

### `test_runtime_apply_requires_declared_modules`（method）— 源码第 277 行
- 职责: require 声明了必须落盘的模块：一个都没产生就拒绝，防止级联悄悄漏掉。
- 位置: `ai_new/modules/agent_test/private/test_demand_engine.py:277`

### `test_routes_of_lists_sequential_calls`（method）— 源码第 289 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine.py:289`

### `test_dispatch_only_runs_matching_demands`（method）— 源码第 295 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine.py:295`

### `test_on_accepts_single_string`（method）— 源码第 301 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine.py:301`

### `test_items_do_not_carry_a_demand_level_guard`（method）— 源码第 307 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine.py:307`

### `test_disable_takes_effect_immediately`（method）— 源码第 312 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine.py:312`

### `test_items_expose_routes_for_static_reading`（method）— 源码第 320 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine.py:320`

### `test_view_index_ships_forms_of_keyless_pages`（method）— 源码第 325 行
- 职责: 表单是跨页能力：没有 key 的表单页也必须随目录下发，否则弹窗拿不到规格。
- 位置: `ai_new/modules/agent_test/private/test_demand_engine.py:325`

### `test_manifest_counts_steps_views_callable_and_drift`（method）— 源码第 337 行
- 职责: 清单要把视图/可调/步骤数、非结构语句与 expect 漂移都摊平。
- 位置: `ai_new/modules/agent_test/private/test_demand_engine.py:337`

### `test_view_spec_and_missing_view`（method）— 源码第 361 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine.py:361`

### `test_console_menus_group_order_and_short_name`（method）— 源码第 369 行
- 职责: 菜单从视图声明汇总，不另存一份；组序/短名/底栏序都必须保留。
- 位置: `ai_new/modules/agent_test/private/test_demand_engine.py:369`

### `test_screens_builds_pages_routes_controls_and_overlays`（method）— 源码第 389 行
- 职责: 页面地图/控件清单从视图自动推导：跳页、弹窗、父级返回都要有边。
- 位置: `ai_new/modules/agent_test/private/test_demand_engine.py:389`

### `test_callable_run_error_paths`（method）— 源码第 414 行
- 职责: 按名调用：不存在/未可调/已下线/无调用都要明确 code，不吞成 None。
- 位置: `ai_new/modules/agent_test/private/test_demand_engine.py:414`
