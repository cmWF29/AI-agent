---
source: ai_new/modules/agent_test/private/test_e2e_archive_readonly.py
hash: b8a8812c9af0780589cad0ed96866adeaa33627e5079ecbe3a7b210e36c9035e
symbols:
- __init__
- call
- dispatch
- stop
- __init__
- call
- _ticket
- setUp
- _seed_project
- _send
- _note
- _close
- _create
- test_writes_succeed_before_archive
- test_archived_project_rejects_writes
- test_archived_rejects_even_when_ticket_still_open
generated: gen_docs.py v1
updated_at: '2026-12-01T21:53:14'
---

# test_e2e_archive_readonly.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

E2E 缺口 C：项目归档后，其下工单的写入口全部拒绝并给明确错误码。

## 符号

### `__init__`（method）— 源码第 58 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_e2e_archive_readonly.py:58`

### `call`（method）— 源码第 65 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_e2e_archive_readonly.py:65`

### `dispatch`（method）— 源码第 68 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_e2e_archive_readonly.py:68`

### `stop`（method）— 源码第 71 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_e2e_archive_readonly.py:71`

### `__init__`（method）— 源码第 80 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_e2e_archive_readonly.py:80`

### `call`（method）— 源码第 90 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_e2e_archive_readonly.py:90`

### `_ticket`（function）— 源码第 138 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_e2e_archive_readonly.py:138`

### `setUp`（method）— 源码第 145 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_e2e_archive_readonly.py:145`

### `_seed_project`（method）— 源码第 152 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_e2e_archive_readonly.py:152`

### `_send`（method）— 源码第 155 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_e2e_archive_readonly.py:155`

### `_note`（method）— 源码第 158 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_e2e_archive_readonly.py:158`

### `_close`（method）— 源码第 161 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_e2e_archive_readonly.py:161`

### `_create`（method）— 源码第 165 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_e2e_archive_readonly.py:165`

### `test_writes_succeed_before_archive`（method）— 源码第 169 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_e2e_archive_readonly.py:169`

### `test_archived_project_rejects_writes`（method）— 源码第 192 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_e2e_archive_readonly.py:192`

### `test_archived_rejects_even_when_ticket_still_open`（method）— 源码第 216 行
- 职责: 归档优先于"工单还开着"：不能因为落盘没改成 closed 就漏放写入口。
- 位置: `ai_new/modules/agent_test/private/test_e2e_archive_readonly.py:216`
