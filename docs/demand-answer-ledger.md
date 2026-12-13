# 需求答案台账（demand-answer-ledger）

> 本文件由 `python scripts/gen_demand_ledger.py` 生成，**不要手改**。
> 它回答一个问题：每条需求"到底答了什么、证据在哪、有没有被变异杀死"。

## 汇总

| 指标 | 值 |
|---|---:|
| 需求总数 | 201 |
| 状态 pass | 78 |
| 状态 contested（判据命中：锚点复用凑数，见 contest-log C-001） | 0 |
| 状态 unimplemented（整条未答） | 0 |
| 状态 blocked（有部分答案但缺口/锚点未清） | 123 |
| 题量 need / 已答 / 真实断言 | 10121 / 4570 / 4695 |
| 未闭合题量（unspecified+partial） | 5551 |
| ghost（需求声明、代码无实现） | 0 |
| undeclared（代码有、无需求声明） | 131 |

`pass` 的判据是"缺口=0 且至少一条真实锚点"，不是"跑通了"。
`ghost` / `undeclared` 两列是双向差集闸的直接证据：前者是纸上的需求，后者是没人管的行为。
`杀死变异数` 只有在 `docs/demand-mutants/<id>.yaml` 存在时才非 0——断言能杀死变异体，才算真的断言（见 gate_mutation_discrimination.py）。

## 逐条

