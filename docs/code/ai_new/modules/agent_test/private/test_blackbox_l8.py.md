---
source: ai_new/modules/agent_test/private/test_blackbox_l8.py
hash: d1206f44c7b6775b18388d0a084c71ae14ef7f178d87dd7f19aa1c02c78758bc
symbols:
- _wait
- setUpClass
- _slow
- tearDownClass
- _req
- _authed
- _run
- test_default_is_json_with_charset
- test_accept_yaml_is_honoured_and_alias_free
- test_error_body_negotiates_and_never_empty
- test_unknown_route_404_and_write_route_get_405
- test_missing_token_is_401
- test_malformed_and_oversize_body
- test_same_key_concurrent_dispatch_single_flight
- test_concurrent_http_reads_never_500
- test_stop_reports_settled_and_orphans_are_visible
generated: gen_docs.py v1
updated_at: '2026-12-09T13:10:56'
---

# test_blackbox_l8.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

L8 黑盒层：只从 HTTP 入口与运行时边界看行为，不碰模块内部实现。

## 符号

### `_wait`（function）— 源码第 32 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_blackbox_l8.py:32`

### `setUpClass`（method）— 源码第 44 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_blackbox_l8.py:44`

### `_slow`（method）— 源码第 63 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_blackbox_l8.py:63`

### `tearDownClass`（method）— 源码第 69 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_blackbox_l8.py:69`

### `_req`（method）— 源码第 80 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_blackbox_l8.py:80`

### `_authed`（method）— 源码第 97 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_blackbox_l8.py:97`

### `_run`（method）— 源码第 102 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_blackbox_l8.py:102`

### `test_default_is_json_with_charset`（method）— 源码第 107 行
- 职责: 不带 Accept 时必须是 JSON，且 charset 写明：前端按 JSON 解析不是撞运气。
- 位置: `ai_new/modules/agent_test/private/test_blackbox_l8.py:107`

### `test_accept_yaml_is_honoured_and_alias_free`（method）— 源码第 115 行
- 职责: 只要客户端明确要 yaml 才回 yaml，且输出不带锚点（跨解析器可读）。
- 位置: `ai_new/modules/agent_test/private/test_blackbox_l8.py:115`

### `test_error_body_negotiates_and_never_empty`（method）— 源码第 125 行
- 职责: 错误体跟成功体走同一套协商，且 error/code 必须有内容。
- 位置: `ai_new/modules/agent_test/private/test_blackbox_l8.py:125`

### `test_unknown_route_404_and_write_route_get_405`（method）— 源码第 140 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_blackbox_l8.py:140`

### `test_missing_token_is_401`（method）— 源码第 150 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_blackbox_l8.py:150`

### `test_malformed_and_oversize_body`（method）— 源码第 157 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_blackbox_l8.py:157`

### `test_same_key_concurrent_dispatch_single_flight`（method）— 源码第 168 行
- 职责: 同一把钥匙并发派发：只允许一条运行登记，其余要么 busy 要么被明确拒。
- 位置: `ai_new/modules/agent_test/private/test_blackbox_l8.py:168`

### `test_concurrent_http_reads_never_500`（method）— 源码第 196 行
- 职责: 并发读不许出 5xx：线程池与共享状态在并发下要么全对，要么明确报错。
- 位置: `ai_new/modules/agent_test/private/test_blackbox_l8.py:196`

### `test_stop_reports_settled_and_orphans_are_visible`（method）— 源码第 215 行
- 职责: stop 的返回值必须能区分"真收尾"与"没等到"；没收尾的键必须可枚举。
- 位置: `ai_new/modules/agent_test/private/test_blackbox_l8.py:215`
