---
source: scripts/gen_demand_scenes.py
hash: 14aa202ccd730129c5756dd553241f030a01c8b82294db6e3e411146d8286cb1
symbols:
- _qualify
- _scenario_counts
- _check_scene_demands
- build
- render
- stats_of
- main
generated: gen_docs.py v1
updated_at: '2026-12-09T22:46:06'
---

# gen_demand_scenes.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

每条需求的六个场景，逐个显式声明。

## 符号

### `_qualify`（function）— 源码第 89 行
- 职责: checks.yaml 只写方法名，声明要写 module.Class.method：按 AST 反查所属类。
- 位置: `scripts/gen_demand_scenes.py:89`

### `_scenario_counts`（function）— 源码第 112 行
- 职责: （无 docstring）
- 位置: `scripts/gen_demand_scenes.py:112`

### `_check_scene_demands`（function）— 源码第 116 行
- 职责: checks.yaml 里挂了 cloud/elastic 的场景 case：这是需求级多节点证据。
- 位置: `scripts/gen_demand_scenes.py:116`

### `build`（function）— 源码第 135 行
- 职责: （无 docstring）
- 位置: `scripts/gen_demand_scenes.py:135`

### `render`（function）— 源码第 197 行
- 职责: （无 docstring）
- 位置: `scripts/gen_demand_scenes.py:197`

### `stats_of`（function）— 源码第 211 行
- 职责: （无 docstring）
- 位置: `scripts/gen_demand_scenes.py:211`

### `main`（function）— 源码第 221 行
- 职责: （无 docstring）
- 位置: `scripts/gen_demand_scenes.py:221`
