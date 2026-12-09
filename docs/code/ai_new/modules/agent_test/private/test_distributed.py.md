---
source: ai_new/modules/agent_test/private/test_distributed.py
hash: 83a8845f12380fc8feee31f407344d9da8d7b120a1d07331b6c76d1699cef867
symbols:
- _child_ctx
- _cas_add
- _register
- _acquire
- setUpClass
- tearDownClass
- _run
- test_cas_compare_and_swap_rejects_stale_writer
- test_cas_multiprocess_no_lost_updates
- test_node_registry_concurrent_register_keeps_all_nodes
- test_same_project_lease_has_single_holder_under_race
- test_migration_ledger_survives_process_reload
- test_read_only_assignment_view_never_leaks_fencing_token
generated: gen_docs.py v1
updated_at: '2026-11-24T22:13:37'
---

# test_distributed.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

分布式协调验收：跨进程 CAS、节点登记不丢更新、同项目租约单持有者。

## 符号

### `_child_ctx`（function）— 源码第 29 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_distributed.py:29`

### `_cas_add`（function）— 源码第 40 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_distributed.py:40`

### `_register`（function）— 源码第 68 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_distributed.py:68`

### `_acquire`（function）— 源码第 80 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_distributed.py:80`

### `setUpClass`（method）— 源码第 93 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_distributed.py:93`

### `tearDownClass`（method）— 源码第 112 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_distributed.py:112`

### `_run`（method）— 源码第 118 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_distributed.py:118`

### `test_cas_compare_and_swap_rejects_stale_writer`（method）— 源码第 125 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_distributed.py:125`

### `test_cas_multiprocess_no_lost_updates`（method）— 源码第 143 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_distributed.py:143`

### `test_node_registry_concurrent_register_keeps_all_nodes`（method）— 源码第 165 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_distributed.py:165`

### `test_same_project_lease_has_single_holder_under_race`（method）— 源码第 184 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_distributed.py:184`

### `test_migration_ledger_survives_process_reload`（method）— 源码第 211 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_distributed.py:211`

### `test_read_only_assignment_view_never_leaks_fencing_token`（method）— 源码第 232 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_distributed.py:232`
