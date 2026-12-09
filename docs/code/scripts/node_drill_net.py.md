---
source: scripts/node_drill_net.py
hash: 02709e53464f9289bb6a9fe041e4b91d81e8290eb220c1363b3f5afa666037a8
symbols:
- dispatch
- log_message
- do_POST
- log_message
- do_GET
- _worker_main
- __init__
- start_worker
- _wait_node_state
- wait_registered
- wait_health
- set_command
- stop_worker
- stop_workers
- call
- holder
- held_count
- check
- wait_expiry
- scenario_auth_and_idempotency
- scenario_a_failover_no_reclaim
- scenario_b_midflight_fail
- scenario_c_disconnect_reconnect
- record_backups
- run
- _scenarios
- _popen
- main
generated: gen_docs.py v1
updated_at: '2026-11-23T14:25:21'
---

# node_drill_net.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

真实网络栈多节点联调演练（单物理机、两个独立节点实例，真实 HTTP）。

## 符号

### `dispatch`（function）— 源码第 56 行
- 职责: 把 HTTP 路由分发到 nodes 纯协调层；时间戳由控制面现取。
- 位置: `scripts/node_drill_net.py:56`

### `log_message`（method）— 源码第 120 行
- 职责: （无 docstring）
- 位置: `scripts/node_drill_net.py:120`

### `do_POST`（method）— 源码第 123 行
- 职责: （无 docstring）
- 位置: `scripts/node_drill_net.py:123`

### `log_message`（method）— 源码第 156 行
- 职责: （无 docstring）
- 位置: `scripts/node_drill_net.py:156`

### `do_GET`（method）— 源码第 159 行
- 职责: （无 docstring）
- 位置: `scripts/node_drill_net.py:159`

### `_worker_main`（function）— 源码第 173 行
- 职责: 节点子进程：绑自己的 loopback 端口，出站注册并周期心跳。
- 位置: `scripts/node_drill_net.py:173`

### `__init__`（method）— 源码第 209 行
- 职责: （无 docstring）
- 位置: `scripts/node_drill_net.py:209`

### `start_worker`（method）— 源码第 225 行
- 职责: （无 docstring）
- 位置: `scripts/node_drill_net.py:225`

### `_wait_node_state`（method）— 源码第 245 行
- 职责: （无 docstring）
- 位置: `scripts/node_drill_net.py:245`

### `wait_registered`（method）— 源码第 257 行
- 职责: （无 docstring）
- 位置: `scripts/node_drill_net.py:257`

### `wait_health`（method）— 源码第 268 行
- 职责: 轮询直到指定节点在视图里达到目标健康度（重连后等心跳真正恢复）。
- 位置: `scripts/node_drill_net.py:268`

### `set_command`（method）— 源码第 280 行
- 职责: （无 docstring）
- 位置: `scripts/node_drill_net.py:280`

### `stop_worker`（method）— 源码第 283 行
- 职责: （无 docstring）
- 位置: `scripts/node_drill_net.py:283`

### `stop_workers`（method）— 源码第 297 行
- 职责: （无 docstring）
- 位置: `scripts/node_drill_net.py:297`

### `call`（method）— 源码第 303 行
- 职责: （无 docstring）
- 位置: `scripts/node_drill_net.py:303`

### `holder`（method）— 源码第 318 行
- 职责: （无 docstring）
- 位置: `scripts/node_drill_net.py:318`

### `held_count`（method）— 源码第 325 行
- 职责: （无 docstring）
- 位置: `scripts/node_drill_net.py:325`

### `check`（method）— 源码第 330 行
- 职责: （无 docstring）
- 位置: `scripts/node_drill_net.py:330`

### `wait_expiry`（method）— 源码第 340 行
- 职责: （无 docstring）
- 位置: `scripts/node_drill_net.py:340`

### `scenario_auth_and_idempotency`（method）— 源码第 346 行
- 职责: （无 docstring）
- 位置: `scripts/node_drill_net.py:346`

### `scenario_a_failover_no_reclaim`（method）— 源码第 375 行
- 职责: （无 docstring）
- 位置: `scripts/node_drill_net.py:375`

### `scenario_b_midflight_fail`（method）— 源码第 424 行
- 职责: （无 docstring）
- 位置: `scripts/node_drill_net.py:424`

### `scenario_c_disconnect_reconnect`（method）— 源码第 493 行
- 职责: （无 docstring）
- 位置: `scripts/node_drill_net.py:493`

### `record_backups`（method）— 源码第 516 行
- 职责: （无 docstring）
- 位置: `scripts/node_drill_net.py:516`

### `run`（method）— 源码第 526 行
- 职责: （无 docstring）
- 位置: `scripts/node_drill_net.py:526`

### `_scenarios`（method）— 源码第 535 行
- 职责: （无 docstring）
- 位置: `scripts/node_drill_net.py:535`

### `_popen`（function）— 源码第 573 行
- 职责: （无 docstring）
- 位置: `scripts/node_drill_net.py:573`

### `main`（function）— 源码第 578 行
- 职责: （无 docstring）
- 位置: `scripts/node_drill_net.py:578`
