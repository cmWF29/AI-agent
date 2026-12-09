---
source: ai_new/modules/agent_test/private/test_http_server.py
hash: 8927c5726976250c3ba9e99a815c0e4f3ff7d23b2f393bfb27476f11f028a58f
symbols:
- yaml_decode
- json_encode
- yaml_encode
- yaml_encode_flow
- __init__
- asset
- __init__
- pending
- drain
- __init__
- routes
- route
- _ensure_loop
- register
- call
- __init__
- dispatch
- _conn
- test_module_setup_and_start_delegate
- setUpClass
- tearDownClass
- request
- test_public_get_and_write_route_methods
- test_post_echo_rpc_and_internal_route
- test_bad_framing_and_bad_body
- test_payload_too_large
- test_unauthorized_when_not_public
- test_modules_and_error_mapping
- test_static_etag_gzip_and_missing_asset
- test_content_negotiation_json_by_default
- test_content_negotiation_yaml_only_when_asked
- test_error_body_follows_accept
- test_sse_stream_frames_then_disconnect
- test_sse_rejections
- test_hooks_async_submit_success
- test_hooks_drain_fallback_and_swallow
- test_post_bad_path_shapes
- test_empty_body_is_empty_dict
- test_direct_login_applies_session_write
- test_peer_injection_on_login_paths
- test_console_operator_caller_injection
- test_cookie_token_and_gzip_json
- test_static_with_gate_private_but_authorized
- test_static_gzip_floor_skip
- test_setup_skips_tls_without_files
- test_tls_handshake_runs_in_worker_and_half_open_is_isolated
- __init__
- write
- flush
- _bare_handler
- test_write_failure_marks_close
- test_sse_cursor_sleeps_then_disconnect
- test_sse_write_failure_stops_item_loop
- test_sse_flush_failure_closes_connection
- test_route_broken_pipe_while_writing_ok
- test_route_error_while_writing_error_response
generated: gen_docs.py v1
updated_at: '2026-11-26T09:38:35'
---

# test_http_server.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

HTTP 服务真实链路：起 loopback 服务，用 http.client / 裸 socket 打各类分支。

## 符号

### `yaml_decode`（method）— 源码第 19 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:19`

### `json_encode`（method）— 源码第 25 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:25`

### `yaml_encode`（method）— 源码第 28 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:28`

### `yaml_encode_flow`（method）— 源码第 32 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:32`

### `__init__`（method）— 源码第 37 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:37`

### `asset`（method）— 源码第 40 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:40`

### `__init__`（method）— 源码第 47 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:47`

### `pending`（method）— 源码第 50 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:50`

### `drain`（method）— 源码第 53 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:53`

### `__init__`（method）— 源码第 59 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:59`

### `routes`（method）— 源码第 62 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:62`

### `route`（method）— 源码第 65 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:65`

### `_ensure_loop`（method）— 源码第 68 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:68`

### `register`（method）— 源码第 73 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:73`

### `call`（method）— 源码第 76 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:76`

### `__init__`（method）— 源码第 81 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:81`

### `dispatch`（method）— 源码第 104 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:104`

### `_conn`（function）— 源码第 138 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:138`

### `test_module_setup_and_start_delegate`（method）— 源码第 143 行
- 职责: 模块入口只做装配转发：setup 绑服务、start 接请求，生命周期不在测试里漏线。
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:143`

### `setUpClass`（method）— 源码第 155 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:155`

### `tearDownClass`（method）— 源码第 162 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:162`

### `request`（method）— 源码第 166 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:166`

### `test_public_get_and_write_route_methods`（method）— 源码第 177 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:177`

### `test_post_echo_rpc_and_internal_route`（method）— 源码第 186 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:186`

### `test_bad_framing_and_bad_body`（method）— 源码第 198 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:198`

### `test_payload_too_large`（method）— 源码第 217 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:217`

### `test_unauthorized_when_not_public`（method）— 源码第 223 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:223`

### `test_modules_and_error_mapping`（method）— 源码第 235 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:235`

### `test_static_etag_gzip_and_missing_asset`（method）— 源码第 246 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:246`

### `test_content_negotiation_json_by_default`（method）— 源码第 257 行
- 职责: 默认 JSON：任何调用方（jq/curl/代理）不装 YAML 解析器也能直读。
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:257`

### `test_content_negotiation_yaml_only_when_asked`（method）— 源码第 265 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:265`

### `test_error_body_follows_accept`（method）— 源码第 271 行
- 职责: 错误体也协商：别让失败响应变成只有特定解析器能读的方言。
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:271`

### `test_sse_stream_frames_then_disconnect`（method）— 源码第 280 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:280`

### `test_sse_rejections`（method）— 源码第 293 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:293`

### `test_hooks_async_submit_success`（method）— 源码第 302 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:302`

### `test_hooks_drain_fallback_and_swallow`（method）— 源码第 309 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:309`

### `test_post_bad_path_shapes`（method）— 源码第 319 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:319`

### `test_empty_body_is_empty_dict`（method）— 源码第 323 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:323`

### `test_direct_login_applies_session_write`（method）— 源码第 328 行
- 职责: 直连 /api/auth/login 必须把会话写盘；否则返回的 token 立即 401。
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:328`

### `test_peer_injection_on_login_paths`（method）— 源码第 337 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:337`

### `test_console_operator_caller_injection`（method）— 源码第 346 行
- 职责: 控制台需求必须带操作员身份：定时器/工单的作用域守卫才认得出是人。
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:346`

### `test_cookie_token_and_gzip_json`（method）— 源码第 379 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:379`

### `test_static_with_gate_private_but_authorized`（method）— 源码第 388 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:388`

### `test_static_gzip_floor_skip`（method）— 源码第 394 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:394`

### `test_setup_skips_tls_without_files`（method）— 源码第 400 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:400`

### `test_tls_handshake_runs_in_worker_and_half_open_is_isolated`（method）— 源码第 414 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:414`

### `__init__`（method）— 源码第 434 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:434`

### `write`（method）— 源码第 439 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:439`

### `flush`（method）— 源码第 444 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:444`

### `_bare_handler`（function）— 源码第 453 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:453`

### `test_write_failure_marks_close`（method）— 源码第 471 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:471`

### `test_sse_cursor_sleeps_then_disconnect`（method）— 源码第 476 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:476`

### `test_sse_write_failure_stops_item_loop`（method）— 源码第 486 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:486`

### `test_sse_flush_failure_closes_connection`（method）— 源码第 493 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:493`

### `test_route_broken_pipe_while_writing_ok`（method）— 源码第 499 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:499`

### `test_route_error_while_writing_error_response`（method）— 源码第 513 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:513`
