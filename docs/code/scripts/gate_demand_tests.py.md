---
source: scripts/gate_demand_tests.py
hash: 28d509cd89b0b26c4de823143f53de35ff4c6452be7ffd68c7d584d88068a7a2
symbols:
- _demands
- _checks
- _module_file
- _test_methods
- _method_asserts
- _bench_labels
- _case_key
- _claims
- problems
- render
- main
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:23'
---

# gate_demand_tests.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

需求 ↔ 用例语义门禁：不看“模块文件存在”，只认具体用例节点。

## 符号

### `_demands`（function）— 源码第 27 行
- 职责: （无 docstring）
- 位置: `scripts/gate_demand_tests.py:27`

### `_checks`（function）— 源码第 36 行
- 职责: （无 docstring）
- 位置: `scripts/gate_demand_tests.py:36`

### `_module_file`（function）— 源码第 40 行
- 职责: （无 docstring）
- 位置: `scripts/gate_demand_tests.py:40`

### `_test_methods`（function）— 源码第 49 行
- 职责: （无 docstring）
- 位置: `scripts/gate_demand_tests.py:49`

### `_method_asserts`（function）— 源码第 55 行
- 职责: 测试方法内必须真有断言，不能只留一个同名空壳。
- 位置: `scripts/gate_demand_tests.py:55`

### `_bench_labels`（function）— 源码第 72 行
- 职责: 只认 bench 场景里真打印的 OK 标签，并要求每个标签前至少有一条 must 断言。
- 位置: `scripts/gate_demand_tests.py:72`

### `_case_key`（function）— 源码第 127 行
- 职责: （无 docstring）
- 位置: `scripts/gate_demand_tests.py:127`

### `_claims`（function）— 源码第 131 行
- 职责: 需求 → 覆盖它的 check 列表；covers_all 展开为全部需求。
- 位置: `scripts/gate_demand_tests.py:131`

### `problems`（function）— 源码第 151 行
- 职责: （无 docstring）
- 位置: `scripts/gate_demand_tests.py:151`

### `render`（function）— 源码第 221 行
- 职责: （无 docstring）
- 位置: `scripts/gate_demand_tests.py:221`

### `main`（function）— 源码第 249 行
- 职责: （无 docstring）
- 位置: `scripts/gate_demand_tests.py:249`
