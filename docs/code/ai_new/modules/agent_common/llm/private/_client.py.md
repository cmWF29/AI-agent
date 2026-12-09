---
source: ai_new/modules/agent_common/llm/private/_client.py
hash: 91785a3a50d8f268890f2d8365f8e4564b641a9a9b307adad1934d28ba410daa
symbols:
- _sanitize
- encode
- _choice
- _num
- usage_norm
- decode
- decode_sse
- wire
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:22'
---

# _client.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_common-llm.md 尚未写，按 docs/design/README.md 模板补）

## 概览

LLM 语义实现（纯计算）：标准输入 → 载荷，响应对象 → 对话结果。

## 符号

### `_sanitize`（function）— 源码第 8 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/llm/private/_client.py:8`

### `encode`（function）— 源码第 29 行
- 职责: 标准输入 → {url, headers, payload}。payload 是对象，序列化交给 codec。
- 位置: `ai_new/modules/agent_common/llm/private/_client.py:29`

### `_choice`（function）— 源码第 64 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/llm/private/_client.py:64`

### `_num`（function）— 源码第 72 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/llm/private/_client.py:72`

### `usage_norm`（function）— 源码第 79 行
- 职责: 上游 usage → 统一账目形状：{prompt/completion/total, cache_hit/cache_miss}。
- 位置: `ai_new/modules/agent_common/llm/private/_client.py:79`

### `decode`（function）— 源码第 104 行
- 职责: 响应对象 → {content, tool_calls, finish, usage}；形状不对返回 ok=False。
- 位置: `ai_new/modules/agent_common/llm/private/_client.py:104`

### `decode_sse`（function）— 源码第 130 行
- 职责: SSE 事件列表（已由 codec 解析）→ 同样的对话结果。
- 位置: `ai_new/modules/agent_common/llm/private/_client.py:130`

### `wire`（function）— 源码第 201 行
- 职责: 网络报文成形：请求体、响应原文与连接事实，密钥类头一律打码，只留可回查的东西。
- 位置: `ai_new/modules/agent_common/llm/private/_client.py:201`
