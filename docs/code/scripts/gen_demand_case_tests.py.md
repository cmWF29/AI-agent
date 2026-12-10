---
source: scripts/gen_demand_case_tests.py
hash: 8dcd628c60b6a70c7479e6e609bddbc797c7632059f1d0c7edb0b044f049e43b
symbols:
- scenes
- safe
- gen_cases
- gen_restart
- main
generated: gen_docs.py v1
updated_at: '2026-12-10T11:55:32'
---

# gen_demand_case_tests.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

把逐需求分析结论（demand-cases.yaml）编译成单点用例：一条需求 × 一个场景 = 一个方法。

## 符号

### `scenes`（function）— 源码第 24 行
- 职责: 场景清单只认 demand_scenes.yaml：以前这里硬编码 5 和五个类名，改场景要改代码。
- 位置: `scripts/gen_demand_case_tests.py:24`

### `safe`（function）— 源码第 319 行
- 职责: （无 docstring）
- 位置: `scripts/gen_demand_case_tests.py:319`

### `gen_cases`（function）— 源码第 323 行
- 职责: （无 docstring）
- 位置: `scripts/gen_demand_case_tests.py:323`

### `gen_restart`（function）— 源码第 448 行
- 职责: （无 docstring）
- 位置: `scripts/gen_demand_case_tests.py:448`

### `main`（function）— 源码第 455 行
- 职责: （无 docstring）
- 位置: `scripts/gen_demand_case_tests.py:455`
