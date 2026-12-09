---
source: ai_new/modules/agent_common/demand_engine/private/_effects.py
hash: 76083a10c52e87712f2d6d073d4dd0be1f81715e2b9ee645dab4dc6b48b2c19e
symbols:
- _kind_list
- check
generated: gen_docs.py v1
updated_at: '2026-11-30T00:39:18'
---

# _effects.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：docs/design/agent_common-demand_engine.md

## 概览

需求落盘契约：一条需求必须显式声明它拥有哪些落盘副作用。

## 符号

### `_kind_list`（function）— 源码第 24 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/demand_engine/private/_effects.py:24`

### `check`（function）— 源码第 34 行
- 职责: 校验 effect 串是否完全落在需求声明的所有权内。
- 位置: `ai_new/modules/agent_common/demand_engine/private/_effects.py:34`
