---
source: ai_new/modules/agent_test/private/test_http_poweroff.py
hash: 41eafd457a501eacb81b6f72dcbfc1e01663691b7f08ca6d6ce1b0ea009f300a
symbols:
- _live
- _request
- setUpClass
- tearDownClass
- test_live_and_ready_are_served
- test_half_sent_request_header_does_not_take_server_down
- test_half_sent_body_is_rejected_but_server_survives
- test_client_gone_mid_stream_is_survived
- test_restart_on_same_port_serves_again
generated: gen_docs.py v1
updated_at: '2026-12-09T22:08:23'
---

# test_http_poweroff.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

HTTP 层的下电与恢复：断在半截的请求、断流、服务重启。

## 符号

### `_live`（function）— 源码第 22 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_poweroff.py:22`

### `_request`（function）— 源码第 33 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_poweroff.py:33`

### `setUpClass`（method）— 源码第 45 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_poweroff.py:45`

### `tearDownClass`（method）— 源码第 52 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_poweroff.py:52`

### `test_live_and_ready_are_served`（method）— 源码第 58 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_poweroff.py:58`

### `test_half_sent_request_header_does_not_take_server_down`（method）— 源码第 67 行
- 职责: 请求行发一半就断：服务端应丢弃这次连接，不是把主线一起断掉。
- 位置: `ai_new/modules/agent_test/private/test_http_poweroff.py:67`

### `test_half_sent_body_is_rejected_but_server_survives`（method）— 源码第 75 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_poweroff.py:75`

### `test_client_gone_mid_stream_is_survived`（method）— 源码第 83 行
- 职责: SSE 推到一半客户端断开：连接层异常不许冒到主线程。
- 位置: `ai_new/modules/agent_test/private/test_http_poweroff.py:83`

### `test_restart_on_same_port_serves_again`（method）— 源码第 101 行
- 职责: 重启后同一端口重新服务：路由与就绪探针都要回来，不能只剩空壳监听。
- 位置: `ai_new/modules/agent_test/private/test_http_poweroff.py:101`
