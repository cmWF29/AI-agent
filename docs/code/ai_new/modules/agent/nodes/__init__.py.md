---
source: ai_new/modules/agent/nodes/__init__.py
hash: 7ae7d1313402f43a355072fcc3078db121f55940f718bfd3bf97b47dcb47f49b
symbols:
- _now
- _read_state
- _view_state
- _mutate
- _node_secret
- _auth_node
- setup
- _msg
- _register_tools
- _tool_fn
- _route_register
- _route_heartbeat
- _route_push_register
- _route_push_heartbeat
- _route_acquire
- _route_renew
- _route_release
- _route_fence_check
- _route_nodes_view
- _route_assignments
- _route_overview
- _route_status
- _route_project_node
- _route_backups
- _route_backup_record
- _route_snapshot_plan
- _route_verify_snapshot
- _route_pick_node
- _route_reassign
- _route_migrations
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:20'
---

# __init__.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent-nodes.md 尚未写，按 docs/design/README.md 模板补）

## 概览

节点协调模块：控制面注册、心跳、容量/负载、租约、fencing、项目→节点分配。

## 符号

### `_now`（function）— 源码第 19 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/nodes/__init__.py:19`

### `_read_state`（function）— 源码第 24 行
- 职责: 读协调台账；每次路由都从 store 读，不持进程内全局副本。
- 位置: `ai_new/modules/agent/nodes/__init__.py:24`

### `_view_state`（function）— 源码第 40 行
- 职责: 只读视图也要按当前时间推一遍失联回收，展示口径与写入口径一致。
- 位置: `ai_new/modules/agent/nodes/__init__.py:40`

### `_mutate`（function）— 源码第 47 行
- 职责: 在 CAS 循环里执行纯变更：读 → 失联回收 → 纯函数改 → 期望旧值提交。
- 位置: `ai_new/modules/agent/nodes/__init__.py:47`

### `_node_secret`（function）— 源码第 73 行
- 职责: 节点推送通道共享密钥：只从配置 ``nodes.node_token`` 读。
- 位置: `ai_new/modules/agent/nodes/__init__.py:73`

### `_auth_node`（function）— 源码第 85 行
- 职责: push 通道鉴权：通过返回 None，否则返回拒绝结果 dict（未登录/令牌不符）。
- 位置: `ai_new/modules/agent/nodes/__init__.py:85`

### `setup`（function）— 源码第 95 行
- 职责: 装配入口：注册协调路由；不读全局副本，不产生外部效果。
- 位置: `ai_new/modules/agent/nodes/__init__.py:95`

### `_msg`（function）— 源码第 125 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/nodes/__init__.py:125`

### `_register_tools`（function）— 源码第 130 行
- 职责: 节点配置岗位的工具接线：只暴露登记、观测与租约申领，不暴露内部台账写。
- 位置: `ai_new/modules/agent/nodes/__init__.py:130`

### `_tool_fn`（function）— 源码第 171 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/nodes/__init__.py:171`

### `_route_register`（function）— 源码第 182 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/nodes/__init__.py:182`

### `_route_heartbeat`（function）— 源码第 186 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/nodes/__init__.py:186`

### `_route_push_register`（function）— 源码第 192 行
- 职责: 节点主动连云控面（出网）注册：先鉴权，再登记/幂等刷新。
- 位置: `ai_new/modules/agent/nodes/__init__.py:192`

### `_route_push_heartbeat`（function）— 源码第 208 行
- 职责: push 通道心跳（租约续期信号）：鉴权后刷新负载与最后见活时间。
- 位置: `ai_new/modules/agent/nodes/__init__.py:208`

### `_route_acquire`（function）— 源码第 220 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/nodes/__init__.py:220`

### `_route_renew`（function）— 源码第 227 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/nodes/__init__.py:227`

### `_route_release`（function）— 源码第 233 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/nodes/__init__.py:233`

### `_route_fence_check`（function）— 源码第 239 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/nodes/__init__.py:239`

### `_route_nodes_view`（function）— 源码第 246 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/nodes/__init__.py:246`

### `_route_assignments`（function）— 源码第 254 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/nodes/__init__.py:254`

### `_route_overview`（function）— 源码第 258 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/nodes/__init__.py:258`

### `_route_status`（function）— 源码第 265 行
- 职责: 运维页只读组合视图：节点状态（在线/假死/租约剩余）+ 归属 + 备份状态。
- 位置: `ai_new/modules/agent/nodes/__init__.py:265`

### `_route_project_node`（function）— 源码第 273 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/nodes/__init__.py:273`

### `_route_backups`（function）— 源码第 278 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/nodes/__init__.py:278`

### `_route_backup_record`（function）— 源码第 282 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/nodes/__init__.py:282`

### `_route_snapshot_plan`（function）— 源码第 291 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/nodes/__init__.py:291`

### `_route_verify_snapshot`（function）— 源码第 296 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/nodes/__init__.py:296`

### `_route_pick_node`（function）— 源码第 301 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/nodes/__init__.py:301`

### `_route_reassign`（function）— 源码第 307 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/nodes/__init__.py:307`

### `_route_migrations`（function）— 源码第 315 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/nodes/__init__.py:315`
