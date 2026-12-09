---
source: ai_new/modules/agent_common/archive/private/_metrics.py
hash: d57b9fd3126d2a7c7b772810f267d983d3d7e2f17da56e4d356816c3887e5109
symbols:
- _percentile
- __init__
- record
- configure
- snapshot
generated: gen_docs.py v1
updated_at: '2026-11-23T09:13:13'
---

# _metrics.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_common-archive.md 尚未写，按 docs/design/README.md 模板补）

## 概览

解压时延观测：进程内环形样本 + 真实分位统计。

## 符号

### `_percentile`（function）— 源码第 19 行
- 职责: 最近秩分位：ordered 已升序；空表返回 0。
- 位置: `ai_new/modules/agent_common/archive/private/_metrics.py:19`

### `__init__`（method）— 源码第 30 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/archive/private/_metrics.py:30`

### `record`（method）— 源码第 35 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/archive/private/_metrics.py:35`

### `configure`（method）— 源码第 41 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/archive/private/_metrics.py:41`

### `snapshot`（method）— 源码第 50 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/archive/private/_metrics.py:50`
