---
source: ai_new/modules/agent_test/private/test_demand_engine_edges.py
hash: 4ea78f6fe09e3e30e02d139c84b877cd7565963ae9b9d2fd6f5cf6d9dc6c2a43
symbols:
- __init__
- __init__
- call
- acall
- notify
- __init__
- json_encode
- __init__
- now
- __init__
- stream_clear
- stream_put
- __init__
- own
- _real
- list_dir
- stat_size
- stat_mtime
- yaml_read
- yaml_write
- __init__
- rec
- docs
- test_store_base_root_real_and_fail
- test_slug_and_canon
- test_as_hooks
- test_signature_cache_reload_and_junk
- test_signature_without_storage_returns_none
- test_parse_cache_clear_when_huge
- test_store_base_and_signature_junk_names
- setUp
- test_items
- test_view_index_forms_and_slim
- test_view_spec_and_missing
- test_manifest
- test_manifest_non_structured_steps_and_tags
- test_console
- test_console_skips_non_dict_and_blank
- test_screens_map
- test_screens_duplicate_and_parents
- test_inventory_and_chrome
- test_toggle_existing_and_missing
- _ctx
- test_no_touch_no_hits
- test_hits_publish_and_dedupe
- test_publish_no_runtime_and_failures
- test_badge_ring_trims
- setUp
- test_callable_shapes
- test_callable_not_callable_and_missing
- test_callable_bad_step_reports_failure_and_notifies
- test_callable_route_exception_is_recorded
- test_send_only_counts_as_no_call
- test_run_callable_exception_closure
- test_span_failures_degrade
- test_dispatch
- test_dispatch_skip_and_failure
- test_dispatch_degraded_and_digest_fallback
- test_dispatch_ignores_other_hooks
- test_async_callable_and_dispatch
- test_async_not_callable_missing
- test_async_skip_and_settle_error
- test_async_dispatch_span_error
- test_eval_expr_shapes
- test_get_paths
- test_routes_of
- test_run_required_and_recovery
- test_run_exceptions_and_unknown
- test_mark_status
- test_run_one_nested_and_as
- test_arun_failure_and_recovery
- test_arun_nested_and_as
- test_view_index_without_view_and_without_forms
- test_view_labels_heading_crumb_key_and_duplicate_edges
- test_notify_codec_and_stream_errors_force_new_seq
- test_trace_close_failure_is_swallowed
- test_dispatch_wrapper_marks_span_error
- test_lang_async_send_with_and_unknown
generated: gen_docs.py v1
updated_at: '2026-11-26T01:06:29'
---

# test_demand_engine_edges.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

需求引擎/需求语言边界：装载缓存、视图地图、幂等派发、失败收口。

## 符号

### `__init__`（method）— 源码第 14 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:14`

### `__init__`（method）— 源码第 21 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:21`

### `call`（method）— 源码第 25 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:25`

### `acall`（method）— 源码第 42 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:42`

### `notify`（method）— 源码第 48 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:48`

### `__init__`（method）— 源码第 57 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:57`

### `json_encode`（method）— 源码第 60 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:60`

### `__init__`（method）— 源码第 67 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:67`

### `now`（method）— 源码第 70 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:70`

### `__init__`（method）— 源码第 75 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:75`

### `stream_clear`（method）— 源码第 79 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:79`

### `stream_put`（method）— 源码第 83 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:83`

### `__init__`（method）— 源码第 90 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:90`

### `own`（method）— 源码第 98 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:98`

### `_real`（method）— 源码第 103 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:103`

### `list_dir`（method）— 源码第 108 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:108`

### `stat_size`（method）— 源码第 114 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:114`

### `stat_mtime`（method）— 源码第 117 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:117`

### `yaml_read`（method）— 源码第 120 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:120`

### `yaml_write`（method）— 源码第 123 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:123`

### `__init__`（method）— 源码第 131 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:131`

### `rec`（function）— 源码第 140 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:140`

### `docs`（function）— 源码第 146 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:146`

### `test_store_base_root_real_and_fail`（method）— 源码第 151 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:151`

### `test_slug_and_canon`（method）— 源码第 167 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:167`

