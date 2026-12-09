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
> 职责/入参出参/副作用/依赖/不变量/关联需求由人工在下方补充；生成器只提取 docstring 与符号。

## 概览

场景矩阵门禁：六列（正常/并发/异常/恢复/弹性部署/云化多节点）只看回归，不假装债已还清。

## 符号

### `coverage`（function）
- 职责: 列 → 被覆盖的需求集合；只有带标签的能力/用例算覆盖，正常列默认全量。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `lost_columns`（function）
- 职责: 基线里有、现在没有的覆盖，按列归组；空 dict 才是合格。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `main`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充
