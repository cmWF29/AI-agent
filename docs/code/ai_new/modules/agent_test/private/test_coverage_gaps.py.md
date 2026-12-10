---
source: ai_new/modules/agent_test/private/test_coverage_gaps.py
hash: 5cfbeff41e55454ea1357757700aeede559775e7049079985b741577e969bead
symbols:
- test_none_and_bool_are_not_numbers
- test_empty_forms
- test_id_fallback_when_file_missing
- test_explicit_file_wins
- test_empty_message_rejected
- __init__
- exists
- read_text
- __init__
- own
- __init__
- yaml_decode
- __init__
- test_read_failure_falls_back_to_empty
- test_empty_table_not_cached_when_modules_loaded
- test_table_cached_when_found
- test_business_route_rejected
- test_view_route_allowed
- __init__
- __call__
- _transport
- test_unexpected_exception_closes_and_raises
- test_open_failure_maps_to_502
- test_resp_lock_contention_retries_until_timeout
- test_roundtrip
- test_invalid_workers_exit_2
- test_workers_land_on_ctx
- test_await_serve_without_runtime
- __init__
- claim_hooks
- ack_hooks
- nack_hooks
- pending_hooks
- clear_hooks
- dispatch
- test_failed_dispatch_is_nacked
- __init__
- yaml_decode
- json_encode
- yaml_encode
- _server_ctx
- test_is_loopback
- test_biz_status
- test_non_loopback_without_auth_refused
- test_full_slots_503_and_sendall_failure_swallowed
- setUp
- test_scalar_body_rejected_as_bad_body
- test_yaml_encode_failure_falls_back
- test_sse_skips_unencodable_item
- _rt
- test_explicit_positive_wins
- test_invalid_falls_back
- test_workers_summary_shape
- test_missing_config_uses_default
- _rt
- test_settle_effect_routes_to_store
- test_submit_failure_clears_slot
- test_rejections
- test_ok_keeps_wildcard
- test_orphan_tmp_skips_stat_errors
- test_orphan_tmp_filters_by_age
- test_remove_files_partial_success
- _ctx
- test_walk_skips_oserror_and_empty
- test_walk_text_skips_oserror_and_empty
- test_guard_pattern_rejection_becomes_400
- read
- write
- drain
- close
- __init__
- kill
- wait
- test_feed_task_still_running_is_cancelled
generated: gen_docs.py v1
updated_at: '2026-12-10T19:46:44'
---

# test_coverage_gaps.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

覆盖率收口：把 CI 覆盖率门禁点名的未覆盖行/分支就地补成用例。

## 符号

### `test_none_and_bool_are_not_numbers`（method）— 源码第 52 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:52`

### `test_empty_forms`（method）— 源码第 63 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:63`

### `test_id_fallback_when_file_missing`（method）— 源码第 78 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:78`

### `test_explicit_file_wins`（method）— 源码第 83 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:83`

### `test_empty_message_rejected`（method）— 源码第 95 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:95`

### `__init__`（method）— 源码第 106 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:106`

### `exists`（method）— 源码第 109 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:109`

### `read_text`（method）— 源码第 112 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:112`

### `__init__`（method）— 源码第 117 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:117`

### `own`（method）— 源码第 121 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:121`

### `__init__`（method）— 源码第 128 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:128`

### `yaml_decode`（method）— 源码第 131 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:131`

### `__init__`（method）— 源码第 136 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:136`

### `test_read_failure_falls_back_to_empty`（method）— 源码第 147 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:147`

### `test_empty_table_not_cached_when_modules_loaded`（method）— 源码第 152 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:152`

### `test_table_cached_when_found`（method）— 源码第 159 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:159`

### `test_business_route_rejected`（method）— 源码第 171 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:171`

### `test_view_route_allowed`（method）— 源码第 180 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:180`

### `__init__`（method）— 源码第 193 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:193`

### `__call__`（method）— 源码第 197 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:197`

### `_transport`（method）— 源码第 217 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:217`

### `test_unexpected_exception_closes_and_raises`（method）— 源码第 221 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:221`

