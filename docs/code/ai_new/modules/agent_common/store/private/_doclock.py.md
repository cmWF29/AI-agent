---
source: ai_new/modules/agent_common/store/private/_doclock.py
hash: 6d12538879483a308197a796299fb7bbe2107694c017d32fc4edf8fdbc153c15
symbols:
- lock_for
- __init__
- __enter__
- __exit__
- lock_capability
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:22'
---

# _doclock.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：docs/design/agent_common-store.md

## 概览

文档级进程内互斥锁：按 realpath 归一登记。

## 符号

### `lock_for`（function）— 源码第 14 行
- 职责: 按归一后的 realpath 取一把进程内互斥锁。
- 位置: `ai_new/modules/agent_common/store/private/_doclock.py:14`

### `__init__`（method）— 源码第 23 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/private/_doclock.py:23`

### `__enter__`（method）— 源码第 26 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/private/_doclock.py:26`

### `__exit__`（method）— 源码第 30 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/private/_doclock.py:30`

### `lock_capability`（function）— 源码第 35 行
- 职责: 文档锁档位上报；跨进程 OS 锁口径与 _xlock 保持一致。
- 位置: `ai_new/modules/agent_common/store/private/_doclock.py:35`
