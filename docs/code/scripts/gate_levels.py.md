---
source: scripts/gate_levels.py
hash: 9ed19abe2bfc63d5850f8846d4b02137139c38661fbdebaa0e12f1a6cf9df6ff
symbols:
- __init__
- line
- _load
- build_universe
- _is_center_facing
- _is_node_channel
- evaluate
- _referenced_routes
- demand_gaps
- run
- _self_test
- main
generated: gen_docs.py v1
updated_at: '2026-11-23T09:13:19'
---

# gate_levels.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

4 级层级判定门禁：把"某个能力/知识要不要节点级"从人工结论变成可执行判定。

## 符号

### `__init__`（method）— 源码第 62 行
- 职责: （无 docstring）
- 位置: `scripts/gate_levels.py:62`

### `line`（method）— 源码第 67 行
- 职责: （无 docstring）
- 位置: `scripts/gate_levels.py:67`

### `_load`（function）— 源码第 71 行
- 职责: （无 docstring）
- 位置: `scripts/gate_levels.py:71`

### `build_universe`（function）— 源码第 77 行
- 职责: capability -> 来源表名。
- 位置: `scripts/gate_levels.py:77`

### `_is_center_facing`（function）— 源码第 87 行
- 职责: （无 docstring）
- 位置: `scripts/gate_levels.py:87`

### `_is_node_channel`（function）— 源码第 94 行
- 职责: （无 docstring）
- 位置: `scripts/gate_levels.py:94`

### `evaluate`（function）— 源码第 100 行
- 职责: 纯判定：输入结构化文档，返回违规列表。evidence_root 用于校验证据文件存在。
- 位置: `scripts/gate_levels.py:100`

### `_referenced_routes`（function）— 源码第 156 行
- 职责: 收集需求 do 树里 call 引用到的全部路由。
- 位置: `scripts/gate_levels.py:156`

### `demand_gaps`（function）— 源码第 169 行
- 职责: L6 报告项：层级需求挂接缺口（不判红）。
- 位置: `scripts/gate_levels.py:169`

### `run`（function）— 源码第 195 行
- 职责: （无 docstring）
- 位置: `scripts/gate_levels.py:195`

### `_self_test`（function）— 源码第 206 行
- 职责: （无 docstring）
- 位置: `scripts/gate_levels.py:206`

### `main`（function）— 源码第 286 行
- 职责: （无 docstring）
- 位置: `scripts/gate_levels.py:286`
