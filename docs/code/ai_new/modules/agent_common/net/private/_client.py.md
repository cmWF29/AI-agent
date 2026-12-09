---
source: ai_new/modules/agent_common/net/private/_client.py
hash: b73b69d154834bedddb72a87596404974141f5b23881b0d804870ca4cab8472e
symbols:
- _retryable
- _err_text
- _backoff
- _split_url
- _raw_body
- _build_request
- _open
- _read_status
- _read_chunked
- _read_body
- arequest
- _iter_stream_lines
- arequest_stream
- request
- request_stream
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:22'
---

# _client.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_common-net.md 尚未写，按 docs/design/README.md 模板补）

## 概览

HTTP(S) 出站实现（纯 stdlib，协程流）。失败是结果、不是异常：返回 {ok:false, error}。

## 符号

### `_retryable`（function）— 源码第 16 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/net/private/_client.py:16`

### `_err_text`（function）— 源码第 25 行
- 职责: 故障文案：超时的异常自带空字符串，直接 str() 会得到空 error，日志里查不出原因。
- 位置: `ai_new/modules/agent_common/net/private/_client.py:25`

### `_backoff`（function）— 源码第 32 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/net/private/_client.py:32`

### `_split_url`（function）— 源码第 36 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/net/private/_client.py:36`

### `_raw_body`（function）— 源码第 46 行
- 职责: 请求体归一为字节：文本按 utf-8 编码；字节/字节透传（二进制对象通道用）。
- 位置: `ai_new/modules/agent_common/net/private/_client.py:46`

### `_build_request`（function）— 源码第 55 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/net/private/_client.py:55`

### `_open`（function）— 源码第 70 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/net/private/_client.py:70`

### `_read_status`（function）— 源码第 76 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/net/private/_client.py:76`

### `_read_chunked`（function）— 源码第 92 行
- 职责: 按 HTTP/1.1 chunked 编码逐块解码，直到 0 长度块。
- 位置: `ai_new/modules/agent_common/net/private/_client.py:92`

### `_read_body`（function）— 源码第 112 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/net/private/_client.py:112`

### `arequest`（function）— 源码第 123 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/net/private/_client.py:123`

### `_iter_stream_lines`（function）— 源码第 164 行
- 职责: 按 HTTP 传输编码切出 SSE 逻辑行。
- 位置: `ai_new/modules/agent_common/net/private/_client.py:164`

### `arequest_stream`（function）— 源码第 201 行
- 职责: SSE 流式出站：逐帧读响应，正文增量推入运行期草稿槽，事件对象汇总后返回。
- 位置: `ai_new/modules/agent_common/net/private/_client.py:201`

### `request`（function）— 源码第 285 行
- 职责: 同步壳：桥接异步核心到进程级事件循环，供同步内部调用与测试直调。
- 位置: `ai_new/modules/agent_common/net/private/_client.py:285`

### `request_stream`（function）— 源码第 293 行
- 职责: 同步壳：桥接异步核心到进程级事件循环，供同步内部调用与测试直调。
- 位置: `ai_new/modules/agent_common/net/private/_client.py:293`
