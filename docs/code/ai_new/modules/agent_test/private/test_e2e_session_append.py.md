---
source: ai_new/modules/agent_test/private/test_e2e_session_append.py
hash: 801cb850dc9797481d54b19372693658ca3538f8eacc0d20c7cd7c77d1e370a8
symbols:
- _rec
- _wait
- __init__
- call
- __init__
- active_keys
- dispatch
- call
- test_append_keeps_history_after_resume
- test_append_without_at_keeps_order
generated: gen_docs.py v1
updated_at: '2026-12-01T21:53:14'
---

# test_e2e_session_append.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

E2E 缺口 B：会话追加任务后历史不丢（含 resume 扫描读回）。

## 符号

### `_rec`（function）— 源码第 29 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_e2e_session_append.py:29`

### `_wait`（function）— 源码第 34 行
- 职责: 条件轮询：条件成立立即返回，超时抛 AssertionError。
- 位置: `ai_new/modules/agent_test/private/test_e2e_session_append.py:34`

### `__init__`（method）— 源码第 54 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_e2e_session_append.py:54`

### `call`（method）— 源码第 59 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_e2e_session_append.py:59`

### `__init__`（method）— 源码第 94 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_e2e_session_append.py:94`

### `active_keys`（method）— 源码第 98 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_e2e_session_append.py:98`

### `dispatch`（method）— 源码第 101 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_e2e_session_append.py:101`

### `call`（method）— 源码第 104 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_e2e_session_append.py:104`

### `test_append_keeps_history_after_resume`（method）— 源码第 109 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_e2e_session_append.py:109`

### `test_append_without_at_keeps_order`（method）— 源码第 153 行
- 职责: 回归：缺 at 的消息不得插到最前面（群聊按序位补时刻会显示成被吞）。
- 位置: `ai_new/modules/agent_test/private/test_e2e_session_append.py:153`
