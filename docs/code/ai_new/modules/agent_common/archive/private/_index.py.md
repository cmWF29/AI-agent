---
source: ai_new/modules/agent_common/archive/private/_index.py
hash: de2b1dc048db44f62fc8ebcf29969fe1920db60dc941bbce90f696b639a731b3
symbols:
- _empty
- load
- save
- upsert
- get
- all_records
- remove
- query
- stats
- _ratio
- archived_summary
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:21'
---

# _index.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_common-archive.md 尚未写，按 docs/design/README.md 模板补）

## 概览

压缩索引：原大小 / 压缩后大小 / 算法 / 时间 / 校验和台账。

## 符号

### `_empty`（function）— 源码第 16 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/archive/private/_index.py:16`

### `load`（function）— 源码第 20 行
- 职责: 读索引；文件缺失 / 损坏时按空台账收口，不把坏盘静默当成空库之外的状态。
- 位置: `ai_new/modules/agent_common/archive/private/_index.py:20`

### `save`（function）— 源码第 35 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/archive/private/_index.py:35`

### `upsert`（function）— 源码第 40 行
- 职责: 登记一条压缩记录；返回写入后的整份索引。
- 位置: `ai_new/modules/agent_common/archive/private/_index.py:40`

### `get`（function）— 源码第 48 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/archive/private/_index.py:48`

### `all_records`（function）— 源码第 52 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/archive/private/_index.py:52`

### `remove`（function）— 源码第 56 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/archive/private/_index.py:56`

### `query`（function）— 源码第 63 行
- 职责: 只读查询：按类别 / 年龄过滤，按压缩时间倒序，截断 limit。
- 位置: `ai_new/modules/agent_common/archive/private/_index.py:63`

### `stats`（function）— 源码第 85 行
- 职责: 聚合观测：条数、原始 / 压缩字节、节省空间、按类别拆分。
- 位置: `ai_new/modules/agent_common/archive/private/_index.py:85`

### `_ratio`（function）— 源码第 110 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/archive/private/_index.py:110`

### `archived_summary`（function）— 源码第 114 行
- 职责: 已压缩条目台账汇总：只统计 ``archived``，raw 候选不计入压缩量。
- 位置: `ai_new/modules/agent_common/archive/private/_index.py:114`
