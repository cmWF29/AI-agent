---
source: scripts/gate_wiring.py
hash: cf02b453043791b71202a2640241a1e4dcce52b192d10e2f3bfa2352c4024318
symbols:
- _load
- route_inputs
- demand_calls
- form_submits
- waivers
- scan
- main
generated: gen_docs.py v1
updated_at: '2026-11-24T20:07:37'
---

# gate_wiring.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

接线门禁：表单提交 → 需求 with → API 路由 in，参数必须逐项贯通。

## 符号

### `_load`（function）— 源码第 29 行
- 职责: （无 docstring）
- 位置: `scripts/gate_wiring.py:29`

### `route_inputs`（function）— 源码第 33 行
- 职责: route -> declared input names。
- 位置: `scripts/gate_wiring.py:33`

### `demand_calls`（function）— 源码第 47 行
- 职责: demand id -> {route: set(with keys)}。
- 位置: `scripts/gate_wiring.py:47`

### `form_submits`（function）— 源码第 66 行
- 职责: (form id, demand id, form param keys)。
- 位置: `scripts/gate_wiring.py:66`

### `waivers`（function）— 源码第 81 行
- 职责: (route, param) -> reason。
- 位置: `scripts/gate_wiring.py:81`

### `scan`（function）— 源码第 96 行
- 职责: （无 docstring）
- 位置: `scripts/gate_wiring.py:96`

### `main`（function）— 源码第 136 行
- 职责: （无 docstring）
- 位置: `scripts/gate_wiring.py:136`
