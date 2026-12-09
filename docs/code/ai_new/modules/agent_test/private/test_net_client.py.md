---
source: ai_new/modules/agent_test/private/test_net_client.py
hash: a20fb3ac2ca63d8d2a4e84023ec7428eb4d4473b77b6341f0095635cb42c5246
symbols:
- __init__
- readline
- readexactly
- read
- __init__
- readline
- readexactly
- __init__
- write
- drain
- close
- wait_closed
- __init__
- call
- __init__
- stream_put
- __init__
- test_helpers
- test_status_and_body
- test_arequest_validation_and_success
- test_arequest_retry_and_close_error
- test_stream
- test_stream_chunked_boundary
- test_stream_bad_json_and_retry
- test_stream_retry_is_suppressed_after_connect
- test_sync_wrappers
- test_stream_http_error_body_read_not_sse
- test_stream_5xx_retried_then_recovers
- test_stream_5xx_exhausted_returns_http_code
- test_status_read_timeout_is_bounded
- test_error_text
- test_setup_and_routes
- test_module_wrappers_delegate
generated: gen_docs.py v1
updated_at: '2026-11-26T00:01:32'
---

# test_net_client.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

HTTP 出站：URL/报文归一、状态行、chunked、重试与 SSE 增量。

## 符号

### `__init__`（method）— 源码第 16 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_net_client.py:16`

### `readline`（method）— 源码第 20 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_net_client.py:20`

### `readexactly`（method）— 源码第 23 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_net_client.py:23`

### `read`（method）— 源码第 27 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_net_client.py:27`

### `__init__`（method）— 源码第 34 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_net_client.py:34`

### `readline`（method）— 源码第 38 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_net_client.py:38`

### `readexactly`（method）— 源码第 41 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_net_client.py:41`

### `__init__`（method）— 源码第 49 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_net_client.py:49`

### `write`（method）— 源码第 54 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_net_client.py:54`

### `drain`（method）— 源码第 57 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_net_client.py:57`

### `close`（method）— 源码第 60 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_net_client.py:60`

### `wait_closed`（method）— 源码第 65 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_net_client.py:65`

### `__init__`（method）— 源码第 70 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_net_client.py:70`

### `call`（method）— 源码第 75 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_net_client.py:75`

### `__init__`（method）— 源码第 83 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_net_client.py:83`

### `stream_put`（method）— 源码第 86 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_net_client.py:86`

### `__init__`（method）— 源码第 91 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_net_client.py:91`

### `test_helpers`（method）— 源码第 97 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_net_client.py:97`

### `test_status_and_body`（method）— 源码第 117 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_net_client.py:117`

### `test_arequest_validation_and_success`（method）— 源码第 134 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_net_client.py:134`

### `test_arequest_retry_and_close_error`（method）— 源码第 148 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_net_client.py:148`

### `test_stream`（method）— 源码第 170 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_net_client.py:170`

### `test_stream_chunked_boundary`（method）— 源码第 201 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_net_client.py:201`

### `test_stream_bad_json_and_retry`（method）— 源码第 222 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_net_client.py:222`

### `test_stream_retry_is_suppressed_after_connect`（method）— 源码第 244 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_net_client.py:244`

### `test_sync_wrappers`（method）— 源码第 256 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_net_client.py:256`

### `test_stream_http_error_body_read_not_sse`（method）— 源码第 276 行
- 职责: 4xx 的 JSON 错误体不是 SSE：整段读出返回失败，不能当空流回成功。
- 位置: `ai_new/modules/agent_test/private/test_net_client.py:276`

### `test_stream_5xx_retried_then_recovers`（method）— 源码第 290 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_net_client.py:290`

### `test_stream_5xx_exhausted_returns_http_code`（method）— 源码第 308 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_net_client.py:308`

### `test_status_read_timeout_is_bounded`（method）— 源码第 316 行
- 职责: 上游只连不答：状态行读取必须有总时限，否则整轮永久挂住。
- 位置: `ai_new/modules/agent_test/private/test_net_client.py:316`

### `test_error_text`（method）— 源码第 331 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_net_client.py:331`

### `test_setup_and_routes`（method）— 源码第 337 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_net_client.py:337`

### `test_module_wrappers_delegate`（method）— 源码第 358 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_net_client.py:358`
