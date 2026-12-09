---
source: ai_new/modules/agent_common/api/private/_registry.py
hash: ead36da68fa180943f9b966f04f682c5f172e730ae1080b51984a68d1ef9d778
symbols:
- __init__
- _cfg_int
- _cfg_str
- _ensure_loop
- _adapt
- register
- substitute
- routes
- write_routes
- route
- _load_contracts
- contract
- _check
- _group_of
- _implicit_caller
- _internal_calls
- violations
- _platform_routes
- _authorize
- _route
- _span_ctx
- trace_id
- _span_enter
- _span_exit
- _span_open
- _span_close
- _scoped
- _ascoped
- call
- acall
- notify
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:21'
---

# _registry.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_common-api.md 尚未写，按 docs/design/README.md 模板补）

## 概览

API 注册表实现。

## 符号

### `__init__`（method）— 源码第 32 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/api/private/_registry.py:32`

### `_cfg_int`（method）— 源码第 48 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/api/private/_registry.py:48`

### `_cfg_str`（method）— 源码第 56 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/api/private/_registry.py:56`

### `_ensure_loop`（method）— 源码第 62 行
- 职责: 进程级事件循环：惰性建在专属守护线程上，供同步壳桥接异步路由。
- 位置: `ai_new/modules/agent_common/api/private/_registry.py:62`

### `_adapt`（method）— 源码第 81 行
- 职责: 传输层统一以 handler(ctx, payload) 调用；单参新签名在这里包成两参。
- 位置: `ai_new/modules/agent_common/api/private/_registry.py:81`

### `register`（method）— 源码第 91 行
- 职责: 注册路由。
- 位置: `ai_new/modules/agent_common/api/private/_registry.py:91`

### `substitute`（method）— 源码第 114 行
- 职责: 替换同一条路由的实现（契约不变）：通信方式可换，调用方无感。
- 位置: `ai_new/modules/agent_common/api/private/_registry.py:114`

### `routes`（method）— 源码第 122 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/api/private/_registry.py:122`

### `write_routes`（method）— 源码第 135 行
- 职责: 已声明会写数据根的路由：写盘闸的唯一取证口。
- 位置: `ai_new/modules/agent_common/api/private/_registry.py:135`

### `route`（method）— 源码第 139 行
- 职责: 按名取一条路由（不存在返回 None）。
- 位置: `ai_new/modules/agent_common/api/private/_registry.py:139`

### `_load_contracts`（method）— 源码第 144 行
- 职责: 逐模块读 `data/api.yaml`：谁提供能力，谁声明它收发什么。
- 位置: `ai_new/modules/agent_common/api/private/_registry.py:144`

### `contract`（method）— 源码第 173 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/api/private/_registry.py:173`

### `_check`（method）— 源码第 176 行
- 职责: 按契约校验入参。warn 模式只留证据，enforce 模式缺必填直接拒。
- 位置: `ai_new/modules/agent_common/api/private/_registry.py:176`

### `_group_of`（method）— 源码第 194 行
- 职责: 模块属于哪个组：agent_common 是平台件，其余组是业务件。
- 位置: `ai_new/modules/agent_common/api/private/_registry.py:194`

### `_implicit_caller`（method）— 源码第 204 行
- 职责: 没显式传 caller 时：按当前 handler 的所属模块判定。
- 位置: `ai_new/modules/agent_common/api/private/_registry.py:204`

### `_internal_calls`（method）— 源码第 214 行
- 职责: 跨模块直调台账：caller 模块 -> 允许的目标模块集合（intenal-calls.yaml）。
- 位置: `ai_new/modules/agent_common/api/private/_registry.py:214`

### `violations`（method）— 源码第 233 行
- 职责: warn 模式下收集到的未登记直调证据（caller 模块 + 目标路由）。
- 位置: `ai_new/modules/agent_common/api/private/_registry.py:233`

### `_platform_routes`（method）— 源码第 237 行
- 职责: 平台入口准入表：路由名 -> 调用方档位（http-gate/http-frontend/view/internal…）。
- 位置: `ai_new/modules/agent_common/api/private/_registry.py:237`

### `_authorize`（method）— 源码第 259 行
- 职责: 身份规则：需求引擎与平台件放行；模块只能调自己或在台账里登记的目标。
- 位置: `ai_new/modules/agent_common/api/private/_registry.py:259`

### `_route`（method）— 源码第 306 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/api/private/_registry.py:306`

### `_span_ctx`（method）— 源码第 315 行
- 职责: 当前线程正在执行的 span（嵌套调用据此接父）。
- 位置: `ai_new/modules/agent_common/api/private/_registry.py:315`

### `trace_id`（method）— 源码第 319 行
- 职责: 当前线程正在执行的 trace 身份；跨通道发报文时随报文带出去。
- 位置: `ai_new/modules/agent_common/api/private/_registry.py:319`

### `_span_enter`（method）— 源码第 323 行
- 职责: 把新 span 设为当前，返回进入前的那个，供退出时恢复。
- 位置: `ai_new/modules/agent_common/api/private/_registry.py:323`

### `_span_exit`（method）— 源码第 330 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/api/private/_registry.py:330`

### `_span_open`（method）— 源码第 333 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/api/private/_registry.py:333`

### `_span_close`（method）— 源码第 348 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/api/private/_registry.py:348`

### `_scoped`（method）— 源码第 360 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/api/private/_registry.py:360`

### `_ascoped`（method）— 源码第 382 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/api/private/_registry.py:382`

### `call`（method）— 源码第 406 行
- 职责: 同步入口：先服从通道绑定，再按"同步/异步"决定怎么执行。
- 位置: `ai_new/modules/agent_common/api/private/_registry.py:406`

### `acall`（method）— 源码第 428 行
- 职责: 异步入口：与 call 同一套通道判定，异步路由直接 await。
- 位置: `ai_new/modules/agent_common/api/private/_registry.py:428`

### `notify`（method）— 源码第 445 行
- 职责: 单向投递：不取返回值。本机直连时立刻执行，跨机时只承诺"已发出"。
- 位置: `ai_new/modules/agent_common/api/private/_registry.py:445`
