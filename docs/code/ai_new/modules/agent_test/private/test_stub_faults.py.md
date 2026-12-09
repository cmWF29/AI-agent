---
source: ai_new/modules/agent_test/private/test_stub_faults.py
hash: 2ff55fbdd20ada6f1c691117e92229b9ff1cefceee314fab51b56b2d21a246e1
symbols:
- _assemble
- _run
- setUp
- tearDown
- _start
- test_scripted_tool_call_then_close
- test_http_5xx_fault_returns_failed
- test_connection_close_returns_failed
- test_token_limit_returns_failed
- test_delay_jitter_still_closes
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:23'
---

# test_stub_faults.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

本地打桩 LLM 服务的故障与链路场景测试。

## 符号

### `_assemble`（function）— 源码第 29 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_stub_faults.py:29`

### `_run`（function）— 源码第 44 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_stub_faults.py:44`

### `setUp`（method）— 源码第 56 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_stub_faults.py:56`

### `tearDown`（method）— 源码第 62 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_stub_faults.py:62`

### `_start`（method）— 源码第 75 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_stub_faults.py:75`

### `test_scripted_tool_call_then_close`（method）— 源码第 83 行
- 职责: 脚本化：第一轮回 tool_call，第二轮收口；工具结果回填进消息。
- 位置: `ai_new/modules/agent_test/private/test_stub_faults.py:83`

### `test_http_5xx_fault_returns_failed`（method）— 源码第 104 行
- 职责: 服务端 5xx：重试耗尽后链路透出 failed，不抛异常。
- 位置: `ai_new/modules/agent_test/private/test_stub_faults.py:104`

### `test_connection_close_returns_failed`（method）— 源码第 116 行
- 职责: 断连：连接被关，链路透出 unreachable/net_error，不掀翻。
- 位置: `ai_new/modules/agent_test/private/test_stub_faults.py:116`

### `test_token_limit_returns_failed`（method）— 源码第 128 行
- 职责: 上下文/token 超限：桩返 context_length_exceeded，链路透出 failed。
- 位置: `ai_new/modules/agent_test/private/test_stub_faults.py:128`

### `test_delay_jitter_still_closes`（method）— 源码第 139 行
- 职责: 延迟抖动下链路仍能正常收口。
- 位置: `ai_new/modules/agent_test/private/test_stub_faults.py:139`
