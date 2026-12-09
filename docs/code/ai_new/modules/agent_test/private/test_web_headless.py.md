---
source: ai_new/modules/agent_test/private/test_web_headless.py
hash: 9e037e6e62333c4e2aa2df29bb3c0f6ceaee95d24db6464632ec103fb5e7968b
symbols:
- _browser_ready
- setUpClass
- tearDownClass
- _page
- test_first_paint_has_no_js_errors
- test_incremental_mount_keeps_container_and_nodes
- test_scroll_position_survives_refresh
- test_401_is_a_failure_not_a_success
- test_rapid_view_switch_does_not_mix_pages
- test_repeated_refresh_dom_stays_bounded
generated: gen_docs.py v1
updated_at: '2026-12-09T15:17:52'
---

# test_web_headless.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 职责/入参出参/副作用/依赖/不变量/关联需求由人工在下方补充；生成器只提取 docstring 与符号。

## 概览

L9 前端真实浏览器层（#41）：用 chromium 打开真实控制台，只断言用户能看见的行为。

## 符号

### `_browser_ready`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `setUpClass`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `tearDownClass`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_page`（method）
- 职责: 开一页并注入令牌：控制台从 localStorage 取令牌，注入比登录流程更接近真实。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_first_paint_has_no_js_errors`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_incremental_mount_keeps_container_and_nodes`（method）
- 职责: 刷新一次不许把整套 DOM 换掉：容器与消息节点原地保留才算增量。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_scroll_position_survives_refresh`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_401_is_a_failure_not_a_success`（method）
- 职责: 令牌失效时 run 必须抛错（页面据此走失败态），不能把 401 当成功返回。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_rapid_view_switch_does_not_mix_pages`（method）
- 职责: 连点翻页：最后一次意图必须赢，且全程没有 JS 报错。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_repeated_refresh_dom_stays_bounded`（method）
- 职责: 反复刷新不能把 DOM 越堆越大：节点数围绕基线，不许单调上涨。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充
