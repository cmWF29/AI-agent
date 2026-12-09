---
source: scripts/gate_demand_lifecycle.py
hash: a2b316c2f60033f04bb18f093a45e8bc5d8de397387e5387ab9060f47004b856
symbols:
- _load
- _demands
- entry_demands
- _hook_evidence
- scan
- self_test
- main
generated: gen_docs.py v1
updated_at: '2026-11-27T11:01:19'
---

# gate_demand_lifecycle.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

需求生命周期门禁：入口写需求必须声明"做完没有"，异步交接必须有消费者。

## 符号

### `_load`（function）— 源码第 34 行
- 职责: （无 docstring）
- 位置: `scripts/gate_demand_lifecycle.py:34`

### `_demands`（function）— 源码第 38 行
- 职责: （无 docstring）
- 位置: `scripts/gate_demand_lifecycle.py:38`

### `entry_demands`（function）— 源码第 46 行
- 职责: 视图真正能触发的写需求：表单 submit + composer submit。
- 位置: `scripts/gate_demand_lifecycle.py:46`

### `_hook_evidence`（function）— 源码第 64 行
- 职责: event -> {'point': [file], 'emit': [file]}，只看生产代码。
- 位置: `scripts/gate_demand_lifecycle.py:64`

### `scan`（function）— 源码第 97 行
- 职责: （无 docstring）
- 位置: `scripts/gate_demand_lifecycle.py:97`

### `self_test`（function）— 源码第 153 行
- 职责: 三态自检：缺 completion、完整链路、消费者被删。样本必须落在 scan() 真实读取的路径下，
- 位置: `scripts/gate_demand_lifecycle.py:153`

### `main`（function）— 源码第 193 行
- 职责: （无 docstring）
- 位置: `scripts/gate_demand_lifecycle.py:193`