| 需求ID | 模块 | do 步数 | 已答/题量 | 真实断言数 | 状态 | 证据位置 | ghost | undeclared | 杀死变异数 | 变异点位置 |
|---|---|---:|---:|---:|---|---|---:|---:|---:|---|
| api-notify | - | 1 | 28/28 | 28 | pass | state:ai_new/modules/agent_common/demand_engine/private/_engine.py::WRITE_LIKE（28 条） | 0 | 0 | 0 | - |
| api-snapshot | api | 1 | 38/38 | 38 | pass | state:ai_new/modules/agent_common/demand_engine/private/_engine.py::WRITE_LIKE（38 条） | 0 | 0 | 0 | - |
| archive-gc | archive | 3 | 75/75 | 75 | pass | state:ai_new/modules/agent_common/demand_engine/private/_engine.py::WRITE_LIKE（75 条） | 0 | 0 | 0 | - |
| archive-observability | archive | 1 | 38/38 | 38 | pass | state:ai_new/modules/agent_common/demand_engine/private/_engine.py::WRITE_LIKE（38 条） | 0 | 0 | 0 | - |
| archive-transparent-read | archive | 2 | 38/38 | 38 | pass | state:ai_new/modules/agent_common/demand_engine/private/_engine.py::WRITE_LIKE（38 条） | 0 | 0 | 0 | - |
| artifacts-index | store | 3 | 24/38 | 24 | blocked | state:agent_start.py::MIN_PYTHON = (3, 13)（24 条） | 0 | 0 | 1 | ai_new/modules/agent_common/store/private/_idem.py |
| artifacts-list | config | 6 | 28/38 | 28 | blocked | state:ai_new/modules/agent_common/demand_engine/data/demands/artifacts-list.yaml::title（28 条） | 0 | 0 | 0 | - |
| artifacts-read | config | 10 | 8/38 | 8 | blocked | state:ai_new/modules/agent/artifacts/__init__.py::_route_resolve（8 条） | 0 | 0 | 0 | - |
| artifacts-stats | store | 2 | 2/38 | 2 | blocked | state:agent_start.py::MIN_PYTHON = (3, 13)（2 条） | 0 | 0 | 0 | - |
| artifacts-write | artifacts | 2 | 0/75 | 0 | blocked | - | 0 | 0 | 0 | - |
| asr-transcribe | codec | 2 | 8/38 | 8 | blocked | state:agent_start.py::MIN_PYTHON（8 条） | 0 | 0 | 0 | - |
| auth-change-password | auth | 1 | 8/38 | 8 | blocked | state:agent_start.py::MIN_PYTHON（8 条） | 0 | 0 | 0 | - |
| auth-login | auth | 2 | 14/75 | 14 | blocked | state:agent_start.py::MIN_PYTHON（14 条） | 0 | 0 | 0 | - |
| auth-logout | auth | 2 | 30/38 | 30 | blocked | state:agent_start.py::MIN_PYTHON（30 条） | 0 | 0 | 0 | - |
| auth-status | auth | 1 | 30/38 | 30 | blocked | state:agent_start.py::MIN_PYTHON（30 条） | 0 | 0 | 0 | - |
| channel-list | store | 2 | 2/38 | 2 | blocked | state:agent_start.py::MIN_PYTHON = (3, 13)（2 条） | 0 | 0 | 0 | - |
| channel-post | channel | 2 | 26/75 | 27 | blocked | test:test_channel_routes.py::test_plain_post_appends_and_emits（27 条） | 0 | 0 | 0 | - |
| channel-since | channel | 1 | 16/38 | 16 | blocked | test:test_channel_routes.py::test_read_since（16 条） | 0 | 0 | 0 | - |
| channel-tail | config | 3 | 24/38 | 24 | blocked | test:test_channel_routes.py::test_read_tail_honours_explicit_limits（24 条） | 0 | 0 | 0 | - |
| click-machine | demand_engine | 1 | 2/38 | 21 | blocked | state:ai_new/modules/agent_common/demand_engine/data/demands/click-machine.yaml::前端按它门禁，架构页按它显示，测试按它全量跑（21 条） | 0 | 0 | 0 | - |
| cloud-audit-list | cloud | 1 | 8/38 | 8 | blocked | state:ai_new/modules/agent/cloud/private/_pure.py::from __future__ import annotations（8 条） | 0 | 0 | 0 | - |
| cloud-configure | cloud | 4 | 13/75 | 13 | blocked | state:ai_new/modules/agent/cloud/private/_pure.py::from __future__ import annotations（13 条） | 0 | 0 | 0 | - |
| cloud-connection-test | cloud | 1 | 8/38 | 8 | blocked | state:ai_new/modules/agent/cloud/private/_pure.py::from __future__ import annotations（8 条） | 0 | 0 | 1 | ai_new/modules/agent/cloud/__init__.py |
| cloud-probe-roundtrip | cloud | 1 | 8/38 | 8 | blocked | state:ai_new/modules/agent/cloud/private/_pure.py::from __future__ import annotations（8 条） | 0 | 0 | 0 | - |
| cloud-profile-delete | cloud | 2 | 13/75 | 13 | blocked | state:ai_new/modules/agent/cloud/private/_pure.py::from __future__ import annotations（13 条） | 0 | 0 | 0 | - |
| cloud-profile-get | cloud | 1 | 8/38 | 8 | blocked | state:ai_new/modules/agent/cloud/private/_pure.py::from __future__ import annotations（8 条） | 0 | 0 | 0 | - |
| cloud-profile-list | cloud | 1 | 8/38 | 8 | blocked | state:ai_new/modules/agent/cloud/private/_pure.py::from __future__ import annotations（8 条） | 0 | 0 | 0 | - |
| cloud-profile-save | cloud | 2 | 13/75 | 13 | blocked | state:ai_new/modules/agent/cloud/private/_pure.py::from __future__ import annotations（13 条） | 0 | 0 | 0 | - |
| cloud-profile-switch | cloud | 2 | 13/75 | 13 | blocked | state:ai_new/modules/agent/cloud/private/_pure.py::from __future__ import annotations（13 条） | 0 | 0 | 0 | - |
| cloud-project-status | cloud | 1 | 8/38 | 8 | blocked | state:ai_new/modules/agent/cloud/private/_pure.py::from __future__ import annotations（8 条） | 0 | 0 | 0 | - |
| cloud-provider-list | cloud | 1 | 8/38 | 8 | blocked | state:ai_new/modules/agent/cloud/private/_pure.py::from __future__ import annotations（8 条） | 0 | 0 | 0 | - |
| cloud-status | cloud | 1 | 8/38 | 8 | blocked | state:ai_new/modules/agent/cloud/private/_pure.py::from __future__ import annotations（8 条） | 0 | 0 | 0 | - |
| cloud-sync-plan | cloud | 1 | 8/38 | 8 | blocked | state:ai_new/modules/agent/cloud/private/_pure.py::from __future__ import annotations（8 条） | 0 | 0 | 0 | - |
| cloud-sync-run | cloud | 2 | 13/75 | 13 | blocked | state:ai_new/modules/agent/cloud/private/_pure.py::from __future__ import annotations（13 条） | 0 | 0 | 1 | ai_new/modules/agent/cloud/__init__.py |
| console-chrome | demand_engine | 1 | 6/38 | 22 | blocked | state:ai_new/modules/agent_common/demand_engine/data/demands/console-chrome.yaml::what（22 条） | 0 | 0 | 0 | - |
| console-shell | demand_engine | 1 | 6/38 | 22 | blocked | state:ai_new/modules/agent_common/demand_engine/data/demands/console-shell.yaml::what（22 条） | 0 | 0 | 0 | - |
| decompose-deps | decompose | 2 | 0/75 | 0 | blocked | - | 0 | 0 | 0 | - |
| decompose-index | decompose | 1 | 0/38 | 0 | blocked | - | 0 | 0 | 0 | - |
| decompose-inspect | decompose | 2 | 0/75 | 0 | blocked | - | 0 | 0 | 0 | - |
| decompose-install | store | 5 | 9/75 | 9 | blocked | state:agent_start.py::MIN_PYTHON = (3, 13)（9 条） | 0 | 0 | 0 | - |
| decompose-register | store | 4 | 9/75 | 9 | blocked | state:agent_start.py::MIN_PYTHON = (3, 13)（9 条） | 0 | 0 | 0 | - |
| demands-list | demand_engine | 1 | 38/38 | 38 | pass | state:ai_new/modules/agent_common/demand_engine/private/_engine.py::WRITE_LIKE（38 条） | 0 | 0 | 0 | - |
| demands-manifest | demand_engine | 1 | 38/38 | 38 | pass | state:ai_new/modules/agent_common/demand_engine/private/_engine.py::WRITE_LIKE（38 条） | 0 | 0 | 0 | - |
| deploy-topology | nodes | 1 | 38/38 | 38 | pass | state:ai_new/modules/agent_common/demand_engine/private/_engine.py::WRITE_LIKE（38 条） | 0 | 0 | 0 | - |
| health-live | clock | 2 | 38/38 | 38 | pass | state:ai_new/modules/agent_common/demand_engine/private/_engine.py::WRITE_LIKE（38 条） | 0 | 0 | 0 | - |
| health-self | demand_engine | 8 | 38/38 | 38 | pass | state:ai_new/modules/agent_common/demand_engine/private/_engine.py::WRITE_LIKE（38 条） | 0 | 0 | 0 | - |
| knowledge-compose | config | 3 | 8/38 | 8 | blocked | state:ai_new/modules/agent/knowledge/private/_pure.py::def compose（8 条） | 0 | 0 | 0 | - |
| knowledge-index | store | 4 | 2/38 | 2 | blocked | state:agent_start.py::MIN_PYTHON = (3, 13)（2 条） | 0 | 0 | 1 | ai_new/modules/agent_common/store/private/_idem.py |
| knowledge-list | config | 7 | 8/38 | 8 | blocked | state:ai_new/modules/agent/knowledge/private/_pure.py::def screen（8 条） | 0 | 0 | 0 | - |
| knowledge-overview | store | 2 | 2/38 | 2 | blocked | state:agent_start.py::MIN_PYTHON = (3, 13)（2 条） | 0 | 0 | 0 | - |
| knowledge-read | config | 9 | 8/38 | 8 | blocked | state:ai_new/modules/agent/knowledge/private/_pure.py::def present（8 条） | 0 | 0 | 0 | - |
| knowledge-remove-project | config | 5 | 8/38 | 8 | blocked | state:ai_new/modules/agent/knowledge/private/_pure.py::def removed（8 条） | 0 | 0 | 0 | - |
| knowledge-search | config | 4 | 8/38 | 8 | blocked | state:ai_new/modules/agent/knowledge/private/_pure.py::def search（8 条） | 0 | 0 | 0 | - |
| knowledge-write | knowledge | 2 | 0/75 | 0 | blocked | - | 0 | 0 | 0 | - |
| library-check | store | 4 | 2/38 | 2 | blocked | state:agent_start.py::MIN_PYTHON = (3, 13)（2 条） | 0 | 0 | 0 | - |
| library-design | library | 9 | 13/75 | 13 | blocked | state:agent_start.py::MIN_PYTHON（13 条） | 0 | 0 | 0 | - |
| library-get | store | 4 | 2/38 | 2 | blocked | state:agent_start.py::MIN_PYTHON = (3, 13)（2 条） | 0 | 0 | 0 | - |
| library-list | store | 4 | 2/38 | 2 | blocked | state:agent_start.py::MIN_PYTHON = (3, 13)（2 条） | 0 | 0 | 0 | - |
| library-prompt-patch | store | 8 | 4/38 | 4 | blocked | state:agent_start.py::MIN_PYTHON = (3, 13)（4 条） | 0 | 0 | 0 | - |
| library-role-prompt | store | 6 | 2/38 | 2 | blocked | state:agent_start.py::MIN_PYTHON = (3, 13)（2 条） | 0 | 0 | 0 | - |
| library-summary | store | 4 | 2/38 | 2 | blocked | state:agent_start.py::MIN_PYTHON = (3, 13)（2 条） | 0 | 0 | 0 | - |
| llm-chat-stream | llm | 1 | 0/38 | 0 | blocked | - | 0 | 0 | 0 | - |
| llm-chat | llm | 1 | 0/38 | 0 | blocked | - | 0 | 0 | 0 | - |
| logs-index | store | 3 | 33/39 | 33 | pass | state:agent_start.py::MIN_PYTHON = (3, 13)（33 条） | 0 | 0 | 0 | - |
| message-wire | sessions | 4 | 38/38 | 38 | pass | state:ai_new/modules/agent_common/demand_engine/private/_engine.py::WRITE_LIKE（38 条） | 0 | 0 | 0 | - |
| node-bind | nodes | 2 | 75/75 | 75 | pass | state:ai_new/modules/agent/nodes/private/_pure.py::DEFAULT_TTL（75 条） | 0 | 0 | 0 | - |
| node-configure | nodes | 2 | 75/75 | 75 | pass | state:ai_new/modules/agent/nodes/private/_pure.py::DEFAULT_TTL（75 条） | 0 | 0 | 0 | - |
| nodes-acquire | nodes | 1 | 38/38 | 38 | pass | state:ai_new/modules/agent/nodes/private/_pure.py::DEFAULT_TTL（38 条） | 0 | 0 | 0 | - |
| nodes-backups | nodes | 1 | 38/38 | 38 | pass | state:ai_new/modules/agent/nodes/private/_pure.py::DEFAULT_TTL（38 条） | 0 | 0 | 0 | - |
| nodes-entry | nodes | 1 | 38/38 | 38 | pass | state:ai_new/modules/agent/nodes/private/_pure.py::DEFAULT_TTL（38 条） | 0 | 0 | 0 | - |
| nodes-fence-check | nodes | 1 | 38/38 | 38 | pass | state:ai_new/modules/agent/nodes/private/_pure.py::DEFAULT_TTL（38 条） | 0 | 0 | 0 | - |
| nodes-heartbeat | nodes | 1 | 38/38 | 38 | pass | state:ai_new/modules/agent/nodes/private/_pure.py::DEFAULT_TTL（38 条） | 0 | 0 | 0 | - |
| nodes-list | nodes | 1 | 38/38 | 38 | pass | state:ai_new/modules/agent/nodes/private/_pure.py::DEFAULT_TTL（38 条） | 0 | 0 | 0 | - |
| nodes-migrations | nodes | 1 | 38/38 | 38 | pass | state:ai_new/modules/agent/nodes/private/_pure.py::DEFAULT_TTL（38 条） | 0 | 0 | 0 | - |
| nodes-project-node | nodes | 1 | 38/38 | 38 | pass | state:ai_new/modules/agent/nodes/private/_pure.py::DEFAULT_TTL（38 条） | 0 | 0 | 0 | - |
| nodes-push-register | nodes | 2 | 38/38 | 38 | pass | state:ai_new/modules/agent/nodes/private/_pure.py::DEFAULT_TTL（38 条） | 0 | 0 | 0 | - |
| nodes-reassign | nodes | 1 | 38/38 | 38 | pass | state:ai_new/modules/agent/nodes/private/_pure.py::DEFAULT_TTL（38 条） | 0 | 0 | 0 | - |
| nodes-register | nodes | 1 | 38/38 | 38 | pass | state:ai_new/modules/agent/nodes/private/_pure.py::DEFAULT_TTL（38 条） | 0 | 0 | 0 | - |
| nodes-release | nodes | 1 | 38/38 | 38 | pass | state:ai_new/modules/agent/nodes/private/_pure.py::DEFAULT_TTL（38 条） | 0 | 0 | 0 | - |
| nodes-renew | nodes | 1 | 38/38 | 38 | pass | state:ai_new/modules/agent/nodes/private/_pure.py::DEFAULT_TTL（38 条） | 0 | 0 | 0 | - |
| nodes-role | nodes | 1 | 38/38 | 38 | pass | state:ai_new/modules/agent/nodes/private/_pure.py::DEFAULT_TTL（38 条） | 0 | 0 | 0 | - |
| ops-export | clock | 3 | 13/75 | 13 | blocked | state:ai_new/modules/agent_common/ops/private/_pure.py::from __future__ import annotations（13 条） | 0 | 0 | 0 | - |
| ops-logs | config | 8 | 8/38 | 8 | blocked | state:ai_new/modules/agent_common/ops/private/_pure.py::def tail（8 条） | 0 | 0 | 0 | - |
| ops-overview | config | 10 | 8/38 | 8 | blocked | state:ai_new/modules/agent_common/ops/private/_pure.py::def assemble（8 条） | 0 | 0 | 0 | - |
| ops-record | clock | 9 | 13/76 | 13 | blocked | state:ai_new/modules/agent_common/ops/private/_pure.py::from __future__ import annotations（13 条） | 0 | 0 | 0 | - |
| ops-scan | demand_engine | 1 | 0/38 | 0 | blocked | - | 0 | 0 | 0 | - |
| platform-contract | - | 0 | 15/28 | 15 | pass | test:test_demand_closure_platform.py::test_platform_contract_declares_cross_cutting_baselines（15 条） | 0 | 0 | 1 | ai_new/modules/agent_common/demand_engine/private/_engine.py |
| platform-ui-contract | - | 0 | 15/28 | 15 | pass | test:test_demand_closure_platform.py::test_platform_ui_contract_geometry_tokens（15 条） | 0 | 0 | 1 | ai_new/modules/agent_common/demand_engine/data/demands/platform-ui-contract.yaml |
| position-get | store | 7 | 2/38 | 2 | blocked | state:agent_start.py::MIN_PYTHON = (3, 13)（2 条） | 0 | 0 | 0 | - |
| position-list | store | 4 | 2/38 | 2 | blocked | state:agent_start.py::MIN_PYTHON = (3, 13)（2 条） | 0 | 0 | 0 | - |
| position-tools | store | 4 | 2/38 | 2 | blocked | state:agent_start.py::MIN_PYTHON = (3, 13)（2 条） | 0 | 0 | 0 | - |
| project-override-toggle | projects | 2 | 13/75 | 13 | blocked | state:agent_start.py::MIN_PYTHON（13 条） | 0 | 0 | 0 | - |
| project-positions | store | 9 | 2/38 | 2 | blocked | state:agent_start.py::MIN_PYTHON = (3, 13)（2 条） | 0 | 0 | 0 | - |
| project-skills | store | 8 | 2/38 | 2 | blocked | state:agent_start.py::MIN_PYTHON = (3, 13)（2 条） | 0 | 0 | 0 | - |
| project-tools | store | 8 | 2/38 | 2 | blocked | state:agent_start.py::MIN_PYTHON = (3, 13)（2 条） | 0 | 0 | 0 | - |
| project-tree | store | 4 | 2/38 | 2 | blocked | state:agent_start.py::MIN_PYTHON = (3, 13)（2 条） | 0 | 0 | 1 | ai_new/modules/agent_common/store/private/_idem.py |
| project-workspace | projects | 1 | 8/38 | 8 | blocked | state:agent_start.py::MIN_PYTHON（8 条） | 0 | 0 | 0 | - |
| projects-archive | projects | 2 | 13/75 | 13 | blocked | state:agent_start.py::MIN_PYTHON（13 条） | 0 | 0 | 0 | - |
| projects-create | projects | 2 | 13/75 | 13 | blocked | state:agent_start.py::MIN_PYTHON（13 条） | 0 | 0 | 1 | ai_new/modules/agent/projects/private/_pure.py |
| projects-delete | projects | 2 | 13/75 | 13 | blocked | state:agent_start.py::MIN_PYTHON（13 条） | 0 | 0 | 0 | - |
| projects-get | store | 4 | 2/38 | 2 | blocked | state:agent_start.py::MIN_PYTHON = (3, 13)（2 条） | 0 | 0 | 0 | - |
| projects-list | store | 2 | 2/38 | 2 | blocked | state:agent_start.py::MIN_PYTHON = (3, 13)（2 条） | 0 | 0 | 1 | ai_new/modules/agent_common/store/private/_idem.py |
| projects-rename | projects | 2 | 13/75 | 13 | blocked | state:agent_start.py::MIN_PYTHON（13 条） | 0 | 0 | 0 | - |
| projects-set-root | projects | 2 | 13/75 | 13 | blocked | state:agent_start.py::MIN_PYTHON（13 条） | 0 | 0 | 0 | - |
| react-run | config | 7 | 13/75 | 13 | blocked | state:ai_new/modules/agent_common/react/__init__.py::_route_run（13 条） | 0 | 0 | 0 | - |
| role-session-members | store | 4 | 2/38 | 2 | blocked | state:agent_start.py::MIN_PYTHON = (3, 13)（2 条） | 0 | 0 | 0 | - |
| role-session-message | sessions | 2 | 0/75 | 0 | blocked | - | 0 | 0 | 0 | - |
| role-session-open | config | 15 | 13/75 | 13 | blocked | state:ai_new/modules/agent/sessions/__init__.py::_route_ensure（13 条） | 0 | 0 | 0 | - |
| runtime-params | config | 1 | 38/38 | 38 | pass | state:ai_new/modules/agent_common/demand_engine/private/_engine.py::WRITE_LIKE（38 条） | 0 | 0 | 0 | - |
| sandbox-capability | sandbox | 1 | 8/38 | 8 | blocked | state:ai_new/modules/agent/sandbox/private/_pure.py::from . import _winpath（8 条） | 0 | 0 | 0 | - |
| sandbox-plan | sandbox | 1 | 8/38 | 8 | blocked | state:ai_new/modules/agent/sandbox/private/_pure.py::from . import _winpath（8 条） | 0 | 0 | 0 | - |
| secretary-autoflush | demand_engine | 1 | 0/75 | 0 | blocked | - | 0 | 0 | 0 | - |
| secretary-discard | secretary | 2 | 13/75 | 13 | blocked | state:agent_start.py::MIN_PYTHON（13 条） | 0 | 0 | 0 | - |
| secretary-flush | secretary | 3 | 13/75 | 13 | blocked | state:agent_start.py::MIN_PYTHON（13 条） | 0 | 0 | 0 | - |
| secretary-index | secretary | 1 | 8/38 | 8 | blocked | state:agent_start.py::MIN_PYTHON（8 条） | 0 | 0 | 0 | - |
| secretary-intake | secretary | 4 | 13/75 | 13 | blocked | state:agent_start.py::MIN_PYTHON（13 条） | 0 | 0 | 0 | - |
| secretary-timers | secretary | 1 | 8/38 | 8 | blocked | state:agent_start.py::MIN_PYTHON（8 条） | 0 | 0 | 0 | - |
| session-ask | demand_engine | 3 | 1/38 | 1 | blocked | test:test_flow_contract_all_roles.py::test_session_run_wires_contract_into_react（1 条） | 0 | 0 | 0 | - |
| session-destroy | store | 8 | 7/75 | 7 | blocked | state:agent_start.py::MIN_PYTHON = (3, 13)（7 条） | 0 | 0 | 0 | - |
| session-draft | runtime | 1 | 0/38 | 0 | blocked | - | 0 | 0 | 0 | - |
| session-finished | sessions | 24 | 0/75 | 0 | blocked | - | 0 | 0 | 0 | - |
| session-get | store | 5 | 2/38 | 2 | blocked | state:agent_start.py::MIN_PYTHON = (3, 13)（2 条） | 0 | 0 | 0 | - |
| session-list | store | 2 | 2/38 | 2 | blocked | state:agent_start.py::MIN_PYTHON = (3, 13)（2 条） | 0 | 0 | 1 | ai_new/modules/agent_common/store/private/_idem.py |
| session-machine | store | 9 | 7/75 | 7 | blocked | state:agent_start.py::MIN_PYTHON = (3, 13)（7 条） | 0 | 0 | 0 | - |
| session-resume | config | 5 | 13/75 | 13 | blocked | state:ai_new/modules/agent/sessions/__init__.py::_route_resume（13 条） | 0 | 0 | 0 | - |
| session-run | config | 53 | 13/75 | 13 | blocked | state:ai_new/modules/agent/sessions/__init__.py::_route_archive（13 条） | 0 | 0 | 0 | - |
| session-send | sessions | 8 | 0/38 | 0 | blocked | - | 0 | 0 | 0 | - |
| session-spawn | config | 20 | 13/75 | 13 | blocked | state:ai_new/modules/agent/sessions/__init__.py::_route_spawn（13 条） | 0 | 0 | 0 | - |
| session-state | demand_engine | 2 | 0/38 | 0 | blocked | - | 0 | 0 | 0 | - |
| session-stuck-scan | config | 5 | 13/75 | 13 | blocked | state:ai_new/modules/agent/sessions/__init__.py::_route_scan_stuck（13 条） | 0 | 0 | 0 | - |
| session-wait | sessions | 3 | 0/38 | 0 | blocked | - | 0 | 0 | 0 | - |
| skill-disable | store | 6 | 7/75 | 7 | blocked | state:agent_start.py::MIN_PYTHON = (3, 13)（7 条） | 0 | 0 | 0 | - |
| skill-enable | store | 6 | 7/75 | 7 | blocked | state:agent_start.py::MIN_PYTHON = (3, 13)（7 条） | 0 | 0 | 0 | - |
| skill-uninstall | store | 9 | 7/75 | 7 | blocked | state:agent_start.py::MIN_PYTHON = (3, 13)（7 条） | 0 | 0 | 0 | - |
| skills-list | store | 4 | 2/38 | 2 | blocked | state:agent_start.py::MIN_PYTHON = (3, 13)（2 条） | 0 | 0 | 0 | - |
| ticket-close | tickets | 2 | 75/75 | 75 | pass | state:ai_new/modules/agent/tickets/private/_pure.py::newid（75 条） | 0 | 0 | 0 | - |
| ticket-create-audit | tickets | 2 | 75/75 | 75 | pass | state:ai_new/modules/agent/tickets/private/_pure.py::newid（75 条） | 0 | 0 | 0 | - |
| ticket-create | tickets | 3 | 75/75 | 75 | pass | state:ai_new/modules/agent/tickets/private/_pure.py::newid（75 条） | 0 | 0 | 0 | - |
| ticket-file | tickets | 3 | 38/38 | 38 | pass | state:ai_new/modules/agent/tickets/private/_pure.py::newid（38 条） | 0 | 0 | 0 | - |
| ticket-files | tickets | 4 | 38/38 | 38 | pass | state:ai_new/modules/agent/tickets/private/_pure.py::newid（38 条） | 0 | 0 | 0 | - |
| ticket-freeze | tickets | 2 | 75/75 | 75 | pass | state:ai_new/modules/agent/tickets/private/_pure.py::newid（75 条） | 0 | 0 | 0 | - |
| ticket-get | tickets | 4 | 38/38 | 38 | pass | state:ai_new/modules/agent/tickets/private/_pure.py::newid（38 条） | 0 | 0 | 0 | - |
| ticket-list | config | 3 | 38/38 | 38 | pass | state:ai_new/modules/agent/tickets/private/_pure.py::newid（38 条） | 0 | 0 | 0 | - |
| ticket-message | tickets | 2 | 75/75 | 75 | pass | state:ai_new/modules/agent/tickets/private/_pure.py::newid（75 条） | 0 | 0 | 0 | - |
| ticket-note | tickets | 2 | 75/75 | 75 | pass | state:ai_new/modules/agent/tickets/private/_pure.py::newid（75 条） | 0 | 0 | 0 | - |
| ticket-role-spawn | tickets | 8 | 38/38 | 38 | pass | state:ai_new/modules/agent/tickets/private/_pure.py::newid（38 条） | 0 | 0 | 0 | - |
| ticket-role-task | tickets | 6 | 38/38 | 38 | pass | state:ai_new/modules/agent/tickets/private/_pure.py::newid（38 条） | 0 | 0 | 0 | - |
| ticket-roles | tickets | 3 | 38/38 | 38 | pass | state:ai_new/modules/agent/tickets/private/_pure.py::newid（38 条） | 0 | 0 | 0 | - |
| ticket-split | config | 5 | 75/75 | 75 | pass | state:ai_new/modules/agent/tickets/private/_pure.py::newid（75 条） | 0 | 0 | 1 | ai_new/modules/agent/tickets/private/_pure.py |
| ticket-stall-scan | config | 6 | 75/75 | 75 | pass | state:ai_new/modules/agent/tickets/private/_pure.py::newid（75 条） | 0 | 0 | 0 | - |
| ticket-thread | tickets | 11 | 38/38 | 38 | pass | state:ai_new/modules/agent/tickets/private/_pure.py::newid（38 条） | 0 | 0 | 0 | - |
| ticket-unfreeze | tickets | 2 | 75/75 | 75 | pass | state:ai_new/modules/agent/tickets/private/_pure.py::newid（75 条） | 0 | 0 | 0 | - |
| timer-create | timer | 2 | 0/75 | 0 | blocked | - | 0 | 0 | 0 | - |
| timer-delete | timer | 2 | 0/75 | 0 | blocked | - | 0 | 0 | 0 | - |
| timer-index | timer | 1 | 0/38 | 0 | blocked | - | 0 | 0 | 0 | - |
| timer-list | timer | 1 | 0/38 | 0 | blocked | - | 0 | 0 | 0 | - |
| timer-tick | config | 5 | 13/75 | 13 | blocked | state:ai_new/modules/agent/timer/__init__.py::_route_plan（13 条） | 0 | 0 | 1 | ai_new/modules/agent/timer/private/_pure.py |
| timer-toggle | timer | 2 | 0/75 | 0 | blocked | - | 0 | 0 | 0 | - |
| timer-update | timer | 2 | 0/75 | 0 | blocked | - | 0 | 0 | 0 | - |
| todo-context | todos | 1 | 8/38 | 8 | blocked | state:agent_start.py::MIN_PYTHON（8 条） | 0 | 0 | 0 | - |
| todo-write | config | 5 | 13/75 | 13 | blocked | state:ai_new/modules/agent/todos/__init__.py::_route_apply（13 条） | 0 | 0 | 0 | - |
| tool-external-run | tools | 1 | 0/38 | 0 | blocked | - | 0 | 0 | 0 | - |
| tools-deps | store | 4 | 2/38 | 2 | blocked | state:agent_start.py::MIN_PYTHON = (3, 13)（2 条） | 0 | 0 | 0 | - |
| tools-install | store | 4 | 5/38 | 5 | blocked | state:agent_start.py::MIN_PYTHON = (3, 13)（5 条） | 0 | 0 | 0 | - |
| tools-list | store | 2 | 2/38 | 2 | blocked | state:agent_start.py::MIN_PYTHON = (3, 13)（2 条） | 0 | 0 | 1 | ai_new/modules/agent_common/store/private/_idem.py |
| trace-get | trace | 1 | 8/38 | 8 | blocked | state:ai_new/modules/agent_common/trace/private/_trace.py::import queue（8 条） | 0 | 0 | 0 | - |
| trace-list | trace | 1 | 8/38 | 8 | blocked | state:ai_new/modules/agent_common/trace/private/_trace.py::import queue（8 条） | 0 | 0 | 0 | - |
| trace-slow | trace | 1 | 8/38 | 8 | blocked | state:ai_new/modules/agent_common/trace/private/_trace.py::import queue（8 条） | 0 | 0 | 0 | - |
| view-arch | - | 0 | 50/51 | 52 | pass | test:test_demand_closure_platform.py::test_platform_contract_declares_cross_cutting_baselines（52 条） | 0 | 0 | 1 | ai_new/modules/agent_common/demand_engine/data/demands/view-arch.yaml |
| view-artifacts | - | 0 | 50/51 | 52 | pass | test:test_demand_closure_platform.py::test_platform_contract_declares_cross_cutting_baselines（52 条） | 0 | 0 | 0 | - |
| view-click-machine | - | 0 | 50/51 | 52 | pass | test:test_demand_closure_platform.py::test_platform_contract_declares_cross_cutting_baselines（52 条） | 0 | 0 | 0 | - |
| view-cloud-info | - | 0 | 50/51 | 52 | pass | test:test_demand_closure_platform.py::test_platform_contract_declares_cross_cutting_baselines（52 条） | 0 | 0 | 0 | - |
| view-cloud | - | 0 | 50/51 | 52 | pass | test:test_demand_closure_platform.py::test_platform_contract_declares_cross_cutting_baselines（52 条） | 0 | 0 | 0 | - |
| view-forms | - | 0 | 50/51 | 60 | pass | test:test_demand_closure_platform.py::test_platform_contract_declares_cross_cutting_baselines（60 条） | 0 | 0 | 0 | - |
| view-knowledge-doc | - | 0 | 50/51 | 52 | pass | test:test_demand_closure_platform.py::test_platform_contract_declares_cross_cutting_baselines（52 条） | 0 | 0 | 0 | - |
| view-knowledge | - | 0 | 50/51 | 52 | pass | test:test_demand_closure_platform.py::test_platform_contract_declares_cross_cutting_baselines（52 条） | 0 | 0 | 0 | - |
| view-logs | - | 0 | 50/51 | 60 | pass | test:test_demand_closure_platform.py::test_platform_contract_declares_cross_cutting_baselines（60 条） | 0 | 0 | 0 | - |
| view-node-chat | - | 0 | 50/51 | 52 | pass | test:test_demand_closure_platform.py::test_platform_contract_declares_cross_cutting_baselines（52 条） | 0 | 0 | 0 | - |
| view-nodes | - | 0 | 50/51 | 52 | pass | test:test_demand_closure_platform.py::test_platform_contract_declares_cross_cutting_baselines（52 条） | 0 | 0 | 0 | - |
| view-ops | - | 0 | 50/51 | 52 | pass | test:test_demand_closure_platform.py::test_platform_contract_declares_cross_cutting_baselines（52 条） | 0 | 0 | 0 | - |
| view-position | - | 0 | 50/51 | 52 | pass | test:test_demand_closure_platform.py::test_platform_contract_declares_cross_cutting_baselines（52 条） | 0 | 0 | 0 | - |
| view-positions | - | 0 | 50/51 | 52 | pass | test:test_demand_closure_platform.py::test_platform_contract_declares_cross_cutting_baselines（52 条） | 0 | 0 | 0 | - |
| view-project-detail | - | 0 | 50/51 | 52 | pass | test:test_demand_closure_platform.py::test_platform_contract_declares_cross_cutting_baselines（52 条） | 0 | 0 | 0 | - |
| view-projects-list | - | 0 | 50/51 | 52 | pass | test:test_demand_closure_platform.py::test_platform_contract_declares_cross_cutting_baselines（52 条） | 0 | 0 | 0 | - |
| view-secretary-info | - | 0 | 50/51 | 52 | pass | test:test_demand_closure_platform.py::test_platform_contract_declares_cross_cutting_baselines（52 条） | 0 | 0 | 0 | - |
| view-secretary | - | 0 | 50/51 | 52 | pass | test:test_demand_closure_platform.py::test_platform_contract_declares_cross_cutting_baselines（52 条） | 0 | 0 | 0 | - |
| view-skill-chat | - | 0 | 50/51 | 52 | pass | test:test_demand_closure_platform.py::test_platform_contract_declares_cross_cutting_baselines（52 条） | 0 | 0 | 0 | - |
| view-skill-decompose | - | 0 | 50/51 | 52 | pass | test:test_demand_closure_platform.py::test_platform_contract_declares_cross_cutting_baselines（52 条） | 0 | 0 | 0 | - |
| view-skills | - | 0 | 50/51 | 52 | pass | test:test_demand_closure_platform.py::test_platform_contract_declares_cross_cutting_baselines（52 条） | 0 | 0 | 0 | - |
| view-spec | demand_engine | 1 | 0/38 | 0 | blocked | - | 0 | 0 | 0 | - |
| view-ticket-thread | - | 0 | 50/51 | 52 | pass | test:test_demand_closure_platform.py::test_platform_contract_declares_cross_cutting_baselines（52 条） | 0 | 0 | 0 | - |
| view-tickets | - | 0 | 50/51 | 52 | pass | test:test_demand_closure_platform.py::test_platform_contract_declares_cross_cutting_baselines（52 条） | 0 | 0 | 0 | - |
| view-timer | - | 0 | 50/51 | 52 | pass | test:test_demand_closure_platform.py::test_platform_contract_declares_cross_cutting_baselines（52 条） | 0 | 0 | 0 | - |
| view-tools | - | 0 | 50/51 | 52 | pass | test:test_demand_closure_platform.py::test_platform_contract_declares_cross_cutting_baselines（52 条） | 0 | 0 | 0 | - |
| view-trace | - | 0 | 50/51 | 52 | pass | test:test_demand_closure_platform.py::test_platform_contract_declares_cross_cutting_baselines（52 条） | 0 | 0 | 0 | - |
| view-traces | - | 0 | 50/51 | 52 | pass | test:test_demand_closure_platform.py::test_platform_contract_declares_cross_cutting_baselines（52 条） | 0 | 0 | 0 | - |
| view-user | - | 0 | 50/51 | 52 | pass | test:test_demand_closure_platform.py::test_platform_contract_declares_cross_cutting_baselines（52 条） | 0 | 0 | 0 | - |
| views-index | demand_engine | 1 | 38/38 | 38 | pass | state:ai_new/modules/agent_common/demand_engine/private/_engine.py::WRITE_LIKE（38 条） | 0 | 0 | 0 | - |
| views-list | demand_engine | 1 | 38/38 | 38 | pass | state:ai_new/modules/agent_common/demand_engine/private/_engine.py::WRITE_LIKE（38 条） | 0 | 0 | 0 | - |
| web-chat-reply | channel | 2 | 21/76 | 22 | blocked | test:test_channel_routes.py::test_non_user_role_skipped（22 条） | 0 | 0 | 0 | - |
| web-page | web | 6 | 0/38 | 0 | blocked | - | 0 | 0 | 0 | - |
