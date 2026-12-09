---
source: ai_new/modules/agent_common/archive/private/_cache.py
hash: a2732e5f2c1b10a72b95ec0f83d7ca51c0c06311e6f4f1dabc6484b12269e5a4
symbols:
- __init__
- get
- put
- _evict
- _over_capacity
- _refresh_stats
- stats
- capacity
- configure
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:21'
---

# _cache.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_common-archive.md 尚未写，按 docs/design/README.md 模板补）

## 概览

解压缓存：内存字节上限 + 条目上限 + LRU 淘汰。

## 符号

### `__init__`（method）— 源码第 13 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/archive/private/_cache.py:13`

### `get`（method）— 源码第 22 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/archive/private/_cache.py:22`

### `put`（method）— 源码第 39 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/archive/private/_cache.py:39`

### `_evict`（method）— 源码第 50 行
- 职责: 按 LRU 淘汰到两条上限之内；调用方持锁。
- 位置: `ai_new/modules/agent_common/archive/private/_cache.py:50`

### `_over_capacity`（method）— 源码第 57 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/archive/private/_cache.py:57`

### `_refresh_stats`（method）— 源码第 64 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/archive/private/_cache.py:64`

### `stats`（method）— 源码第 68 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/archive/private/_cache.py:68`

### `capacity`（method）— 源码第 72 行
- 职责: 容量档位上报：条目上限与字节上限，供观测面展示命中率分母。
- 位置: `ai_new/modules/agent_common/archive/private/_cache.py:72`

### `configure`（method）— 源码第 77 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/archive/private/_cache.py:77`
