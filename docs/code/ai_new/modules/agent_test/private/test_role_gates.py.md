---
source: ai_new/modules/agent_test/private/test_role_gates.py
hash: e59f8ad7a849107c1c745718228d1e8f698c1a6ac982edc591b1f4817b0528b2
symbols:
- _load_seed
- yaml_safe_load
- _iter_states
- _records
- setUpClass
- _gate_states
- test_gate_present_must_and_forbid_well_formed
- test_must_ids_unique_across_library
- test_mirror_files_match_seed
- test_todo_in_every_state_tools
- test_session_recall_in_every_state_tools
- _contract
- test_rendered_checklist_matches_gate_data
- _enforce
- test_developer_transition_gate
- test_developer_understand_can_inspect_repo
- test_requirement_owner_transition_gate
- test_pm_starts_at_req_intake_and_intake_tools_are_scoped
- test_pm_close_requires_ticket_close_tool
- test_skill_decomposer_contract_and_transitions
- test_prompts_are_prose_without_duplicated_checklist
- test_gate_must_is_the_single_checklist_source
- _git
- _repo
- _snapshot
- _changes
- _at
- _move
- _branch
- _state
- test_existing_branch_satisfies_branch_gate
- test_c_project_flows_through_developer_and_tester
- test_csharp_project_flows_through_developer_and_tester
- _assert_language_flow
- test_ref_flow_expands_into_contract
- setUpClass
- _contract
- test_understand_declares_audit_route
- test_understand_to_verify_allowed_with_evidence
- test_understand_cannot_skip_to_implement
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:23'
---

# test_role_gates.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

岗位门禁契约测试：种子岗位/流程的清单完整性、唯一性、渲染一致性与迁移门禁。

## 符号

### `_load_seed`（function）— 源码第 29 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_gates.py:29`

### `yaml_safe_load`（function）— 源码第 35 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_gates.py:35`

### `_iter_states`（function）— 源码第 40 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_gates.py:40`

### `_records`（function）— 源码第 48 行
- 职责: 展开后的岗位与流程记录表（种子盖覆盖层后的生效形状）。
- 位置: `ai_new/modules/agent_test/private/test_role_gates.py:48`

### `setUpClass`（method）— 源码第 57 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_gates.py:57`

### `_gate_states`（method）— 源码第 64 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_gates.py:64`

### `test_gate_present_must_and_forbid_well_formed`（method）— 源码第 67 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_gates.py:67`

### `test_must_ids_unique_across_library`（method）— 源码第 92 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_gates.py:92`

### `test_mirror_files_match_seed`（method）— 源码第 102 行
- 职责: 覆盖层镜像必须由种子派生：roles.yaml/flows.yaml 与 seed 深一致，防双源漂移。
- 位置: `ai_new/modules/agent_test/private/test_role_gates.py:102`

### `test_todo_in_every_state_tools`（method）— 源码第 109 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_gates.py:109`

### `test_session_recall_in_every_state_tools`（method）— 源码第 118 行
- 职责: 回溯是通用只读能力，不能只在个别阶段可用，否则压缩后就会缺证据。
- 位置: `ai_new/modules/agent_test/private/test_role_gates.py:118`

### `_contract`（method）— 源码第 137 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_gates.py:137`

### `test_rendered_checklist_matches_gate_data`（method）— 源码第 144 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_gates.py:144`

### `_enforce`（method）— 源码第 181 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_gates.py:181`

### `test_developer_transition_gate`（method）— 源码第 208 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_gates.py:208`

### `test_developer_understand_can_inspect_repo`（method）— 源码第 211 行
- 职责: 理解阶段必须能读真实仓库，否则只能对着交付件空转。
- 位置: `ai_new/modules/agent_test/private/test_role_gates.py:211`

### `test_requirement_owner_transition_gate`（method）— 源码第 216 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_gates.py:216`

### `test_pm_starts_at_req_intake_and_intake_tools_are_scoped`（method）— 源码第 219 行
- 职责: PM 不再有 owner 包装态：直接从需求受理起步，受理阶段拿不到派单工具。
- 位置: `ai_new/modules/agent_test/private/test_role_gates.py:219`

### `test_pm_close_requires_ticket_close_tool`（method）— 源码第 246 行
- 职责: req.close 的动作门禁由状态机数据声明：没真调 ticket_close 就 finish 不通过。
- 位置: `ai_new/modules/agent_test/private/test_role_gates.py:246`

### `test_skill_decomposer_contract_and_transitions`（method）— 源码第 289 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_gates.py:289`

### `test_prompts_are_prose_without_duplicated_checklist`（method）— 源码第 323 行
- 职责: 提示词只写 prose：不得复制 gate 清单（must id / 待办勾选框）。
- 位置: `ai_new/modules/agent_test/private/test_role_gates.py:323`

### `test_gate_must_is_the_single_checklist_source`（method）— 源码第 337 行
- 职责: 记录里不得另挂一份手写 todos 清单；强制清单只来自 gate.must。
- 位置: `ai_new/modules/agent_test/private/test_role_gates.py:337`

### `_git`（method）— 源码第 354 行
- 职责: 真实 git 输出，不手写状态字符串。
- 位置: `ai_new/modules/agent_test/private/test_role_gates.py:354`

### `_repo`（method）— 源码第 359 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_gates.py:359`

### `_snapshot`（method）— 源码第 372 行
- 职责: 与 react 采集同口径：状态项（未跟踪文件逐个列）+ 变更文件的内容指纹。
- 位置: `ai_new/modules/agent_test/private/test_role_gates.py:372`

### `_changes`（method）— 源码第 386 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_gates.py:386`

### `_at`（method）— 源码第 393 行
- 职责: 动作点预检：这个动作在当前阶段能不能执行。
- 位置: `ai_new/modules/agent_test/private/test_role_gates.py:393`

### `_move`（method）— 源码第 397 行
- 职责: 阶段迁移：清单/工具/命令证据按种子声明交齐，工作区变更按真实 git 差集带入。
- 位置: `ai_new/modules/agent_test/private/test_role_gates.py:397`

### `_branch`（method）— 源码第 411 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_gates.py:411`

### `_state`（method）— 源码第 415 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_gates.py:415`

### `test_existing_branch_satisfies_branch_gate`（method）— 源码第 418 行
- 职责: 分支证据死锁回归：分支早已存在（续跑/多棒/人工预建），不敲 checkout -b 也要能过。
- 位置: `ai_new/modules/agent_test/private/test_role_gates.py:418`

### `test_c_project_flows_through_developer_and_tester`（method）— 源码第 442 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_gates.py:442`

### `test_csharp_project_flows_through_developer_and_tester`（method）— 源码第 450 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_gates.py:450`

### `_assert_language_flow`（method）— 源码第 458 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_gates.py:458`

### `test_ref_flow_expands_into_contract`（method）— 源码第 527 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_gates.py:527`

### `setUpClass`（method）— 源码第 547 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_gates.py:547`

### `_contract`（method）— 源码第 552 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_gates.py:552`

### `test_understand_declares_audit_route`（method）— 源码第 560 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_gates.py:560`

### `test_understand_to_verify_allowed_with_evidence`（method）— 源码第 567 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_gates.py:567`

### `test_understand_cannot_skip_to_implement`（method）— 源码第 577 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_role_gates.py:577`
