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
> 职责/入参出参/副作用/依赖/不变量/关联需求由人工在下方补充；生成器只提取 docstring 与符号。

## 概览

L8 黑盒层：只从 HTTP 入口与运行时边界看行为，不碰模块内部实现。

## 符号

### `_wait`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `setUpClass`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_slow`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `tearDownClass`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_req`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_authed`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_run`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_default_is_json_with_charset`（method）
- 职责: 不带 Accept 时必须是 JSON，且 charset 写明：前端按 JSON 解析不是撞运气。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_accept_yaml_is_honoured_and_alias_free`（method）
- 职责: 只要客户端明确要 yaml 才回 yaml，且输出不带锚点（跨解析器可读）。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_error_body_negotiates_and_never_empty`（method）
- 职责: 错误体跟成功体走同一套协商，且 error/code 必须有内容。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_unknown_route_404_and_write_route_get_405`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_missing_token_is_401`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_malformed_and_oversize_body`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_same_key_concurrent_dispatch_single_flight`（method）
- 职责: 同一把钥匙并发派发：只允许一条运行登记，其余要么 busy 要么被明确拒。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_concurrent_http_reads_never_500`（method）
- 职责: 并发读不许出 5xx：线程池与共享状态在并发下要么全对，要么明确报错。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_stop_reports_settled_and_orphans_are_visible`（method）
- 职责: stop 的返回值必须能区分"真收尾"与"没等到"；没收尾的键必须可枚举。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充
