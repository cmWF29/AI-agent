---
source: scripts/ui_inventory.py
hash: 1399b8c413401e5ca698c1ed5db75fa9c112c5abaefa2eae9518c3e83d3bf699
symbols:
- _sig_payload
- source_sig
- slug
- load_spec
- machine_of
- collect
- first
- main
- asyncio_run
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:23'
---

# ui_inventory.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

可点实例清单：把页面上出现的每一个可点元素都登记成带状态机的一条记录。

## 符号

### `_sig_payload`（function）— 源码第 38 行
- 职责: 签名只取"决定可点 DOM"的部分：视图需求取 view 段，其余源码整文件。
- 位置: `scripts/ui_inventory.py:38`

### `source_sig`（function）— 源码第 51 行
- 职责: （无 docstring）
- 位置: `scripts/ui_inventory.py:51`

### `slug`（function）— 源码第 66 行
- 职责: （无 docstring）
- 位置: `scripts/ui_inventory.py:66`

### `load_spec`（function）— 源码第 72 行
- 职责: （无 docstring）
- 位置: `scripts/ui_inventory.py:72`

### `machine_of`（function）— 源码第 106 行
- 职责: 每条记录自己的状态机：控件登记过就用登记的，没有就按点击种类给默认。
- 位置: `scripts/ui_inventory.py:106`

### `collect`（function）— 源码第 121 行
- 职责: （无 docstring）
- 位置: `scripts/ui_inventory.py:121`

### `first`（function）— 源码第 150 行
- 职责: 取一条真实数据的标识，让详情页也进清点范围。
- 位置: `scripts/ui_inventory.py:150`

### `main`（function）— 源码第 174 行
- 职责: （无 docstring）
- 位置: `scripts/ui_inventory.py:174`

### `asyncio_run`（function）— 源码第 232 行
- 职责: （无 docstring）
- 位置: `scripts/ui_inventory.py:232`
