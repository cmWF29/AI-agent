---
source: ai_new/modules/agent_test/private/test_deadcode.py
hash: 152bfc41c87d0bb6801661bf375f460d0108c2fe9b916cb0d118aa3521666a12
symbols:
- _load_gate
- _kinds
- test_dead_function_is_reported_red
- test_register_bound_function_not_dead
- test_demand_route_named_function_not_dead
- test_js_html_binding_not_dead
- test_no_manual_allowlist_consumed
generated: gen_docs.py v1
updated_at: '2026-11-23T04:19:50'
---

# test_deadcode.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

死代码门禁自测：动态引用图该放过的放过、该报红的报红。

## 符号

### `_load_gate`（function）— 源码第 21 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_deadcode.py:21`

### `_kinds`（function）— 源码第 32 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_deadcode.py:32`

### `test_dead_function_is_reported_red`（method）— 源码第 37 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_deadcode.py:37`

### `test_register_bound_function_not_dead`（method）— 源码第 42 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_deadcode.py:42`

### `test_demand_route_named_function_not_dead`（method）— 源码第 52 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_deadcode.py:52`

### `test_js_html_binding_not_dead`（method）— 源码第 63 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_deadcode.py:63`

### `test_no_manual_allowlist_consumed`（method）— 源码第 69 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_deadcode.py:69`
