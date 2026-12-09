---
source: scripts/gate_demand_scenes.py
hash: 5729425517d81d7c65d712e44320836f1c8cc337050f5de231b7ee4dbbd1ebbe
symbols:
- _demands
- __init__
- _classes
- has
- _scene_registry
- _by_demand
- _domain_evidence
- problems
- main
generated: gen_docs.py v1
updated_at: '2026-12-09T22:46:06'
---

# gate_demand_scenes.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

每条需求的六场景声明门禁：格子必须齐、证据必须真、na 不许藏债。

## 符号

### `_demands`（function）— 源码第 50 行
- 职责: （无 docstring）
- 位置: `scripts/gate_demand_scenes.py:50`

### `__init__`（method）— 源码第 66 行
- 职责: （无 docstring）
- 位置: `scripts/gate_demand_scenes.py:66`

### `_classes`（method）— 源码第 69 行
- 职责: （无 docstring）
- 位置: `scripts/gate_demand_scenes.py:69`

### `has`（method）— 源码第 84 行
- 职责: ref = "module.Class.method"；返回 (ok, reason)。
- 位置: `scripts/gate_demand_scenes.py:84`

### `_scene_registry`（function）— 源码第 97 行
- 职责: 每个场景"被登记为证据"的用例白名单。
- 位置: `scripts/gate_demand_scenes.py:97`

### `_by_demand`（function）— 源码第 121 行
- 职责: checks.yaml 里按需求点名的 cloud/elastic 用例：{(demand, col): [ref]}。
- 位置: `scripts/gate_demand_scenes.py:121`

### `_domain_evidence`（function）— 源码第 138 行
- 职责: （无 docstring）
- 位置: `scripts/gate_demand_scenes.py:138`

### `problems`（function）— 源码第 143 行
- 职责: （无 docstring）
- 位置: `scripts/gate_demand_scenes.py:143`

### `main`（function）— 源码第 224 行
- 职责: （无 docstring）
- 位置: `scripts/gate_demand_scenes.py:224`
