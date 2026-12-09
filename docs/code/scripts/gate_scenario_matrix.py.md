---
source: scripts/gate_scenario_matrix.py
hash: 3a7988edebe9f1a1c64ebd8e3c0c7ae15b70d566bec11bad8c8bdeb0cec224f4
symbols:
- coverage
- lost_columns
- main
generated: gen_docs.py v1
updated_at: '2026-12-09T19:14:31'
---

# gate_scenario_matrix.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

场景矩阵门禁：六列（正常/并发/异常/恢复/弹性部署/云化多节点）只看回归，不假装债已还清。

## 符号

### `coverage`（function）— 源码第 37 行
- 职责: 列 → 被覆盖的需求集合；只有带标签的能力/用例算覆盖，正常列默认全量。
- 位置: `scripts/gate_scenario_matrix.py:37`

### `lost_columns`（function）— 源码第 57 行
- 职责: 基线里有、现在没有的覆盖，按列归组；空 dict 才是合格。
- 位置: `scripts/gate_scenario_matrix.py:57`

### `main`（function）— 源码第 67 行
- 职责: （无 docstring）
- 位置: `scripts/gate_scenario_matrix.py:67`
