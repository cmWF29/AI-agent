---
source: scripts/gate_design_docs.py
hash: f88d8db21c8cca4917f949cc2f65097bf6910b9f63225c0b1f6d12d8c8a0033c
symbols:
- runtime_modules
- doc_path
- stale_thresholds
- problems
- write_baseline
- self_test
- main
generated: gen_docs.py v1
updated_at: '2026-12-09T20:15:47'
---

# gate_design_docs.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

设计文档门禁：镜像文档只能当索引，设计必须落在 docs/design/ 且不许是摘要。

## 符号

### `runtime_modules`（function）— 源码第 41 行
- 职责: 模块清单从审计入口取，避免手抄第二份。
- 位置: `scripts/gate_design_docs.py:41`

### `doc_path`（function）— 源码第 50 行
- 职责: （无 docstring）
- 位置: `scripts/gate_design_docs.py:50`

### `stale_thresholds`（function）— 源码第 57 行
- 职责: 覆盖率门槛只有一个来源（scripts/coverage.json = 100%）。散落的旧数字会让人以为门槛降过。
- 位置: `scripts/gate_design_docs.py:57`

### `problems`（function）— 源码第 72 行
- 职责: （无 docstring）
- 位置: `scripts/gate_design_docs.py:72`

### `write_baseline`（function）— 源码第 119 行
- 职责: （无 docstring）
- 位置: `scripts/gate_design_docs.py:119`

### `self_test`（function）— 源码第 129 行
- 职责: 反例：缺一节的设计文档必须被抓住；正常文档不误判。
- 位置: `scripts/gate_design_docs.py:129`

### `main`（function）— 源码第 150 行
- 职责: （无 docstring）
- 位置: `scripts/gate_design_docs.py:150`
