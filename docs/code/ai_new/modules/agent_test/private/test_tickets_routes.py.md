---
source: ai_new/modules/agent_test/private/test_tickets_routes.py
hash: 1617e52dcbb41e1756c11198545396dad167337ae72595b4ae8bb64a752f5891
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

### `call`（method）— 源码第 114 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:114`

### `ticket`（function）— 源码第 174 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:174`

### `setUp`（method）— 源码第 182 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:182`

### `test_lookup_ambiguous_owner_and_missing`（method）— 源码第 186 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:186`

### `test_project_state_blank_and_values`（method）— 源码第 197 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:197`

### `setUp`（method）— 源码第 207 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:207`

### `test_send_error_paths_and_success`（method）— 源码第 212 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:212`

### `test_note_write_errors_and_success`（method）— 源码第 236 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:236`

### `test_setup_registers_routes_tools_and_handler`（method）— 源码第 260 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:260`

### `setUp`（method）— 源码第 276 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:276`

### `test_validate_and_claim_replay_paths`（method）— 源码第 281 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:281`

### `test_create_validation_project_and_exception`（method）— 源码第 308 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:308`

### `test_create_guards_conflict_and_success`（method）— 源码第 327 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:327`

### `setUp`（method）— 源码第 353 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:353`

### `test_close_guards_child_and_success`（method）— 源码第 359 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:359`

### `test_close_requires_structured_verdict`（method）— 源码第 399 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:399`

### `test_close_simple_no_children_no_parent`（method）— 源码第 408 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:408`

### `test_split_validation_limit_and_success`（method）— 源码第 433 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:433`

### `setUp`（method）— 源码第 449 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:449`

### `test_stall_scan_disabled_and_audit`（method）— 源码第 453 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:453`

### `test_collects_registered_and_matched_rows_only`（method）— 源码第 479 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:479`

### `setUp`（method）— 源码第 493 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:493`

### `test_freeze_locks_unfinished_and_stops`（method）— 源码第 500 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:500`

### `test_freeze_guard_paths`（method）— 源码第 536 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:536`

### `test_unfreeze_guard_paths`（method）— 源码第 547 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:547`

### `test_unfreeze_releases_and_redrives`（method）— 源码第 554 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:554`

### `test_unfreeze_noop_keeps_history`（method）— 源码第 589 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:589`

### `test_receipt_shape_and_small`（method）— 源码第 602 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:602`

### `test_receipt_empty_and_flags`（method）— 源码第 617 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_tickets_routes.py:617`
