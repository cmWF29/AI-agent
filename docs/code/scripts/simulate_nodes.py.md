---
source: scripts/simulate_nodes.py
hash: d669b3a902ffa77125870876246ea63f0aac28aeaad822fd4924f1cd87480896
symbols:
- dispatch
- _read_frame
- _serve
- start_server
- worker
- race_acquire
- _sha256
- backup_restore_demo
- main
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:23'
---

# simulate_nodes.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

多节点分布式本地模拟：控制面 + 多个执行节点进程，走既有 UNIX 报文通道。

## 符号

### `dispatch`（function）— 源码第 46 行
- 职责: （无 docstring）
- 位置: `scripts/simulate_nodes.py:46`

### `_read_frame`（function）— 源码第 98 行
- 职责: （无 docstring）
- 位置: `scripts/simulate_nodes.py:98`

### `_serve`（function）— 源码第 115 行
- 职责: （无 docstring）
- 位置: `scripts/simulate_nodes.py:115`

### `start_server`（function）— 源码第 130 行
- 职责: （无 docstring）
- 位置: `scripts/simulate_nodes.py:130`

### `worker`（function）— 源码第 149 行
- 职责: （无 docstring）
- 位置: `scripts/simulate_nodes.py:149`

### `race_acquire`（function）— 源码第 160 行
- 职责: （无 docstring）
- 位置: `scripts/simulate_nodes.py:160`

### `_sha256`（function）— 源码第 166 行
- 职责: （无 docstring）
- 位置: `scripts/simulate_nodes.py:166`

### `backup_restore_demo`（function）— 源码第 170 行
- 职责: 目录级快照：清单 + 摘要 + 复制 + 校验 + 恢复 + 逐文件比对。
- 位置: `scripts/simulate_nodes.py:170`

### `main`（function）— 源码第 216 行
- 职责: （无 docstring）
- 位置: `scripts/simulate_nodes.py:216`
