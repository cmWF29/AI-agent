---
source: scripts/gate_screens.py
hash: cfed8213c2864ba7c54d89239aff5e813a6d0aff0fd55c8b3c92e1ed423ad70f
symbols:
- slug
- load
- acts_of
- derive
- problems
- main
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:23'
---

# gate_screens.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

界面状态图门禁：节点=界面状态（页面/浮层），边=具体控件点击后到达的状态。

## 符号

### `slug`（function）— 源码第 22 行
- 职责: （无 docstring）
- 位置: `scripts/gate_screens.py:22`

### `load`（function）— 源码第 27 行
- 职责: （无 docstring）
- 位置: `scripts/gate_screens.py:27`

### `acts_of`（function）— 源码第 38 行
- 职责: （无 docstring）
- 位置: `scripts/gate_screens.py:38`

### `derive`（function）— 源码第 49 行
- 职责: 返回 (nodes, edges)。与 demand_engine.screens() 同口径：页面边自动推导，壳层边显式声明。
- 位置: `scripts/gate_screens.py:49`

### `problems`（function）— 源码第 83 行
- 职责: （无 docstring）
- 位置: `scripts/gate_screens.py:83`

### `main`（function）— 源码第 144 行
- 职责: （无 docstring）
- 位置: `scripts/gate_screens.py:144`
