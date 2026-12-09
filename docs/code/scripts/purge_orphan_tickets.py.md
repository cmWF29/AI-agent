---
source: scripts/purge_orphan_tickets.py
hash: 1b3189f519cccce70bd55fa4a54815f1a37372d317181a51cc188d486e748054
symbols:
- _records
- _index_entries
- plan
- apply
- archive_manifest
- _print_plan
- main
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:23'
---

# purge_orphan_tickets.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

清理无项目承载的孤儿工单：登记进清单、但工单档案里查不到项目归属的工单条目与目录。

## 符号

### `_records`（function）— 源码第 36 行
- 职责: 工单档案：tid(小写) -> project；档案缺失或 project 为空都视为无承载。
- 位置: `scripts/purge_orphan_tickets.py:36`

### `_index_entries`（function）— 源码第 52 行
- 职责: （无 docstring）
- 位置: `scripts/purge_orphan_tickets.py:52`

### `plan`（function）— 源码第 60 行
- 职责: 盘点孤儿工单：不写盘。返回 {records, orphans:[{module, tids, files, dirs}]}。
- 位置: `scripts/purge_orphan_tickets.py:60`

### `apply`（function）— 源码第 106 行
- 职责: 备份后实际清理。返回执行报告；备份目录与 manifest 留档可回溯。
- 位置: `scripts/purge_orphan_tickets.py:106`

### `archive_manifest`（function）— 源码第 153 行
- 职责: 在最早的备份目录写 manifest.json，记录本轮摘除的全部条目。
- 位置: `scripts/purge_orphan_tickets.py:153`

### `_print_plan`（function）— 源码第 165 行
- 职责: （无 docstring）
- 位置: `scripts/purge_orphan_tickets.py:165`

### `main`（function）— 源码第 179 行
- 职责: （无 docstring）
- 位置: `scripts/purge_orphan_tickets.py:179`