### `test_as_hooks`（method）— 源码第 175 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:175`

### `test_signature_cache_reload_and_junk`（method）— 源码第 182 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:182`

### `test_signature_without_storage_returns_none`（method）— 源码第 192 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:192`

### `test_parse_cache_clear_when_huge`（method）— 源码第 196 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:196`

### `test_store_base_and_signature_junk_names`（method）— 源码第 205 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:205`

### `setUp`（method）— 源码第 213 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:213`

### `test_items`（method）— 源码第 251 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:251`

### `test_view_index_forms_and_slim`（method）— 源码第 257 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:257`

### `test_view_spec_and_missing`（method）— 源码第 268 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:268`

### `test_manifest`（method）— 源码第 275 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:275`

### `test_manifest_non_structured_steps_and_tags`（method）— 源码第 291 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:291`

### `test_console`（method）— 源码第 299 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:299`

### `test_console_skips_non_dict_and_blank`（method）— 源码第 309 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:309`

### `test_screens_map`（method）— 源码第 319 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:319`

### `test_screens_duplicate_and_parents`（method）— 源码第 336 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:336`

### `test_inventory_and_chrome`（method）— 源码第 342 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:342`

### `test_toggle_existing_and_missing`（method）— 源码第 350 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:350`

### `_ctx`（method）— 源码第 362 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:362`

### `test_no_touch_no_hits`（method）— 源码第 371 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:371`

### `test_hits_publish_and_dedupe`（method）— 源码第 384 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:384`

### `test_publish_no_runtime_and_failures`（method）— 源码第 398 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:398`

### `test_badge_ring_trims`（method）— 源码第 414 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:414`

### `setUp`（method）— 源码第 426 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:426`

### `test_callable_shapes`（method）— 源码第 452 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:452`

### `test_callable_not_callable_and_missing`（method）— 源码第 460 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:460`

### `test_callable_bad_step_reports_failure_and_notifies`（method）— 源码第 468 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:468`

### `test_callable_route_exception_is_recorded`（method）— 源码第 475 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:475`

### `test_send_only_counts_as_no_call`（method）— 源码第 482 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:482`

### `test_run_callable_exception_closure`（method）— 源码第 487 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:487`

### `test_span_failures_degrade`（method）— 源码第 496 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:496`

### `test_dispatch`（method）— 源码第 502 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:502`

### `test_dispatch_skip_and_failure`（method）— 源码第 507 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:507`

### `test_dispatch_degraded_and_digest_fallback`（method）— 源码第 519 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:519`

### `test_dispatch_ignores_other_hooks`（method）— 源码第 525 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:525`

### `test_async_callable_and_dispatch`（method）— 源码第 529 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:529`

### `test_async_not_callable_missing`（method）— 源码第 542 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:542`

### `test_async_skip_and_settle_error`（method）— 源码第 550 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:550`

### `test_async_dispatch_span_error`（method）— 源码第 562 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:562`

### `test_eval_expr_shapes`（method）— 源码第 576 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:576`

### `test_get_paths`（method）— 源码第 586 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:586`

### `test_routes_of`（method）— 源码第 593 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:593`

### `test_run_required_and_recovery`（method）— 源码第 597 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:597`

### `test_run_exceptions_and_unknown`（method）— 源码第 626 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:626`

### `test_mark_status`（method）— 源码第 641 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:641`

### `test_run_one_nested_and_as`（method）— 源码第 650 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:650`

### `test_arun_failure_and_recovery`（method）— 源码第 680 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:680`

### `test_arun_nested_and_as`（method）— 源码第 702 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:702`

### `test_view_index_without_view_and_without_forms`（method）— 源码第 728 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:728`

### `test_view_labels_heading_crumb_key_and_duplicate_edges`（method）— 源码第 733 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:733`

### `test_notify_codec_and_stream_errors_force_new_seq`（method）— 源码第 755 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:755`

### `test_trace_close_failure_is_swallowed`（method）— 源码第 774 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:774`

### `test_dispatch_wrapper_marks_span_error`（method）— 源码第 782 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:782`

### `test_lang_async_send_with_and_unknown`（method）— 源码第 793 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_engine_edges.py:793`
