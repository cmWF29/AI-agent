---
source: ai_new/modules/agent_test/private/test_stub_proto.py
hash: dfc172a056f7aa238b664fc32e56d06a19806f78820aa18ede0e248dc050c046
symbols:
- _post
- _parse
- setUp
- tearDown
- _start
- test_close_connection_counts_closed
- test_fail_code_records_by_code
- test_token_limit_returns_context_exceeded
- test_role_steps_then_close_with_next_stage
- test_pm_spawns_roles_in_sequence_then_closes
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:23'
---

# test_stub_proto.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

桩协议级回归：直连本地打桩 HTTP，不经 react 桥接。

## 符号

### `_post`（function）— 源码第 30 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_stub_proto.py:30`

### `_parse`（function）— 源码第 44 行
- 职责: 从 SSE 文本还原 (tool_name, tool_args, 累加正文)。
- 位置: `ai_new/modules/agent_test/private/test_stub_proto.py:44`

### `setUp`（method）— 源码第 70 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_stub_proto.py:70`

### `tearDown`（method）— 源码第 74 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_stub_proto.py:74`

### `_start`（method）— 源码第 81 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_stub_proto.py:81`

### `test_close_connection_counts_closed`（method）— 源码第 85 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_stub_proto.py:85`

### `test_fail_code_records_by_code`（method）— 源码第 91 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_stub_proto.py:91`

### `test_token_limit_returns_context_exceeded`（method）— 源码第 98 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_stub_proto.py:98`

### `test_role_steps_then_close_with_next_stage`（method）— 源码第 105 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_stub_proto.py:105`

### `test_pm_spawns_roles_in_sequence_then_closes`（method）— 源码第 135 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_stub_proto.py:135`
