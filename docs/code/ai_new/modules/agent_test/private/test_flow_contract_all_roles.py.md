---
source: ai_new/modules/agent_test/private/test_flow_contract_all_roles.py
hash: 32e6ee8a1f47e6b545fb90f1d5d5a5d0cfa6e98b4e2cb6e31b714c7d2126467c
symbols:
- _contracts
- _must_ids
- _tools
- _evidence
- setUpClass
- test_seed_has_roles_and_contracts
- test_every_role_reaches_every_terminal
- test_every_next_target_exists
- test_wrapper_tools_do_not_leak_terminal_actions
- test_each_edge_enforces_its_target_musts
- test_wrapper_cannot_jump_to_terminal
- test_session_run_wires_contract_into_react
- test_pm_close_requires_knowledge
generated: gen_docs.py v1
updated_at: '2026-12-02T09:41:21'
---

# test_flow_contract_all_roles.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

岗位状态机契约不变量：对种子里的每个角色都成立，不是只盯 PM 一条流程。

## 符号

### `_contracts`（function）— 源码第 27 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_flow_contract_all_roles.py:27`

### `_must_ids`（function）— 源码第 39 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_flow_contract_all_roles.py:39`

### `_tools`（function）— 源码第 44 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_flow_contract_all_roles.py:44`

### `_evidence`（function）— 源码第 48 行
- 职责: 按 must 声明的证据类型造真实动作与交付件，避免门禁把“只勾清单”当已交。
- 位置: `ai_new/modules/agent_test/private/test_flow_contract_all_roles.py:48`

### `setUpClass`（method）— 源码第 69 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_flow_contract_all_roles.py:69`

### `test_seed_has_roles_and_contracts`（method）— 源码第 72 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_flow_contract_all_roles.py:72`

### `test_every_role_reaches_every_terminal`（method）— 源码第 76 行
- 职责: 入口到每个终态都要有路：状态机不能有断头或死路。
- 位置: `ai_new/modules/agent_test/private/test_flow_contract_all_roles.py:76`

### `test_every_next_target_exists`（method）— 源码第 85 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_flow_contract_all_roles.py:85`

### `test_wrapper_tools_do_not_leak_terminal_actions`（method）— 源码第 93 行
- 职责: 包装态只拿到 next 首步工具，终态专属工具（ticket_close）不得在外层可见。
- 位置: `ai_new/modules/agent_test/private/test_flow_contract_all_roles.py:93`

### `test_each_edge_enforces_its_target_musts`（method）— 源码第 117 行
- 职责: 每条边：必交项没交 → checklist_unmet；交齐 → 放行。
- 位置: `ai_new/modules/agent_test/private/test_flow_contract_all_roles.py:117`

### `test_wrapper_cannot_jump_to_terminal`（method）— 源码第 145 行
- 职责: 包装态直跳终态必须拒：只能进首步，不能一步跨完整条流程。
- 位置: `ai_new/modules/agent_test/private/test_flow_contract_all_roles.py:145`

### `test_session_run_wires_contract_into_react`（method）— 源码第 159 行
- 职责: 契约必须随会话轮传进 react；只挂在 session-run 外面等于没校验。
- 位置: `ai_new/modules/agent_test/private/test_flow_contract_all_roles.py:159`

### `test_pm_close_requires_knowledge`（method）— 源码第 171 行
- 职责: PM 结单路径必须穿过知识态，缺知识必交项不能到 close。
- 位置: `ai_new/modules/agent_test/private/test_flow_contract_all_roles.py:171`
