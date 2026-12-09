---
source: scripts/gate_coverage.py
hash: 23bf35dfcaef19fe7c0294bab5bda89ebe957bb1269e5a3da4ab11c90bbfa55e
symbols:
- _load_config
- _report
- _pct
- _module_totals
- _critical
- main
generated: gen_docs.py v1
updated_at: '2026-11-25T00:25:47'
---

# gate_coverage.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

覆盖率门禁：测试必须真的跑过，并且覆盖率达到写死的阈值。

## 符号

### `_load_config`（function）— 源码第 35 行
- 职责: （无 docstring）
- 位置: `scripts/gate_coverage.py:35`

### `_report`（function）— 源码第 44 行
- 职责: （无 docstring）
- 位置: `scripts/gate_coverage.py:44`

### `_pct`（function）— 源码第 54 行
- 职责: （无 docstring）
- 位置: `scripts/gate_coverage.py:54`

### `_module_totals`（function）— 源码第 58 行
- 职责: 按模块前缀聚合，返回 {module: {line, branch, ...}}，只统计产品代码。
- 位置: `scripts/gate_coverage.py:58`

### `_critical`（function）— 源码第 77 行
- 职责: （无 docstring）
- 位置: `scripts/gate_coverage.py:77`

### `main`（function）— 源码第 109 行
- 职责: （无 docstring）
- 位置: `scripts/gate_coverage.py:109`
