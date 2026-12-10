---
source: scripts/analyze_demand_scenes.py
hash: bb50a86ed7f9d1954fd2a542e80297256cda03b0fa608af64d05288c059d16b5
symbols:
- api_routes
- _gets
- analyse
- build
- render
- main
generated: gen_docs.py v1
updated_at: '2026-12-10T11:55:31'
---

# analyze_demand_scenes.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

逐需求场景分析：把 205 条需求各自的入口、消费字段、写原语摊开，推出六场景的口径。

## 符号

### `api_routes`（function）— 源码第 49 行
- 职责: （无 docstring）
- 位置: `scripts/analyze_demand_scenes.py:49`

### `_gets`（function）— 源码第 58 行
- 职责: 收集 with 里所有 `get: input.X` 的字段名。
- 位置: `scripts/analyze_demand_scenes.py:58`

### `analyse`（function）— 源码第 73 行
- 职责: （无 docstring）
- 位置: `scripts/analyze_demand_scenes.py:73`

### `build`（function）— 源码第 178 行
- 职责: （无 docstring）
- 位置: `scripts/analyze_demand_scenes.py:178`

### `render`（function）— 源码第 188 行
- 职责: （无 docstring）
- 位置: `scripts/analyze_demand_scenes.py:188`

### `main`（function）— 源码第 199 行
- 职责: （无 docstring）
- 位置: `scripts/analyze_demand_scenes.py:199`
