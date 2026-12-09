---
source: scripts/gate_demand_scenes.py
hash: 533098c59d4cad8997470bfe51199e36f7fbb1664b4bc1018d6f3680a5602130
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

### `_demands`（function）— 源码第 47 行
- 职责: （无 docstring）
- 位置: `scripts/gate_demand_scenes.py:47`

### `__init__`（method）— 源码第 63 行
- 职责: （无 docstring）
- 位置: `scripts/gate_demand_scenes.py:63`

### `_classes`（method）— 源码第 66 行
- 职责: （无 docstring）
- 位置: `scripts/gate_demand_scenes.py:66`

### `has`（method）— 源码第 81 行
- 职责: ref = "module.Class.method"；返回 (ok, reason)。
- 位置: `scripts/gate_demand_scenes.py:81`

### `_scene_registry`（function）— 源码第 94 行
- 职责: 每个场景"被登记为证据"的用例白名单。
- 位置: `scripts/gate_demand_scenes.py:94`

### `_by_demand`（function）— 源码第 118 行
- 职责: checks.yaml 里按需求点名的 cloud/elastic 用例：{(demand, col): [ref]}。
- 位置: `scripts/gate_demand_scenes.py:118`

### `_domain_evidence`（function）— 源码第 135 行
- 职责: （无 docstring）
- 位置: `scripts/gate_demand_scenes.py:135`

### `problems`（function）— 源码第 140 行
- 职责: （无 docstring）
- 位置: `scripts/gate_demand_scenes.py:140`

### `main`（function）— 源码第 219 行
- 职责: （无 docstring）
- 位置: `scripts/gate_demand_scenes.py:219`
