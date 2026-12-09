---
source: scripts/gate_views.py
hash: 11eca7bad41d0c5a516952992fd0651ca364ce536e85cf1ca86392624e00ed3b
symbols:
- node_cond_selftest
- strings_of
- clause_problems
- write_demands
- acts_of
- readonly_problems
- tool_card_problems
- problems
- main
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:23'
---

# gate_views.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

视图层静态门禁（三条规则，任一不满足即失败）：

## 符号

### `node_cond_selftest`（function）— 源码第 65 行
- 职责: （无 docstring）
- 位置: `scripts/gate_views.py:65`

### `strings_of`（function）— 源码第 80 行
- 职责: 递归收集指定键上的字符串条件（含 list 里的 mapping）。
- 位置: `scripts/gate_views.py:80`

### `clause_problems`（function）— 源码第 97 行
- 职责: （无 docstring）
- 位置: `scripts/gate_views.py:97`

### `write_demands`（function）— 源码第 118 行
- 职责: （无 docstring）
- 位置: `scripts/gate_views.py:118`

### `acts_of`（function）— 源码第 128 行
- 职责: 展开视图里所有动作节点（mapping 里带 demand 的）。
- 位置: `scripts/gate_views.py:128`

### `readonly_problems`（function）— 源码第 156 行
- 职责: （无 docstring）
- 位置: `scripts/gate_views.py:156`

### `tool_card_problems`（function）— 源码第 180 行
- 职责: （无 docstring）
- 位置: `scripts/gate_views.py:180`

### `problems`（function）— 源码第 207 行
- 职责: （无 docstring）
- 位置: `scripts/gate_views.py:207`

### `main`（function）— 源码第 216 行
- 职责: （无 docstring）
- 位置: `scripts/gate_views.py:216`
