---
source: ai_new/modules/agent_common/memory/__init__.py
hash: ec76da4f1d49b969055c644fbb4e95a48b510f15b462db60e1e8533e1457a35c
symbols:
- _strip
- _encoded
- _route_compress
- setup
generated: gen_docs.py v1
updated_at: '2026-12-04T02:36:51'
---

# __init__.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_common-memory.md 尚未写，按 docs/design/README.md 模板补）

## 概览

工作记忆：独立压缩者的落点，业务角色只读结构化记忆，不感知压缩过程。

## 符号

### `_strip`（function）— 源码第 8 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/memory/__init__.py:8`

### `_encoded`（function）— 源码第 28 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/memory/__init__.py:28`

### `_route_compress`（function）— 源码第 36 行
- 职责: 一轮一压：源轮次全量进压缩者，输出合并 previous 后的完整工作记忆；失败走确定性兜底。
- 位置: `ai_new/modules/agent_common/memory/__init__.py:36`

### `setup`（function）— 源码第 96 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/memory/__init__.py:96`
