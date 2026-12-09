---
source: ai_new/modules/agent_test/private/test_tickets_routes.py
hash: 48cdf1da7741587ae43e089ad807647b580914bfff54446e435fbe46779d3b0d
symbols:
- __init__
- __init__
- call
- dispatch
- stop
- __init__
- run_callable
- __init__
- register_demand
- __init__
- register
- call
- ticket
- setUp
- test_lookup_ambiguous_owner_and_missing
- test_project_state_blank_and_values
- setUp
- test_send_error_paths_and_success
- test_note_write_errors_and_success
- test_setup_registers_routes_tools_and_handler
- setUp
- test_validate_and_claim_replay_paths
- test_create_validation_project_and_exception
- test_create_guards_conflict_and_success
- setUp
- test_close_guards_child_and_success
- test_close_requires_structured_verdict
- test_close_simple_no_children_no_parent
- test_split_validation_limit_and_success
- setUp
- test_stall_scan_disabled_and_audit
- test_collects_registered_and_matched_rows_only
- setUp
- test_freeze_locks_unfinished_and_stops
- test_freeze_guard_paths
- test_unfreeze_guard_paths
- test_unfreeze_releases_and_redrives
- test_unfreeze_noop_keeps_history
- test_receipt_shape_and_small
- test_receipt_empty_and_flags
generated: gen_docs.py v1
updated_at: '2026-11-25T23:05:42'
---

# test_tickets_routes.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

工单路由闭环：建、发、备注、拆、结、改挂、停滞扫描全部走真实路由函数。

## 符号

### `__init__`（method）— 源码第 40 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:40`

### `__init__`（method）— 源码第 47 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:47`

### `call`（method）— 源码第 52 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:52`

### `dispatch`（method）— 源码第 60 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:60`

### `stop`（method）— 源码第 63 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:63`

### `__init__`（method）— 源码第 68 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:68`

### `run_callable`（method）— 源码第 71 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:71`

### `__init__`（method）— 源码第 76 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:76`

### `register_demand`（method）— 源码第 79 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:79`

### `__init__`（method）— 源码第 88 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:88`

### `register`（method）— 源码第 108 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:108`

### `call`（method）— 源码第 112 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:112`

### `ticket`（function）— 源码第 172 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:172`

### `setUp`（method）— 源码第 180 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:180`

### `test_lookup_ambiguous_owner_and_missing`（method）— 源码第 184 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:184`

### `test_project_state_blank_and_values`（method）— 源码第 195 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:195`

### `setUp`（method）— 源码第 205 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:205`

### `test_send_error_paths_and_success`（method）— 源码第 210 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:210`

### `test_note_write_errors_and_success`（method）— 源码第 234 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:234`

### `test_setup_registers_routes_tools_and_handler`（method）— 源码第 258 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:258`

### `setUp`（method）— 源码第 274 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:274`

### `test_validate_and_claim_replay_paths`（method）— 源码第 279 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:279`

### `test_create_validation_project_and_exception`（method）— 源码第 306 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:306`

### `test_create_guards_conflict_and_success`（method）— 源码第 325 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:325`

### `setUp`（method）— 源码第 351 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:351`

### `test_close_guards_child_and_success`（method）— 源码第 357 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:357`

### `test_close_requires_structured_verdict`（method）— 源码第 397 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:397`

### `test_close_simple_no_children_no_parent`（method）— 源码第 406 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:406`

### `test_split_validation_limit_and_success`（method）— 源码第 431 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:431`

### `setUp`（method）— 源码第 447 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:447`

### `test_stall_scan_disabled_and_audit`（method）— 源码第 451 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:451`

### `test_collects_registered_and_matched_rows_only`（method）— 源码第 477 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:477`

### `setUp`（method）— 源码第 491 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:491`

### `test_freeze_locks_unfinished_and_stops`（method）— 源码第 498 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:498`

### `test_freeze_guard_paths`（method）— 源码第 534 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:534`

### `test_unfreeze_guard_paths`（method）— 源码第 545 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:545`

### `test_unfreeze_releases_and_redrives`（method）— 源码第 552 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:552`

### `test_unfreeze_noop_keeps_history`（method）— 源码第 587 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:587`

### `test_receipt_shape_and_small`（method）— 源码第 600 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:600`

### `test_receipt_empty_and_flags`（method）— 源码第 615 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:615`
