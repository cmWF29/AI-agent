---
source: scripts/push_node_client.py
hash: 1e627abe6c34a0444e4ff2c214ebd6c72e52e015e03e46b04fe1e289591f26a8
symbols:
- __init__
- __init__
- _url
- _post
- register
- heartbeat
- ensure_registered
- mark_failure
- backoff_delay
- run
generated: gen_docs.py v1
updated_at: '2026-11-23T15:32:03'
---

# push_node_client.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

节点主动连云控面（push）出站客户端。

## 符号

### `__init__`（method）— 源码第 25 行
- 职责: （无 docstring）
- 位置: `scripts/push_node_client.py:25`

### `__init__`（method）— 源码第 34 行
- 职责: （无 docstring）
- 位置: `scripts/push_node_client.py:34`

### `_url`（method）— 源码第 60 行
- 职责: （无 docstring）
- 位置: `scripts/push_node_client.py:60`

### `_post`（method）— 源码第 63 行
- 职责: （无 docstring）
- 位置: `scripts/push_node_client.py:63`

### `register`（method）— 源码第 84 行
- 职责: 上报节点身份、归属与容量；重复注册由控制面幂等去重。
- 位置: `scripts/push_node_client.py:84`

### `heartbeat`（method）— 源码第 110 行
- 职责: 周期心跳：刷新负载与最后见活时间；失败计入退避计数。
- 位置: `scripts/push_node_client.py:110`

### `ensure_registered`（method）— 源码第 127 行
- 职责: 断线恢复后先补注册；已注册过不重复打注册路由。
- 位置: `scripts/push_node_client.py:127`

### `mark_failure`（method）— 源码第 135 行
- 职责: 记一次失败，失败次数参与指数退避计算。
- 位置: `scripts/push_node_client.py:135`

### `backoff_delay`（method）— 源码第 139 行
- 职责: 本次失败后的退避秒数：2^(n-1) 倍 base，封顶 max；无失败返回 0。
- 位置: `scripts/push_node_client.py:139`

### `run`（method）— 源码第 149 行
- 职责: 心跳主循环。
- 位置: `scripts/push_node_client.py:149`
