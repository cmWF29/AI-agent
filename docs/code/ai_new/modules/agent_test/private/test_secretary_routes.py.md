---
source: ai_new/modules/agent_test/private/test_secretary_routes.py
hash: 08b16acbaceed5c50449a828ff6d9097610d65da35b60232dd831fd9aa70d867
symbols:
- __init__
- __init__
- call
- register
- __init__
- run_callable
- __init__
- point
- emit
- __init__
- make_ctx
- test_mark_without_batch
- test_enqueue_errors_and_merge_discard
- test_discard_terminal_and_missing
- test_project_state_empty_and_missing
- test_empty_project_guard
- test_archived_guard
- test_push_auto_id_duplicate_and_errors
- test_flush_empty
- _state_with_msg
- test_flush_success_and_error_paths
- test_finish_without_batch_and_without_batch_record
- test_flush_claim_states
- test_flush_goal_fields
- test_list_events_and_error
- test_timers
- test_discard
- test_status_missing_and_exception
- test_timer_tool_and_registration
generated: gen_docs.py v1
updated_at: '2026-11-26T01:31:07'
---

# test_secretary_routes.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

项目秘书路由：守卫、入队、批量 flush、幂等态、撤回、定时器代理。

## 符号

### `__init__`（method）— 源码第 15 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_secretary_routes.py:15`

### `__init__`（method）— 源码第 22 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_secretary_routes.py:22`

### `call`（method）— 源码第 27 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_secretary_routes.py:27`

### `register`（method）— 源码第 36 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_secretary_routes.py:36`

### `__init__`（method）— 源码第 41 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_secretary_routes.py:41`

### `run_callable`（method）— 源码第 45 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_secretary_routes.py:45`

### `__init__`（method）— 源码第 55 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_secretary_routes.py:55`

### `point`（method）— 源码第 59 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_secretary_routes.py:59`

### `emit`（method）— 源码第 63 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_secretary_routes.py:63`

### `__init__`（method）— 源码第 71 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_secretary_routes.py:71`

### `make_ctx`（function）— 源码第 92 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_secretary_routes.py:92`

### `test_mark_without_batch`（method）— 源码第 119 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_secretary_routes.py:119`

### `test_enqueue_errors_and_merge_discard`（method）— 源码第 128 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_secretary_routes.py:128`

### `test_discard_terminal_and_missing`（method）— 源码第 138 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_secretary_routes.py:138`

### `test_project_state_empty_and_missing`（method）— 源码第 145 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_secretary_routes.py:145`

### `test_empty_project_guard`（method）— 源码第 154 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_secretary_routes.py:154`

### `test_archived_guard`（method）— 源码第 161 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_secretary_routes.py:161`

### `test_push_auto_id_duplicate_and_errors`（method）— 源码第 168 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_secretary_routes.py:168`

### `test_flush_empty`（method）— 源码第 182 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_secretary_routes.py:182`

### `_state_with_msg`（method）— 源码第 188 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_secretary_routes.py:188`

### `test_flush_success_and_error_paths`（method）— 源码第 194 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_secretary_routes.py:194`

### `test_finish_without_batch_and_without_batch_record`（method）— 源码第 220 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_secretary_routes.py:220`

### `test_flush_claim_states`（method）— 源码第 230 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_secretary_routes.py:230`

### `test_flush_goal_fields`（method）— 源码第 243 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_secretary_routes.py:243`

### `test_list_events_and_error`（method）— 源码第 254 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_secretary_routes.py:254`

### `test_timers`（method）— 源码第 270 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_secretary_routes.py:270`

### `test_discard`（method）— 源码第 279 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_secretary_routes.py:279`

### `test_status_missing_and_exception`（method）— 源码第 292 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_secretary_routes.py:292`

### `test_timer_tool_and_registration`（method）— 源码第 301 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_secretary_routes.py:301`
