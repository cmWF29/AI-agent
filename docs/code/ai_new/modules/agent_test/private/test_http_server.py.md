---
source: ai_new/modules/agent_test/private/test_http_server.py
hash: c910b321bc3c2dbccd5370b09a6c77e4bfda9f0fab2a43d1eb779e71ab75b9ff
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
- test_biz_failure_with_list_failed_keeps_details
- test_ready_probe_is_public_and_side_effect_free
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

### `_conn`（function）— 源码第 146 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:146`

### `test_module_setup_and_start_delegate`（method）— 源码第 151 行
- 职责: 模块入口只做装配转发：setup 绑服务、start 接请求，生命周期不在测试里漏线。
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:151`

### `setUpClass`（method）— 源码第 163 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:163`

### `tearDownClass`（method）— 源码第 170 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:170`

### `request`（method）— 源码第 174 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:174`

### `test_biz_failure_with_list_failed_keeps_details`（method）— 源码第 185 行
- 职责: 业务失败体里 failed 可以是名单：旧实现按 dict 读会 AttributeError → 500 盖掉原因。
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:185`

### `test_ready_probe_is_public_and_side_effect_free`（method）— 源码第 194 行
- 职责: 就绪探针必须未登录可读、且不带副作用：部署脚本与编排器拿它判能否接流量。
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:194`

### `test_public_get_and_write_route_methods`（method）— 源码第 211 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:211`

### `test_post_echo_rpc_and_internal_route`（method）— 源码第 220 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:220`

### `test_bad_framing_and_bad_body`（method）— 源码第 232 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:232`

### `test_payload_too_large`（method）— 源码第 251 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:251`

### `test_unauthorized_when_not_public`（method）— 源码第 257 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:257`

### `test_modules_and_error_mapping`（method）— 源码第 269 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:269`

### `test_static_etag_gzip_and_missing_asset`（method）— 源码第 280 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:280`

### `test_content_negotiation_json_by_default`（method）— 源码第 291 行
- 职责: 默认 JSON：任何调用方（jq/curl/代理）不装 YAML 解析器也能直读。
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:291`

### `test_content_negotiation_yaml_only_when_asked`（method）— 源码第 299 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:299`

### `test_error_body_follows_accept`（method）— 源码第 305 行
- 职责: 错误体也协商：别让失败响应变成只有特定解析器能读的方言。
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:305`

### `test_sse_stream_frames_then_disconnect`（method）— 源码第 314 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:314`

### `test_sse_rejections`（method）— 源码第 327 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:327`

### `test_hooks_async_submit_success`（method）— 源码第 336 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:336`

### `test_hooks_drain_fallback_and_swallow`（method）— 源码第 343 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:343`

### `test_post_bad_path_shapes`（method）— 源码第 353 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:353`

### `test_empty_body_is_empty_dict`（method）— 源码第 357 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:357`

### `test_direct_login_applies_session_write`（method）— 源码第 362 行
- 职责: 直连 /api/auth/login 必须把会话写盘；否则返回的 token 立即 401。
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:362`

### `test_peer_injection_on_login_paths`（method）— 源码第 371 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:371`

### `test_console_operator_caller_injection`（method）— 源码第 380 行
- 职责: 控制台需求必须带操作员身份：定时器/工单的作用域守卫才认得出是人。
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:380`

### `test_cookie_token_and_gzip_json`（method）— 源码第 413 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:413`

### `test_static_with_gate_private_but_authorized`（method）— 源码第 422 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:422`

### `test_static_gzip_floor_skip`（method）— 源码第 428 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:428`

### `test_setup_skips_tls_without_files`（method）— 源码第 434 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:434`

### `test_tls_handshake_runs_in_worker_and_half_open_is_isolated`（method）— 源码第 448 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:448`

### `__init__`（method）— 源码第 468 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:468`

### `write`（method）— 源码第 473 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:473`

### `flush`（method）— 源码第 478 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:478`

### `_bare_handler`（function）— 源码第 487 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:487`

### `test_write_failure_marks_close`（method）— 源码第 505 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:505`

### `test_sse_cursor_sleeps_then_disconnect`（method）— 源码第 510 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:510`

### `test_sse_write_failure_stops_item_loop`（method）— 源码第 520 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:520`

### `test_sse_flush_failure_closes_connection`（method）— 源码第 527 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:527`

### `test_route_broken_pipe_while_writing_ok`（method）— 源码第 533 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:533`

### `test_route_error_while_writing_error_response`（method）— 源码第 547 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_http_server.py:547`
