---
source: ai_new/modules/agent_test/private/test_web_headless.py
hash: 1697384b8f57453aef2d4ab58e1d2da1ec80bede300e9986ca6c7e0681d6afef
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
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

L9 前端真实浏览器层（#41）：用 chromium 打开真实控制台，只断言用户能看见的行为。

## 符号

### `_browser_ready`（function）— 源码第 29 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_web_headless.py:29`

### `setUpClass`（method）— 源码第 40 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_web_headless.py:40`

### `tearDownClass`（method）— 源码第 60 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_web_headless.py:60`

### `_page`（method）— 源码第 70 行
- 职责: 开一页并注入令牌：控制台从 localStorage 取令牌，注入比登录流程更接近真实。
- 位置: `ai_new/modules/agent_test/private/test_web_headless.py:70`

### `test_first_paint_has_no_js_errors`（method）— 源码第 83 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_web_headless.py:83`

### `test_incremental_mount_keeps_container_and_nodes`（method）— 源码第 92 行
- 职责: 刷新一次不许把整套 DOM 换掉：容器与消息节点原地保留才算增量。
- 位置: `ai_new/modules/agent_test/private/test_web_headless.py:92`

### `test_scroll_position_survives_refresh`（method）— 源码第 120 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_web_headless.py:120`

### `test_401_is_a_failure_not_a_success`（method）— 源码第 137 行
- 职责: 令牌失效时 run 必须抛错（页面据此走失败态），不能把 401 当成功返回。
- 位置: `ai_new/modules/agent_test/private/test_web_headless.py:137`

### `test_rapid_view_switch_does_not_mix_pages`（method）— 源码第 156 行
- 职责: 连点翻页：最后一次意图必须赢，且全程没有 JS 报错。
- 位置: `ai_new/modules/agent_test/private/test_web_headless.py:156`

### `test_repeated_refresh_dom_stays_bounded`（method）— 源码第 173 行
- 职责: 反复刷新不能把 DOM 越堆越大：节点数围绕基线，不许单调上涨。
- 位置: `ai_new/modules/agent_test/private/test_web_headless.py:173`
