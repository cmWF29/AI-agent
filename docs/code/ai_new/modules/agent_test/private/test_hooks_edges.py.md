---
source: ai_new/modules/agent_test/private/test_hooks_edges.py
hash: 9a0ab3252e0f520a771aa2f7b1bff1d8234f29eda5f487efc8fba701b76fade5
symbols:
- __init__
- dispatch
- adispatch
- __init__
- enqueue_hook
- claim_hooks
- pending_hooks
- clear_hooks
- __init__
- test_point
- test_emit_sync_and_unknown
- test_defer_with_runtime_and_limit
- test_drain_and_errors
- test_drain_async_and_runtime_claim
generated: gen_docs.py v1
updated_at: '2026-11-26T00:01:32'
---

# test_hooks_edges.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

钩子：点声明冲突、同步/延迟派发、队列上限、runtime 队列与异常留痕。

## 符号

### `__init__`（method）— 源码第 15 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_hooks_edges.py:15`

### `dispatch`（method）— 源码第 19 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_hooks_edges.py:19`

### `adispatch`（method）— 源码第 25 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_hooks_edges.py:25`

### `__init__`（method）— 源码第 33 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_hooks_edges.py:33`

### `enqueue_hook`（method）— 源码第 38 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_hooks_edges.py:38`

### `claim_hooks`（method）— 源码第 41 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_hooks_edges.py:41`

### `pending_hooks`（method）— 源码第 46 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_hooks_edges.py:46`

### `clear_hooks`（method）— 源码第 49 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_hooks_edges.py:49`

### `__init__`（method）— 源码第 55 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_hooks_edges.py:55`

### `test_point`（method）— 源码第 60 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_hooks_edges.py:60`

### `test_emit_sync_and_unknown`（method）— 源码第 75 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_hooks_edges.py:75`

### `test_defer_with_runtime_and_limit`（method）— 源码第 83 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_hooks_edges.py:83`

### `test_drain_and_errors`（method）— 源码第 101 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_hooks_edges.py:101`

### `test_drain_async_and_runtime_claim`（method）— 源码第 112 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_hooks_edges.py:112`