### `test_open_failure_maps_to_502`（method）— 源码第 231 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:231`

### `test_resp_lock_contention_retries_until_timeout`（method）— 源码第 240 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:240`

### `test_roundtrip`（method）— 源码第 259 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:259`

### `test_invalid_workers_exit_2`（method）— 源码第 274 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:274`

### `test_workers_land_on_ctx`（method）— 源码第 280 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:280`

### `test_await_serve_without_runtime`（method）— 源码第 289 行
- 职责: runtime 缺失仍要收尾 HTTP 服务，不能因为拿不到 runtime 就不 shutdown。
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:289`

### `__init__`（method）— 源码第 305 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:305`

### `claim_hooks`（method）— 源码第 310 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:310`

### `ack_hooks`（method）— 源码第 315 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:315`

### `nack_hooks`（method）— 源码第 318 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:318`

### `pending_hooks`（method）— 源码第 322 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:322`

### `clear_hooks`（method）— 源码第 325 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:325`

### `dispatch`（method）— 源码第 330 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:330`

### `test_failed_dispatch_is_nacked`（method）— 源码第 339 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:339`

### `__init__`（method）— 源码第 357 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:357`

### `yaml_decode`（method）— 源码第 361 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:361`

### `json_encode`（method）— 源码第 365 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:365`

### `yaml_encode`（method）— 源码第 370 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:370`

### `_server_ctx`（function）— 源码第 379 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:379`

### `test_is_loopback`（method）— 源码第 389 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:389`

### `test_biz_status`（method）— 源码第 396 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:396`

### `test_non_loopback_without_auth_refused`（method）— 源码第 412 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:412`

### `test_full_slots_503_and_sendall_failure_swallowed`（method）— 源码第 422 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:422`

### `setUp`（method）— 源码第 436 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:436`

### `test_scalar_body_rejected_as_bad_body`（method）— 源码第 440 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:440`

### `test_yaml_encode_failure_falls_back`（method）— 源码第 451 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:451`

### `test_sse_skips_unencodable_item`（method）— 源码第 459 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:459`

### `_rt`（method）— 源码第 478 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:478`

### `test_explicit_positive_wins`（method）— 源码第 483 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:483`

### `test_invalid_falls_back`（method）— 源码第 486 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:486`

### `test_workers_summary_shape`（method）— 源码第 490 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:490`

### `test_missing_config_uses_default`（method）— 源码第 496 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:496`

### `_rt`（method）— 源码第 505 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:505`

### `test_settle_effect_routes_to_store`（method）— 源码第 517 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:517`

### `test_submit_failure_clears_slot`（method）— 源码第 524 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:524`

### `test_rejections`（method）— 源码第 541 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:541`

### `test_ok_keeps_wildcard`（method）— 源码第 556 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:556`

### `test_orphan_tmp_skips_stat_errors`（method）— 源码第 565 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:565`

### `test_orphan_tmp_filters_by_age`（method）— 源码第 576 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:576`

### `test_remove_files_partial_success`（method）— 源码第 588 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:588`

### `_ctx`（method）— 源码第 604 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:604`

### `test_walk_skips_oserror_and_empty`（method）— 源码第 609 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:609`

### `test_walk_text_skips_oserror_and_empty`（method）— 源码第 623 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:623`

### `test_guard_pattern_rejection_becomes_400`（method）— 源码第 637 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:637`

### `read`（method）— 源码第 649 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:649`

### `write`（method）— 源码第 656 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:656`

### `drain`（method）— 源码第 659 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:659`

### `close`（method）— 源码第 662 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:662`

### `__init__`（method）— 源码第 667 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:667`

### `kill`（method）— 源码第 675 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:675`

### `wait`（method）— 源码第 678 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:678`

### `test_feed_task_still_running_is_cancelled`（method）— 源码第 690 行
- 职责: 子进程正常结束但 stdin 一直没喂完：喂入任务必须被 cancel 收掉。
- 位置: `ai_new/modules/agent_test/private/test_coverage_gaps.py:690`
