---
source: scripts/compact_sessions.py
hash: 1633a7874bcb3408673056dbf3933948cc1133b809208644af2a36ff32e8f2a4
symbols:
- _policy
- _pointer
- _plan
- _dump
- _write
- main
generated: gen_docs.py v1
updated_at: '2026-12-06T20:52:45'
---

# compact_sessions.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

存量会话瘦身：把旧版内联的上游报文导出到 wire 旁路，再换成指针；随后切分活跃段/冷存档。

## 符号

### `_policy`（function）— 源码第 48 行
- 职责: keep/max_bytes/路径模板都取配置默认值；命令行只做显式覆盖。
- 位置: `scripts/compact_sessions.py:48`

### `_pointer`（function）— 源码第 64 行
- 职责: （无 docstring）
- 位置: `scripts/compact_sessions.py:64`

### `_plan`（function）— 源码第 73 行
- 职责: 算一份会话文件的迁移计划：导出哪些行、记录怎么写、要不要切冷段。
- 位置: `scripts/compact_sessions.py:73`

### `_dump`（function）— 源码第 114 行
- 职责: （无 docstring）
- 位置: `scripts/compact_sessions.py:114`

### `_write`（function）— 源码第 118 行
- 职责: （无 docstring）
- 位置: `scripts/compact_sessions.py:118`

### `main`（function）— 源码第 124 行
- 职责: （无 docstring）
- 位置: `scripts/compact_sessions.py:124`
