---
source: ai_new/modules/agent_common/store/__init__.py
hash: 1f3d5fe1af44be29819d0107f8cc1cc16e89b2c667d3d014ff08da9eb9cbf528
symbols:
- setup
- ensure_dir
- write_text_atomic
- read_text
- write_text
- safe_id
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:22'
---

# __init__.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：docs/design/agent_common-store.md

## 概览

存储工具模块：目录、原子 JSON 读写、safe_id。无任何业务。

## 符号

### `setup`（function）— 源码第 11 行
- 职责: 装配入口：把存储面板挂到 ctx.storage，并挂上幂等台账的四个原语。
- 位置: `ai_new/modules/agent_common/store/__init__.py:11`

### `ensure_dir`（function）— 源码第 18 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/__init__.py:18`

### `write_text_atomic`（function）— 源码第 22 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/__init__.py:22`

### `read_text`（function）— 源码第 26 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/__init__.py:26`

### `write_text`（function）— 源码第 30 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/__init__.py:30`

### `safe_id`（function）— 源码第 34 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/__init__.py:34`
