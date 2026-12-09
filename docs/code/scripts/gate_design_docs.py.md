---
source: scripts/gate_design_docs.py
hash: 6cd002306ab2dc954587c4d852516483fb05731d636856f09df05420e2397327
symbols:
- runtime_modules
- doc_path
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

### `runtime_modules`（function）— 源码第 40 行
- 职责: 模块清单从审计入口取，避免手抄第二份。
- 位置: `scripts/gate_design_docs.py:40`

### `doc_path`（function）— 源码第 49 行
- 职责: （无 docstring）
- 位置: `scripts/gate_design_docs.py:49`

### `problems`（function）— 源码第 53 行
- 职责: （无 docstring）
- 位置: `scripts/gate_design_docs.py:53`

### `write_baseline`（function）— 源码第 96 行
- 职责: （无 docstring）
- 位置: `scripts/gate_design_docs.py:96`

### `self_test`（function）— 源码第 106 行
- 职责: 反例：缺一节的设计文档必须被抓住；正常文档不误判。
- 位置: `scripts/gate_design_docs.py:106`

### `main`（function）— 源码第 127 行
- 职责: （无 docstring）
- 位置: `scripts/gate_design_docs.py:127`
