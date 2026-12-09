---
source: ai_new/modules/agent_test/private/test_e2e_ticket_lifecycle.py
hash: 6f64740689b3fb1e7c21d53e725cf96fbf1c051901035109dac1ee674a21e89d
symbols:
- __init__
- __init__
- call
- dispatch
- stop
- __init__
- call
- ticket
- setUp
- test_create_to_close_full_loop
generated: gen_docs.py v1
updated_at: '2026-12-01T21:53:14'
---

# test_e2e_ticket_lifecycle.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

E2E 缺口 A：工单创建→PM 派单→子单结清→父单结单 完整闭环。

## 符号

### `__init__`（method）— 源码第 37 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_e2e_ticket_lifecycle.py:37`

### `__init__`（method）— 源码第 44 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_e2e_ticket_lifecycle.py:44`

### `call`（method）— 源码第 47 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_e2e_ticket_lifecycle.py:47`

### `dispatch`（method）— 源码第 50 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_e2e_ticket_lifecycle.py:50`

### `stop`（method）— 源码第 53 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_e2e_ticket_lifecycle.py:53`

### `__init__`（method）— 源码第 60 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_e2e_ticket_lifecycle.py:60`

### `call`（method）— 源码第 70 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_e2e_ticket_lifecycle.py:70`

### `ticket`（function）— 源码第 119 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_e2e_ticket_lifecycle.py:119`

### `setUp`（method）— 源码第 127 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_e2e_ticket_lifecycle.py:127`

### `test_create_to_close_full_loop`（method）— 源码第 136 行
- 职责: AC3：建单→子单→结子单→结父单→终态只读，一条链路到底。
- 位置: `ai_new/modules/agent_test/private/test_e2e_ticket_lifecycle.py:136`
