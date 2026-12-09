---
source: scripts/node_drill.py
hash: 99a672fa1df5ed6e85735c524a88b4a49ab8a39e414ffea445ab8887d034544b
symbols:
- dispatch
- log_message
- do_POST
- _worker_main
- __init__
- start_workers
- _wait_registered
- set_command
- stop_workers
- call
- holder
- held_count
- check
- wait_expiry
- scenario_b_midflight_fail
- scenario_a_death_reassign
- scenario_c_no_reclaim
- scenario_d_fencing
- record_backups
- run
- _verify_idem_isolation
- subprocess_popen
- main
generated: gen_docs.py v1
updated_at: '2026-11-23T09:13:19'
---

# node_drill.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

单机多进程真实故障演练：假死再分配 / 迁移中再失败 / 恢复不抢回 / fencing。

## 符号

### `dispatch`（function）— 源码第 52 行
- 职责: 把桩 HTTP 路由分发到 nodes 纯协调层；时间戳由桩服务现取。
- 位置: `scripts/node_drill.py:52`

### `log_message`（method）— 源码第 96 行
- 职责: （无 docstring）
- 位置: `scripts/node_drill.py:96`

### `do_POST`（method）— 源码第 99 行
- 职责: （无 docstring）
- 位置: `scripts/node_drill.py:99`

### `_worker_main`（function）— 源码第 125 行
- 职责: 假节点进程：独立工作目录/idem 根；按命令文件决定是否继续心跳。
- 位置: `scripts/node_drill.py:125`

### `__init__`（method）— 源码第 171 行
- 职责: （无 docstring）
- 位置: `scripts/node_drill.py:171`

### `start_workers`（method）— 源码第 183 行
- 职责: （无 docstring）
- 位置: `scripts/node_drill.py:183`

### `_wait_registered`（method）— 源码第 201 行
- 职责: （无 docstring）
- 位置: `scripts/node_drill.py:201`

### `set_command`（method）— 源码第 211 行
- 职责: （无 docstring）
- 位置: `scripts/node_drill.py:211`

### `stop_workers`（method）— 源码第 214 行
- 职责: （无 docstring）
- 位置: `scripts/node_drill.py:214`

### `call`（method）— 源码第 227 行
- 职责: （无 docstring）
- 位置: `scripts/node_drill.py:227`

### `holder`（method）— 源码第 242 行
- 职责: （无 docstring）
- 位置: `scripts/node_drill.py:242`

### `held_count`（method）— 源码第 249 行
- 职责: （无 docstring）
- 位置: `scripts/node_drill.py:249`

### `check`（method）— 源码第 254 行
- 职责: （无 docstring）
- 位置: `scripts/node_drill.py:254`

### `wait_expiry`（method）— 源码第 261 行
- 职责: （无 docstring）
- 位置: `scripts/node_drill.py:261`

### `scenario_b_midflight_fail`（method）— 源码第 266 行
- 职责: （无 docstring）
- 位置: `scripts/node_drill.py:266`

### `scenario_a_death_reassign`（method）— 源码第 336 行
- 职责: （无 docstring）
- 位置: `scripts/node_drill.py:336`

### `scenario_c_no_reclaim`（method）— 源码第 377 行
- 职责: （无 docstring）
- 位置: `scripts/node_drill.py:377`

### `scenario_d_fencing`（method）— 源码第 396 行
- 职责: （无 docstring）
- 位置: `scripts/node_drill.py:396`

### `record_backups`（method）— 源码第 427 行
- 职责: （无 docstring）
- 位置: `scripts/node_drill.py:427`

### `run`（method）— 源码第 435 行
- 职责: （无 docstring）
- 位置: `scripts/node_drill.py:435`

### `_verify_idem_isolation`（method）— 源码第 476 行
- 职责: 各节点工作目录/idem 根两两独立，互不嵌套。
- 位置: `scripts/node_drill.py:476`

### `subprocess_popen`（function）— 源码第 505 行
- 职责: （无 docstring）
- 位置: `scripts/node_drill.py:505`

### `main`（function）— 源码第 514 行
- 职责: （无 docstring）
- 位置: `scripts/node_drill.py:514`
