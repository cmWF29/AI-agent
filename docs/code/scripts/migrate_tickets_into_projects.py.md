---
source: scripts/migrate_tickets_into_projects.py
hash: 64c0bc886d56e785f218e657503290dfc66d5ce6d66d838c44085ad275eba13e
symbols:
- _load
- migrate
- main
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:23'
---

# migrate_tickets_into_projects.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

工单目录从全局搬到项目内：tickets/<id>/ → projects/<project>/tickets/<id>/。

## 符号

### `_load`（function）— 源码第 16 行
- 职责: （无 docstring）
- 位置: `scripts/migrate_tickets_into_projects.py:16`

### `migrate`（function）— 源码第 23 行
- 职责: （无 docstring）
- 位置: `scripts/migrate_tickets_into_projects.py:23`

### `main`（function）— 源码第 69 行
- 职责: （无 docstring）
- 位置: `scripts/migrate_tickets_into_projects.py:69`
