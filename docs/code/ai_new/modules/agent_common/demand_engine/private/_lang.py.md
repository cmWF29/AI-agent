---
source: ai_new/modules/agent_common/demand_engine/private/_lang.py
hash: 530585842a3d17e366e94744a3725ee3a6ef65baf0e5800a2cc32bb836c7e783
symbols:
- is_expr
- eval_expr
- _get
- routes_of
- run
- arun
- _run_list
- _arun_list
- _mark
- _run_one
- _arun_one
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:22'
---

# _lang.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：docs/design/agent_common-demand_engine.md

## 概览

需求语言：表达式 + 语句 + 解释器。

## 符号

### `is_expr`（function）— 源码第 33 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/demand_engine/private/_lang.py:33`

### `eval_expr`（function）— 源码第 37 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/demand_engine/private/_lang.py:37`

### `_get`（function）— 源码第 59 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/demand_engine/private/_lang.py:59`

### `routes_of`（function）— 源码第 74 行
- 职责: 语句树里所有的服务调用（给静态分析和可见性用）。
- 位置: `ai_new/modules/agent_common/demand_engine/private/_lang.py:74`

### `run`（function）— 源码第 90 行
- 职责: 同步轨：顺序跑语句树；`when`/`foreach` 是显式编排，不再藏进模块。
- 位置: `ai_new/modules/agent_common/demand_engine/private/_lang.py:90`

### `arun`（function）— 源码第 99 行
- 职责: 异步轨：与同步轨同一套语句语义。
- 位置: `ai_new/modules/agent_common/demand_engine/private/_lang.py:99`

### `_run_list`（function）— 源码第 108 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/demand_engine/private/_lang.py:108`

### `_arun_list`（function）— 源码第 156 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/demand_engine/private/_lang.py:156`

### `_mark`（function）— 源码第 204 行
- 职责: 记录一条调用：业务失败（ok:false）必须被识别，后续顺序语句随即终止。
- 位置: `ai_new/modules/agent_common/demand_engine/private/_lang.py:204`

### `_run_one`（function）— 源码第 218 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/demand_engine/private/_lang.py:218`

### `_arun_one`（function）— 源码第 254 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/demand_engine/private/_lang.py:254`
