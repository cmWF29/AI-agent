---
source: scripts/gate_diff_coverage.py
hash: e740d3870e1b28448021d098484bf9a03743b997010b13cae49e12577ff1ead3
symbols:
- _load_min
- _resolve_base
- _diff
- _added_lines
- _coverage_lines
- evaluate
- main
generated: gen_docs.py v1
updated_at: '2026-11-25T03:45:03'
---

# gate_diff_coverage.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

改动行覆盖率门禁：本轮新增/修改过的产品代码行，必须有 90% 被用例执行。

## 符号

### `_load_min`（function）— 源码第 33 行
- 职责: （无 docstring）
- 位置: `scripts/gate_diff_coverage.py:33`

### `_resolve_base`（function）— 源码第 42 行
- 职责: （无 docstring）
- 位置: `scripts/gate_diff_coverage.py:42`

### `_diff`（function）— 源码第 55 行
- 职责: （无 docstring）
- 位置: `scripts/gate_diff_coverage.py:55`

### `_added_lines`（function）— 源码第 64 行
- 职责: 从 unified=0 diff 里取新增行号；跳过空行与注释，可执行性交给 coverage 判定。
- 位置: `scripts/gate_diff_coverage.py:64`

### `_coverage_lines`（function）— 源码第 100 行
- 职责: （无 docstring）
- 位置: `scripts/gate_diff_coverage.py:100`

### `evaluate`（function）— 源码第 109 行
- 职责: 按改动行与实际执行行算覆盖率；0 行可执行视为通过，阈值判定独立可测。
- 位置: `scripts/gate_diff_coverage.py:109`

### `main`（function）— 源码第 138 行
- 职责: （无 docstring）
- 位置: `scripts/gate_diff_coverage.py:138`
