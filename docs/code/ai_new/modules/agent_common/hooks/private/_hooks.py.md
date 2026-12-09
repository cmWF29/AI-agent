---
source: ai_new/modules/agent_common/hooks/private/_hooks.py
hash: 2c7e71c7989bed754b23ab7c4d5be6240035e3df4e83e811ff6b576fb9661362
symbols:
- __init__
- point
- points
- _runtime
- emit
- _claim
- _settle
- drain
- drain_async
- pending
- clear
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:22'
---

# _hooks.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_common-hooks.md 尚未写，按 docs/design/README.md 模板补）

## 概览

钩子实现：点声明与触发。**这里不装任何订阅者**。

## 符号

### `__init__`（method）— 源码第 23 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/hooks/private/_hooks.py:23`

### `point`（method）— 源码第 32 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/hooks/private/_hooks.py:32`

### `points`（method）— 源码第 46 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/hooks/private/_hooks.py:46`

### `_runtime`（method）— 源码第 53 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/hooks/private/_hooks.py:53`

### `emit`（method）— 源码第 57 行
- 职责: 到点了：同步点当场派发；延迟点先入队，等响应写完再跑。
- 位置: `ai_new/modules/agent_common/hooks/private/_hooks.py:57`

### `_claim`（method）— 源码第 80 行
- 职责: 认领一批待派发事件：持久队列在 runtime 内锁内摘除，避免重复派发。
- 位置: `ai_new/modules/agent_common/hooks/private/_hooks.py:80`

### `_settle`（method）— 源码第 91 行
- 职责: 派发结果回写持久队列：成功摘除，失败放回重试；内存面无 seq，保持旧行为。
- 位置: `ai_new/modules/agent_common/hooks/private/_hooks.py:91`

### `drain`（method）— 源码第 103 行
- 职责: 同步轨收尾：把队列里的延迟点按入队顺序跑掉（一次最多一批）。
- 位置: `ai_new/modules/agent_common/hooks/private/_hooks.py:103`

### `drain_async`（method）— 源码第 120 行
- 职责: 异步轨收尾：协程内 await 派发，协程路由直连事件循环，不回桥接死锁。
- 位置: `ai_new/modules/agent_common/hooks/private/_hooks.py:120`

### `pending`（method）— 源码第 136 行
- 职责: 还有多少延迟点在排队（可见性用）。
- 位置: `ai_new/modules/agent_common/hooks/private/_hooks.py:136`

### `clear`（method）— 源码第 141 行
- 职责: 丢弃待派发的延迟点（用例隔离 / 停机前收口用）。
- 位置: `ai_new/modules/agent_common/hooks/private/_hooks.py:141`
