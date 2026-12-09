---
source: scripts/migrate_taxonomy.py
hash: f9ec148aad1f41269d095ca0b59f4e805ceed75fffe161fc908a440715aa79f2
symbols:
- _iso
- _rel
- _load_yaml
- _load_index
- _dump_index
- _upsert
- _load_tickets
- _parse_artifacts
- _parse_knowledge
- _iter_md
- plan
- main
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:23'
---

# migrate_taxonomy.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

历史数据归类整改：知识 / 文档 / 日志三分，并回填各模块统一索引清单。

## 符号

### `_iso`（function）— 源码第 46 行
- 职责: （无 docstring）
- 位置: `scripts/migrate_taxonomy.py:46`

### `_rel`（function）— 源码第 50 行
- 职责: （无 docstring）
- 位置: `scripts/migrate_taxonomy.py:50`

### `_load_yaml`（function）— 源码第 54 行
- 职责: （无 docstring）
- 位置: `scripts/migrate_taxonomy.py:54`

### `_load_index`（function）— 源码第 62 行
- 职责: （无 docstring）
- 位置: `scripts/migrate_taxonomy.py:62`

### `_dump_index`（function）— 源码第 68 行
- 职责: （无 docstring）
- 位置: `scripts/migrate_taxonomy.py:68`

### `_upsert`（function）— 源码第 75 行
- 职责: （无 docstring）
- 位置: `scripts/migrate_taxonomy.py:75`

### `_load_tickets`（function）— 源码第 92 行
- 职责: 工单档案：id(小写) → {id, project, title}，供工单层条目回填项目归属。
- 位置: `scripts/migrate_taxonomy.py:92`

### `_parse_artifacts`（function）— 源码第 116 行
- 职责: artifacts 路径 → layer/project/ticket。
- 位置: `scripts/migrate_taxonomy.py:116`

### `_parse_knowledge`（function）— 源码第 128 行
- 职责: knowledge 路径 → layer/project/ticket；工单层项目由工单档案回填。
- 位置: `scripts/migrate_taxonomy.py:128`

### `_iter_md`（function）— 源码第 140 行
- 职责: （无 docstring）
- 位置: `scripts/migrate_taxonomy.py:140`

### `plan`（function）— 源码第 152 行
- 职责: （无 docstring）
- 位置: `scripts/migrate_taxonomy.py:152`

### `main`（function）— 源码第 260 行
- 职责: （无 docstring）
- 位置: `scripts/migrate_taxonomy.py:260`
