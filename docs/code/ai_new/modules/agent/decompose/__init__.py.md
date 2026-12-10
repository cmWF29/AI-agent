---
source: ai_new/modules/agent/decompose/__init__.py
hash: 3e4585ba8ca9674f2fb40f109c1bf964ea0f0001e93d25c259df8a0300e29179
symbols:
- setup
- _tool_status
- _msg_tpl
- _read_tasks
- _tasks_effect
- _read_lib
- _env_snapshot
- _flow_states
- _guard_text
- _as_handler
- _tool_fetch
- _tool_pip
- _route_inspect
- _route_deps_install
- _route_register
- _route_status
- _route_install
- _route_run
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:19'
---

# __init__.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：docs/design/agent-decompose.md

## 概览

拆解模块：Skill.md 包 → 模型拆解 → 直接成形为 Skill 单元（岗位/流程/工具）入库。

## 符号

### `setup`（function）— 源码第 11 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/decompose/__init__.py:11`

### `_tool_status`（function）— 源码第 51 行
- 职责: 工具面台账：只回阶段、产物与计数；审计树/环境探测明细留给页面。
- 位置: `ai_new/modules/agent/decompose/__init__.py:51`

### `_msg_tpl`（function）— 源码第 61 行
- 职责: 消息模板表：拆解模块自己的 data，读不到就退化成空。
- 位置: `ai_new/modules/agent/decompose/__init__.py:61`

### `_read_tasks`（function）— 源码第 72 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/decompose/__init__.py:72`

### `_tasks_effect`（function）— 源码第 82 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/decompose/__init__.py:82`

### `_read_lib`（function）— 源码第 87 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/decompose/__init__.py:87`

### `_env_snapshot`（function）— 源码第 92 行
- 职责: 主机事实探测：命令在不在 PATH、环境变量在不在；探测结果整份交纯函数判定。
- 位置: `ai_new/modules/agent/decompose/__init__.py:92`

### `_flow_states`（function）— 源码第 105 行
- 职责: 流程 nodes/edges 归一为状态机 states：边转 next 邻接，无出边者标终态。
- 位置: `ai_new/modules/agent/decompose/__init__.py:105`

### `_guard_text`（function）— 源码第 122 行
- 职责: 入参形状校验：字符串位塞了对象/列表，就地拒，不让 TypeError 逸出到调用方。
- 位置: `ai_new/modules/agent/decompose/__init__.py:122`

### `_as_handler`（function）— 源码第 132 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/decompose/__init__.py:132`

### `_tool_fetch`（function）— 源码第 141 行
- 职责: 拆解期只读拉取 http(s) 文档文本；非 http(s) 直接拒，不走任意地址。
- 位置: `ai_new/modules/agent/decompose/__init__.py:141`

### `_tool_pip`（function）— 源码第 160 行
- 职责: 拆解期白名单装单个 pip 包：包名先过纯函数校验，固定 argv 直传，不经 shell。
- 位置: `ai_new/modules/agent/decompose/__init__.py:160`

### `_route_inspect`（function）— 源码第 181 行
- 职责: 安全读包 + 环境探测 + 依赖检查：只扫描与探测，不执行包内脚本、不起外壳。
- 位置: `ai_new/modules/agent/decompose/__init__.py:181`

### `_route_deps_install`（function）— 源码第 261 行
- 职责: 隔离安装缺失依赖：--target 落到模块自有目录；固定 argv 直传，不进 shell、不提权。
- 位置: `ai_new/modules/agent/decompose/__init__.py:261`

### `_route_register`（function）— 源码第 324 行
- 职责: 校验后登记角色 / 工具 / 流程：过登记守卫与流程契约，幂等重跑不重复建。
- 位置: `ai_new/modules/agent/decompose/__init__.py:324`

### `_route_status`（function）— 源码第 418 行
- 职责: 拆解任务状态与产物清单只读：任务台账 → 状态 / 产物引用 / 环境与依赖检查 / 审计条目。
- 位置: `ai_new/modules/agent/decompose/__init__.py:418`

### `_route_install`（function）— 源码第 465 行
- 职责: 入库闭环：成形 Skill 单元 → 有效才合并四库并产出 write effects；无效回空 effects。
- 位置: `ai_new/modules/agent/decompose/__init__.py:465`

### `_route_run`（function）— 源码第 498 行
- 职责: 拆解闭环在能力内部：模型没交答复或回的不是 JSON，都短路成错误形状，不写半截记录。
- 位置: `ai_new/modules/agent/decompose/__init__.py:498`
