---
source: ai_new/modules/agent_common/llm/__init__.py
hash: f8d84503f1e33a6230e2116929b9ad085c1e9b4cbd85385a03a6b67e34399864
symbols:
- setup
- _route_encode
- _route_decode_sse
- _limit
- _encode_call
- _fail
- _wire
- _route_chat
- _route_chat_stream
- encode
- decode
- decode_sse
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:22'
---

# __init__.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_common-llm.md 尚未写，按 docs/design/README.md 模板补）

## 概览

LLM 语义能力：把"对话"翻译成线上的**载荷**，再把**载荷**翻译回对话结果。

## 符号

### `setup`（function）— 源码第 15 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/llm/__init__.py:15`

### `_route_encode`（function）— 源码第 23 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/llm/__init__.py:23`

### `_route_decode_sse`（function）— 源码第 39 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/llm/__init__.py:39`

### `_limit`（function）— 源码第 43 行
- 职责: 单次模型调用读超时：调用方显式给的优先，否则读配置 llm.timeout。
- 位置: `ai_new/modules/agent_common/llm/__init__.py:43`

### `_encode_call`（function）— 源码第 55 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/llm/__init__.py:55`

### `_fail`（function）— 源码第 73 行
- 职责: 传输失败：优先透传上游错误体里的 error.code，否则回落到 net 归类码。
- 位置: `ai_new/modules/agent_common/llm/__init__.py:73`

### `_wire`（function）— 源码第 87 行
- 职责: 上游网络报文：url/头/请求体/状态/响应原文；模型名从载荷里取，别处不再猜。
- 位置: `ai_new/modules/agent_common/llm/__init__.py:87`

### `_route_chat`（function）— 源码第 98 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/llm/__init__.py:98`

### `_route_chat_stream`（function）— 源码第 119 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/llm/__init__.py:119`

### `encode`（function）— 源码第 143 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/llm/__init__.py:143`

### `decode`（function）— 源码第 147 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/llm/__init__.py:147`

### `decode_sse`（function）— 源码第 151 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/llm/__init__.py:151`
