---
source: scripts/precheck.py
hash: d64512c95f6a7178aed48e295f160299ad71bf29f1108d353f6658f5b826398d
symbols:
- gates
- env_problems
- run_static
- run_units
- coverage_stage
- dirty_data
- main
generated: gen_docs.py v1
updated_at: '2026-12-09T07:18:19'
---

# precheck.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 职责/入参出参/副作用/依赖/不变量/关联需求由人工在下方补充；生成器只提取 docstring 与符号。

## 概览

本地复算 CI 的唯一入口：判定口径只认 .github/workflows/ci.yml。

## 符号

### `gates`（function）
- 职责: 从 ci.yml 的 static matrix 里读出唯一的门禁清单。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `env_problems`（function）
- 职责: 环境自检：版本或依赖不满足就直接判失败，绝不静默变绿。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `run_static`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `run_units`（function）
- 职责: 两分片单测 + 合并覆盖率，口径与 ci.yml 的 unit/coverage 两个 job 对齐。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `coverage_stage`（function）
- 职责: 合并分片覆盖率后依次跑三条覆盖率门禁，与 ci.yml coverage job 一致。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `dirty_data`（function）
- 职责: 产品数据零污染：ai_new/modules 下的 data/ 不许被改动。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `main`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充
