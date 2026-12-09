---
source: scripts/fill_demand_scenarios.py
hash: 62568041c1e4349c09a55eda5eb365030757fcfee2afaa97517923c0ac83ca12
symbols:
- _scenario_counts
- _first_call
- _existing_scenarios
- _domain_of
- _evidence_cols
- plan
- apply_row
- main
generated: gen_docs.py v1
updated_at: '2026-12-09T22:08:25'
---

# fill_demand_scenarios.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

把场景标注回填到需求：需求的场景只能来自它所属域的测试证据。

## 符号

### `_scenario_counts`（function）— 源码第 41 行
- 职责: 解析 scenarios.yaml 的 counts 段：{域: {列: 数}}。用 yaml 解析，正则容易在缩进上翻车。
- 位置: `scripts/fill_demand_scenarios.py:41`

### `_first_call`（function）— 源码第 50 行
- 职责: 需求的第一步能力：需求可能写成列表或单步，这里取文中第一个 call。
- 位置: `scripts/fill_demand_scenarios.py:50`

### `_existing_scenarios`（function）— 源码第 56 行
- 职责: （无 docstring）
- 位置: `scripts/fill_demand_scenarios.py:56`

### `_domain_of`（function）— 源码第 63 行
- 职责: 能力需求按模块映射到域；视图/通知类没有能力调用，走 http 域（它们只经 HTTP 暴露）。
- 位置: `scripts/fill_demand_scenarios.py:63`

### `_evidence_cols`（function）— 源码第 73 行
- 职责: （无 docstring）
- 位置: `scripts/fill_demand_scenarios.py:73`

### `plan`（function）— 源码第 80 行
- 职责: （无 docstring）
- 位置: `scripts/fill_demand_scenarios.py:80`

### `apply_row`（function）— 源码第 93 行
- 职责: 把场景列插进需求文本；已有 scenarios 一律保留原样（不覆盖人工判断）。
- 位置: `scripts/fill_demand_scenarios.py:93`

### `main`（function）— 源码第 105 行
- 职责: （无 docstring）
- 位置: `scripts/fill_demand_scenarios.py:105`
