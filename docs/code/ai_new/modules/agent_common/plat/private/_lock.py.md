---
source: ai_new/modules/agent_common/plat/private/_lock.py
hash: 92fd8c2957b968d8ff08b33b3c67533707ec68d3e3d16995e67abce88e2ea208
symbols:
- __init__
- _norm
- lock_capability
- __init__
- opened
- _fileno
- acquire
- _acquire_posix
- _acquire_nt
- release
- __enter__
- __exit__
- lock_file
generated: gen_docs.py v1
updated_at: '2026-11-23T13:04:29'
---

# _lock.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_common-plat.md 尚未写，按 docs/design/README.md 模板补）

## 概览

跨进程排他锁的平台适配层。

## 符号

### `__init__`（method）— 源码第 35 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/plat/private/_lock.py:35`

### `_norm`（function）— 源码第 41 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/plat/private/_lock.py:41`

### `lock_capability`（function）— 源码第 47 行
- 职责: 锁档位上报：机制入口、本机验证状态；不支持的档位置 supported=false。
- 位置: `ai_new/modules/agent_common/plat/private/_lock.py:47`

### `__init__`（method）— 源码第 85 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/plat/private/_lock.py:85`

### `opened`（method）— 源码第 95 行
- 职责: 打开锁文件并返回持句柄的排他锁；release 时一并关闭句柄。
- 位置: `ai_new/modules/agent_common/plat/private/_lock.py:95`

### `_fileno`（method）— 源码第 100 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/plat/private/_lock.py:100`

### `acquire`（method）— 源码第 105 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/plat/private/_lock.py:105`

### `_acquire_posix`（method）— 源码第 134 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/plat/private/_lock.py:134`

### `_acquire_nt`（method）— 源码第 149 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/plat/private/_lock.py:149`

### `release`（method）— 源码第 167 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/plat/private/_lock.py:167`

### `__enter__`（method）— 源码第 189 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/plat/private/_lock.py:189`

### `__exit__`（method）— 源码第 192 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/plat/private/_lock.py:192`

### `lock_file`（function）— 源码第 197 行
- 职责: 按路径打开锁文件并返回排他锁上下文管理器（release 关闭句柄）。
- 位置: `ai_new/modules/agent_common/plat/private/_lock.py:197`
