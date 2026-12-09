---
source: ai_new/modules/agent_common/archive/__init__.py
hash: ed759525dcc4f50755f8989d7a92685be648d1e5822b23bc256da4626f3b75d8
symbols:
- _resolve_abs
- setup
- _route_scan
- _route_compress
- _route_stats
- _route_metrics
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:21'
---

# __init__.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_common-archive.md 尚未写，按 docs/design/README.md 模板补）

## 概览

存储治理模块：冷数据自动压缩归档 + 按需动态解压。

## 符号

### `_resolve_abs`（function）— 源码第 13 行
- 职责: 内部解析出口按平台 RPC 约定收 (ctx, payload)，转发到引擎的绝对路径签名。
- 位置: `ai_new/modules/agent_common/archive/__init__.py:13`

### `setup`（function）— 源码第 18 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/archive/__init__.py:18`

### `_route_scan`（function）— 源码第 36 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/archive/__init__.py:36`

### `_route_compress`（function）— 源码第 40 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/archive/__init__.py:40`

### `_route_stats`（function）— 源码第 44 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/archive/__init__.py:44`

### `_route_metrics`（function）— 源码第 48 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/archive/__init__.py:48`
