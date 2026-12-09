---
source: ai_new/modules/agent_common/boot/private/_graph.py
hash: cfb0bed6a55ba1e840ea73d3618c1c09e698b4286f558fc86cc29a2a1315b49c
symbols:
- plan
- _hook_graph
- _read_demands
- _as_hooks
- _demand_routes
- _demand_emit_points
- _check_stmt
- _hook_call
- _load_module
- _exec_nodes
- _reachable
- _local_target
- _surface
- _assign_targets
- _api_call_route
- _toposort
- _find_cycle
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:21'
---

# _graph.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_common-boot.md 尚未写，按 docs/design/README.md 模板补）

## 概览

装配图扫描（组合根的私有实现）。

## 符号

### `plan`（function）— 源码第 35 行
- 职责: 扫描并返回装配计划。
- 位置: `ai_new/modules/agent_common/boot/private/_graph.py:35`

### `_hook_graph`（function）— 源码第 150 行
- 职责: 静态需求图：模块声明了哪个点、谁触发、需求把它接到了哪些服务。
- 位置: `ai_new/modules/agent_common/boot/private/_graph.py:150`

### `_read_demands`（function）— 源码第 254 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/boot/private/_graph.py:254`

### `_as_hooks`（function）— 源码第 275 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/boot/private/_graph.py:275`

### `_demand_routes`（function）— 源码第 283 行
- 职责: 需求语句树里所有的服务调用（需求语言由 demand_engine 解释）。
- 位置: `ai_new/modules/agent_common/boot/private/_graph.py:283`

### `_demand_emit_points`（function）— 源码第 297 行
- 职责: 需求里经 hooks.emit 触发的点（模块不自己 emit，触发由需求编排）。
- 位置: `ai_new/modules/agent_common/boot/private/_graph.py:297`

### `_check_stmt`（function）— 源码第 316 行
- 职责: 需求语言的语法检查：call/send/append，以及显式 when/foreach 编排块。
- 位置: `ai_new/modules/agent_common/boot/private/_graph.py:316`

### `_hook_call`（function）— 源码第 346 行
- 职责: 识别 `ctx.hooks.point("name")` / `ctx.hooks.emit("name", ...)`。
- 位置: `ai_new/modules/agent_common/boot/private/_graph.py:346`

### `_load_module`（function）— 源码第 368 行
- 职责: 聚合模块的公开文件与 private/ 下所有 .py 的函数定义，键是 (文件主名, 函数名)。
- 位置: `ai_new/modules/agent_common/boot/private/_graph.py:368`

### `_exec_nodes`（function）— 源码第 383 行
- 职责: setup 期会真正执行的节点（不进嵌套 def/class/λ 的体）。
- 位置: `ai_new/modules/agent_common/boot/private/_graph.py:383`

### `_reachable`（function）— 源码第 393 行
- 职责: 从 __init__.setup 出发，沿模块内部调用（_file.fn / _fn）做可达分析。
- 位置: `ai_new/modules/agent_common/boot/private/_graph.py:393`

### `_local_target`（function）— 源码第 413 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/boot/private/_graph.py:413`

### `_surface`（function）— 源码第 428 行
- 职责: setup 期摸到的 ctx 面：读了什么、写了什么、调了哪些路由、挂了哪些私有状态。
- 位置: `ai_new/modules/agent_common/boot/private/_graph.py:428`

### `_assign_targets`（function）— 源码第 452 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/boot/private/_graph.py:452`

### `_api_call_route`（function）— 源码第 460 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/boot/private/_graph.py:460`

### `_toposort`（function）— 源码第 479 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/boot/private/_graph.py:479`

### `_find_cycle`（function）— 源码第 500 行
- 职责: 在成环的节点里找一条具体环路径，用于报错。
- 位置: `ai_new/modules/agent_common/boot/private/_graph.py:500`
