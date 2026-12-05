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
> 职责/入参出参/副作用/依赖/不变量/关联需求由人工在下方补充；生成器只提取 docstring 与符号。

## 概览

岗位状态机契约不变量：对种子里的每个角色都成立，不是只盯 PM 一条流程。

## 符号

### `_contracts`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_must_ids`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_tools`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_evidence`（function）
- 职责: 按 must 声明的证据类型造真实动作与交付件，避免门禁把“只勾清单”当已交。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `setUpClass`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_seed_has_roles_and_contracts`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_every_role_reaches_every_terminal`（method）
- 职责: 入口到每个终态都要有路：状态机不能有断头或死路。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_every_next_target_exists`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_wrapper_tools_do_not_leak_terminal_actions`（method）
- 职责: 包装态只拿到 next 首步工具，终态专属工具（ticket_close）不得在外层可见。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_each_edge_enforces_its_target_musts`（method）
- 职责: 每条边：必交项没交 → checklist_unmet；交齐 → 放行。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_wrapper_cannot_jump_to_terminal`（method）
- 职责: 包装态直跳终态必须拒：只能进首步，不能一步跨完整条流程。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_session_run_wires_contract_into_react`（method）
- 职责: 契约必须随会话轮传进 react；只挂在 session-run 外面等于没校验。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_pm_close_requires_knowledge`（method）
- 职责: PM 结单路径必须穿过知识态，缺知识必交项不能到 close。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充
