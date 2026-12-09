---
source: ai_new/modules/agent_test/private/test_ticket_role_reuse.py
hash: 2cb187cafb84bb98bfaee50542dc0690318b3de36a953cd8485c4cd3410019ef
symbols:
- session
- rec
- row
- test_idle_and_spawned_are_reusable_not_only_active
- test_active_wins_then_latest
- test_cross_ticket_role_and_gone_are_not_reused
- test_unknown_status_and_bad_numbers_sort_last
- test_gone_does_not_block_new
- test_create_then_reuse_keeps_one_row_and_marks_receipt
- test_different_session_same_role_stays_parallel
- setUp
- test_tree_is_sequential_calls_only
- test_one_spawn_call_and_receipt_flows_from_module
generated: gen_docs.py v1
updated_at: '2026-11-28T23:02:47'
---

# test_ticket_role_reuse.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

同工单同岗位复用：role_spawn 不重复建会话（T-20261128-0003 AC1-AC6）。

## 符号

### `session`（function）— 源码第 21 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_ticket_role_reuse.py:21`

### `rec`（function）— 源码第 27 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_ticket_role_reuse.py:27`

### `row`（function）— 源码第 31 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_ticket_role_reuse.py:31`

### `test_idle_and_spawned_are_reusable_not_only_active`（method）— 源码第 36 行
- 职责: AC1 真实历史：T-0002 的 tester 是 idle/spawned，不能因为不在途就再建。
- 位置: `ai_new/modules/agent_test/private/test_ticket_role_reuse.py:36`

### `test_active_wins_then_latest`（method）— 源码第 43 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_ticket_role_reuse.py:43`

### `test_cross_ticket_role_and_gone_are_not_reused`（method）— 源码第 54 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_ticket_role_reuse.py:54`

### `test_unknown_status_and_bad_numbers_sort_last`（method）— 源码第 65 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_ticket_role_reuse.py:65`

### `test_gone_does_not_block_new`（method）— 源码第 71 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_ticket_role_reuse.py:71`

### `test_create_then_reuse_keeps_one_row_and_marks_receipt`（method）— 源码第 78 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_ticket_role_reuse.py:78`

### `test_different_session_same_role_stays_parallel`（method）— 源码第 90 行
- 职责: 历史脏数据不合并：不同会话各有记录，清理另开工单。
- 位置: `ai_new/modules/agent_test/private/test_ticket_role_reuse.py:90`

### `setUp`（method）— 源码第 102 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_ticket_role_reuse.py:102`

### `test_tree_is_sequential_calls_only`（method）— 源码第 108 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_ticket_role_reuse.py:108`

### `test_one_spawn_call_and_receipt_flows_from_module`（method）— 源码第 114 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_ticket_role_reuse.py:114`
