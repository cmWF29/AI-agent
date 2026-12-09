---
source: ai_new/modules/agent_common/trace/private/_trace.py
hash: e5243f23c1e6fb95c7848b0a5a83a04658200fe3bc800c0b13bb61b91c56bef9
symbols:
- _now
- _new_id
- _day
- _hour
- _rel_for
- _flush_batch
- _flush_loop
- _ensure_thread
- _fetch
- _trace_ctx
- _route_attach
- _route_open
- _route_close
- _sampled
- _read_day
- _route_get
- _route_list
- _route_slow
- _route_recent
- setup
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:22'
---

# _trace.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_common-trace.md 尚未写，按 docs/design/README.md 模板补）

## 概览

链路追踪：一条外部请求 / 一次事件 = 一个 trace，一次调用 = 一个 span。

## 符号

### `_now`（function）— 源码第 24 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/trace/private/_trace.py:24`

### `_new_id`（function）— 源码第 28 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/trace/private/_trace.py:28`

### `_day`（function）— 源码第 32 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/trace/private/_trace.py:32`

### `_hour`（function）— 源码第 36 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/trace/private/_trace.py:36`

### `_rel_for`（function）— 源码第 40 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/trace/private/_trace.py:40`

### `_flush_batch`（function）— 源码第 44 行
- 职责: 把一批 span 行追加到小时文件；失败必须留痕，不能静默吞掉。
- 位置: `ai_new/modules/agent_common/trace/private/_trace.py:44`

### `_flush_loop`（function）— 源码第 67 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/trace/private/_trace.py:67`

### `_ensure_thread`（function）— 源码第 81 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/trace/private/_trace.py:81`

### `_fetch`（function）— 源码第 89 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/trace/private/_trace.py:89`

### `_trace_ctx`（function）— 源码第 99 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/trace/private/_trace.py:99`

### `_route_attach`（function）— 源码第 103 行
- 职责: 把外部带进来的 trace 身份装进当前上下文（HTTP 入口/跨通道注入用）。
- 位置: `ai_new/modules/agent_common/trace/private/_trace.py:103`

### `_route_open`（function）— 源码第 114 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/trace/private/_trace.py:114`

### `_route_close`（function）— 源码第 135 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/trace/private/_trace.py:135`

### `_sampled`（function）— 源码第 159 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/trace/private/_trace.py:159`

### `_read_day`（function）— 源码第 168 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/trace/private/_trace.py:168`

### `_route_get`（function）— 源码第 194 行
- 职责: 按 trace 读回整棵树：先拿 span 清单，再由前端/调用方按 parent 组装。
- 位置: `ai_new/modules/agent_common/trace/private/_trace.py:194`

### `_route_list`（function）— 源码第 214 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/trace/private/_trace.py:214`

### `_route_slow`（function）— 源码第 239 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/trace/private/_trace.py:239`

### `_route_recent`（function）— 源码第 280 行
- 职责: 最近的 span 流（按开始时间倒序）：name 前缀过滤，供运行记录这类"系统做了什么"的呈现。
- 位置: `ai_new/modules/agent_common/trace/private/_trace.py:280`

### `setup`（function）— 源码第 293 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/trace/private/_trace.py:293`
