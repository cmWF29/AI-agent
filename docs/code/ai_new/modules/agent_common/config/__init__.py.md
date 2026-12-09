---
source: ai_new/modules/agent_common/config/__init__.py
hash: 28477d722233a37224a5256a94974b89e81e85ace27094a4be64ec014c445e7a
symbols:
- setup
- get
- set_value
- redacted
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:21'
---

# __init__.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_common-config.md 尚未写，按 docs/design/README.md 模板补）

## 概览

配置模块：只做配置的读取、合并、落盘。无任何业务。

## 符号

### `setup`（function）— 源码第 6 行
- 职责: 装配入口：把默认配置和用户配置合并进 ctx.cfg。
- 位置: `ai_new/modules/agent_common/config/__init__.py:6`

### `get`（function）— 源码第 10 行
- 职责: 按点号路径读配置。
- 位置: `ai_new/modules/agent_common/config/__init__.py:10`

### `set_value`（function）— 源码第 14 行
- 职责: 按点号路径写配置，持久化到 data/config.json。
- 位置: `ai_new/modules/agent_common/config/__init__.py:14`

### `redacted`（function）— 源码第 18 行
- 职责: 返回脱敏后的配置视图（key 里含 token/password/key 的字段打码）。
- 位置: `ai_new/modules/agent_common/config/__init__.py:18`
