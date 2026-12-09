---
source: scripts/ui_inventory.py
hash: 2762059967756204374617b45eaafa488ab9280cb093edd3f551f3cdb749e98a
symbols:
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

### `source_sig`（function）— 源码第 38 行
- 职责: （无 docstring）
- 位置: `scripts/ui_inventory.py:38`

### `slug`（function）— 源码第 53 行
- 职责: （无 docstring）
- 位置: `scripts/ui_inventory.py:53`

### `load_spec`（function）— 源码第 59 行
- 职责: （无 docstring）
- 位置: `scripts/ui_inventory.py:59`

### `machine_of`（function）— 源码第 93 行
- 职责: 每条记录自己的状态机：控件登记过就用登记的，没有就按点击种类给默认。
- 位置: `scripts/ui_inventory.py:93`

### `collect`（function）— 源码第 108 行
- 职责: （无 docstring）
- 位置: `scripts/ui_inventory.py:108`

### `first`（function）— 源码第 137 行
- 职责: 取一条真实数据的标识，让详情页也进清点范围。
- 位置: `scripts/ui_inventory.py:137`

### `main`（function）— 源码第 161 行
- 职责: （无 docstring）
- 位置: `scripts/ui_inventory.py:161`

### `asyncio_run`（function）— 源码第 219 行
- 职责: （无 docstring）
- 位置: `scripts/ui_inventory.py:219`
