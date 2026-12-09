---
source: ai_new/modules/agent_test/private/test_nodes_routes.py
hash: 4de45b24a32cd4a22924de9e1315c2a4a391e863abfd811b9de0d8e5de64f2c1
symbols:
- __init__
- call
- register
- __init__
- has
- register
- __init__
- _cas
- ctx
- test_setup_and_tools
- test_read_state_and_secret
- test_mutate_success_conflict_error
- test_register_heartbeat_push
- test_lease_routes
- test_views
- test_snapshot_backup_and_reassign
- _reassign_flow
generated: gen_docs.py v1
updated_at: '2026-11-26T00:01:32'
---

# test_nodes_routes.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

nodes 路由装配：CAS 循环、push 鉴权、只读视图与快照/迁移路由闭环。

## 符号

### `__init__`（method）— 源码第 22 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes_routes.py:22`

### `call`（method）— 源码第 27 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes_routes.py:27`

### `register`（method）— 源码第 38 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes_routes.py:38`

### `__init__`（method）— 源码第 44 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes_routes.py:44`

### `has`（method）— 源码第 48 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes_routes.py:48`

### `register`（method）— 源码第 51 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes_routes.py:51`

### `__init__`（method）— 源码第 56 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes_routes.py:56`

### `_cas`（method）— 源码第 66 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes_routes.py:66`

### `ctx`（method）— 源码第 80 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes_routes.py:80`

### `test_setup_and_tools`（method）— 源码第 85 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes_routes.py:85`

### `test_read_state_and_secret`（method）— 源码第 107 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes_routes.py:107`

### `test_mutate_success_conflict_error`（method）— 源码第 121 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes_routes.py:121`

### `test_register_heartbeat_push`（method）— 源码第 152 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes_routes.py:152`

### `test_lease_routes`（method）— 源码第 171 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes_routes.py:171`

### `test_views`（method）— 源码第 186 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes_routes.py:186`

### `test_snapshot_backup_and_reassign`（method）— 源码第 208 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes_routes.py:208`

### `_reassign_flow`（method）— 源码第 226 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes_routes.py:226`
