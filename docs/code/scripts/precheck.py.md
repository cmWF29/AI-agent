---
source: scripts/precheck.py
hash: a971d332420fdfcf18fe7597fb1d5ba3c90d03742a165419acc7a1d24a4c8ec5
symbols:
- _say
- _guard_interpreter
- _load_static_gates
- _run
- _merge_coverage
- _run_unit_shards
- _dirty_data_check
- main
generated: gen_docs.py v1
updated_at: '2026-12-09T01:05:23'
---

# precheck.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 职责/入参出参/副作用/依赖/不变量/关联需求由人工在下方补充；生成器只提取 docstring 与符号。

## 概览

本地复算 CI 判定：与 .github/workflows/ci.yml 读同一份清单、传同一组参数。

## 符号

### `_say`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_guard_interpreter`（function）
- 职责: 解释器与依赖自检：不满足即失败，绝不降级成"跳过"。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_load_static_gates`（function）
- 职责: 从 ci.yml 解析 static 矩阵，拒绝任何本地副本。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_run`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_merge_coverage`（function）
- 职责: 把多个 coverage 数据文件合到 dest，供 gate_coverage 读取。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_run_unit_shards`（function）
- 职责: CI 的 unit job：两片、排除 test_architecture、端口错开。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_dirty_data_check`（function）
- 职责: CI api/bench job 的"产品数据零污染"：modules 下 data 不许被测试改动。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `main`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充
