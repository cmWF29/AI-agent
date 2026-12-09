---
source: ai_new/modules/agent_common/api/__init__.py
hash: f9780db71a9fc84d0bc239d5b26d8278d06669e7ab280dc967cd85db32530e29
symbols:
- setup
- _open_listen
- _restart_listen
- start
- _route_snapshot
- _route_compile
- compile_transport
- register
- call
- notify
- routes
- contract
- transport
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:21'
---

# __init__.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_common-api.md 尚未写，按 docs/design/README.md 模板补）

## 概览

API 模块：路由注册 + 跨模块消息 + 消息契约 + 通信通道编译。无任何业务。

## 符号

### `setup`（function）— 源码第 10 行
- 职责: 装配入口：装填 ctx.ApiError 与 ctx.api（这两个面由赋值动作本身声明）。
- 位置: `ai_new/modules/agent_common/api/__init__.py:10`

### `_open_listen`（function）— 源码第 26 行
- 职责: 按当前绑定起本机 IPC 监听；全直连时什么都不开（不占端口和 socket 文件）。
- 位置: `ai_new/modules/agent_common/api/__init__.py:26`

### `_restart_listen`（function）— 源码第 39 行
- 职责: 运行中重编后换拓扑：先收旧监听，再按新绑定起。
- 位置: `ai_new/modules/agent_common/api/__init__.py:39`

### `start`（function）— 源码第 48 行
- 职责: 装配末尾（绑定已编好）：按绑定里实际用到的通道起本机 IPC 监听。
- 位置: `ai_new/modules/agent_common/api/__init__.py:48`

### `_route_snapshot`（function）— 源码第 55 行
- 职责: 现状快照：通道分布 + 路由契约键，给需求层与巡检看，不改任何状态。
- 位置: `ai_new/modules/agent_common/api/__init__.py:55`

### `_route_compile`（function）— 源码第 63 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/api/__init__.py:63`

### `compile_transport`（function）— 源码第 68 行
- 职责: 把部署意图 data/deploy.yaml 编译成 data/gen/bindings.yaml（模板代码不变，换拓扑只重编）。
- 位置: `ai_new/modules/agent_common/api/__init__.py:68`

### `register`（function）— 源码第 81 行
- 职责: 注册路由 name（约定 "module.fn"）；stream=True 表示它可以被当流读。
- 位置: `ai_new/modules/agent_common/api/__init__.py:81`

### `call`（function）— 源码第 86 行
- 职责: 调用路由。caller 是发起方模块名：只有需求（demand_engine）与被装配的系统面能调。
- 位置: `ai_new/modules/agent_common/api/__init__.py:86`

### `notify`（function）— 源码第 91 行
- 职责: 单向通知：不取返回值，只承诺"已投递"。
- 位置: `ai_new/modules/agent_common/api/__init__.py:91`

### `routes`（function）— 源码第 96 行
- 职责: 全部已注册路由（name/doc/module + 契约的 in/out 键）。
- 位置: `ai_new/modules/agent_common/api/__init__.py:96`

### `contract`（function）— 源码第 101 行
- 职责: 消息契约：给名字返回单条，不给就返回全表（来自各模块 data/api.yaml）。
- 位置: `ai_new/modules/agent_common/api/__init__.py:101`

### `transport`（function）— 源码第 106 行
- 职责: 当前通信通道绑定（direct / memory / http 的分布与来源）。
- 位置: `ai_new/modules/agent_common/api/__init__.py:106`
