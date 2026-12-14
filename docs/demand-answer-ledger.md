# 需求答案台账（demand-answer-ledger）

> 本文件由 `python scripts/gen_demand_ledger.py` 生成，**不要手改**。
> 它回答一个问题：每条需求"到底答了什么、证据在哪、能不能被独立裁决"。

## 汇总

| 指标 | 值 |
|---|---:|
| 需求总数 | 201 |
| 状态 pass（语义成立 >0 且无待裁） | 0 |
| 状态 structural-pass（结构合规、语义未裁，**不算 pass**） | 77 |
| 状态 contested（存在独立驳回） | 0 |
| 状态 unimplemented（整条未答） | 0 |
| 状态 blocked（仍有欠答） | 124 |
| 题量 / 已答 | 10131 / 4570 |
| 部分 / 未指定 / 独立确认豁免 | 0 / 5304 / 0 |
| 引用总数 / 唯一引用 / 已核验 | 8950 / 3379 / 3263 |
| 豁免（na）/ 语义成立 / 待裁决 / 驳回 | 257 / 0 / 4570 / 0 |
| ghost（需求声明、代码无实现） | 0 |
| undeclared（代码有、无需求声明） | 131 |

**口径**：
- 欠答来自 `tools/demand/pairing.py`，与门禁、队列同一计算；退休题不计欠答。
- 已核验只说明"锚点解析得到"，不说明判据忠于承诺；语义成立要独立岗位回执（`tools/demand/semantic_verdict.py`），缺回执一律进"待裁决"。
- 唯一引用按每项需求去重后求和。集中复用仅作抽查线索。结构豁免单列，
  不计通过。
- `ghost` / `undeclared` 是双向差集闸的证据列；杀死变异数只有清单存在时才非 0。

## 逐条

| 需求ID | 模块 | do 步数 | 题量 | 欠答 | 豁免 | 引用总数 | 唯一引用 | 已核验 | 语义成立 | 待裁决 | 状态 | ghost | undeclared | 杀死变异数 | 变异点 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---|
| api-notify | api | 1 | 38 | 10 | 0 | 28 | 28 | 28 | 0 | 28 | blocked | 0 | 0 | 0 | - |
| api-snapshot | api | 1 | 38 | 0 | 0 | 38 | 38 | 38 | 0 | 38 | structural-pass | 0 | 0 | 0 | - |
| archive-gc | archive | 3 | 75 | 0 | 0 | 75 | 75 | 75 | 0 | 75 | structural-pass | 0 | 0 | 0 | - |
| archive-observability | archive | 1 | 38 | 0 | 0 | 38 | 38 | 38 | 0 | 38 | structural-pass | 0 | 0 | 0 | - |
| archive-transparent-read | archive | 2 | 38 | 0 | 0 | 38 | 38 | 38 | 0 | 38 | structural-pass | 0 | 0 | 0 | - |
| artifacts-index | store | 3 | 38 | 8 | 6 | 24 | 15 | 15 | 0 | 24 | blocked | 0 | 0 | 1 | ai_new/modules/agent_common/store/private/_idem.py |
| artifacts-list | config | 6 | 38 | 8 | 2 | 28 | 17 | 17 | 0 | 28 | blocked | 0 | 0 | 0 | - |
| artifacts-read | config | 10 | 38 | 30 | 0 | 30 | 8 | 7 | 0 | 8 | blocked | 0 | 0 | 0 | - |
| artifacts-stats | store | 2 | 38 | 30 | 6 | 24 | 3 | 2 | 0 | 2 | blocked | 0 | 0 | 0 | - |
| artifacts-write | artifacts | 2 | 75 | 75 | 0 | 62 | 1 | 0 | 0 | 0 | blocked | 0 | 0 | 0 | - |
| asr-transcribe | codec | 2 | 38 | 30 | 0 | 30 | 6 | 5 | 0 | 8 | blocked | 0 | 0 | 0 | - |
| auth-change-password | auth | 1 | 38 | 30 | 0 | 30 | 5 | 4 | 0 | 8 | blocked | 0 | 0 | 0 | - |
| auth-login | auth | 2 | 75 | 61 | 0 | 75 | 7 | 6 | 0 | 14 | blocked | 0 | 0 | 0 | - |
| auth-logout | auth | 2 | 38 | 8 | 0 | 30 | 13 | 13 | 0 | 30 | blocked | 0 | 0 | 0 | - |
| auth-status | auth | 1 | 38 | 8 | 0 | 30 | 9 | 9 | 0 | 30 | blocked | 0 | 0 | 0 | - |
| channel-list | store | 2 | 38 | 30 | 6 | 24 | 3 | 2 | 0 | 2 | blocked | 0 | 0 | 0 | - |
| channel-post | channel | 2 | 75 | 49 | 0 | 62 | 6 | 5 | 0 | 26 | blocked | 0 | 0 | 0 | - |
| channel-since | channel | 1 | 38 | 22 | 0 | 22 | 4 | 3 | 0 | 16 | blocked | 0 | 0 | 0 | - |
| channel-tail | config | 3 | 38 | 14 | 0 | 30 | 10 | 9 | 0 | 24 | blocked | 0 | 0 | 0 | - |
| click-machine | demand_engine | 1 | 38 | 36 | 0 | 21 | 9 | 9 | 0 | 2 | blocked | 0 | 0 | 0 | - |
| cloud-audit-list | cloud | 1 | 38 | 30 | 0 | 30 | 8 | 7 | 0 | 8 | blocked | 0 | 0 | 0 | - |
| cloud-configure | cloud | 4 | 75 | 62 | 0 | 75 | 11 | 10 | 0 | 13 | blocked | 0 | 0 | 0 | - |
| cloud-connection-test | cloud | 1 | 38 | 30 | 0 | 30 | 8 | 7 | 0 | 8 | blocked | 0 | 0 | 1 | ai_new/modules/agent/cloud/__init__.py |
| cloud-probe-roundtrip | cloud | 1 | 38 | 30 | 0 | 30 | 8 | 7 | 0 | 8 | blocked | 0 | 0 | 0 | - |
| cloud-profile-delete | cloud | 2 | 75 | 62 | 0 | 75 | 9 | 8 | 0 | 13 | blocked | 0 | 0 | 0 | - |
| cloud-profile-get | cloud | 1 | 38 | 30 | 0 | 30 | 7 | 6 | 0 | 8 | blocked | 0 | 0 | 0 | - |
| cloud-profile-list | cloud | 1 | 38 | 30 | 0 | 30 | 7 | 6 | 0 | 8 | blocked | 0 | 0 | 0 | - |
| cloud-profile-save | cloud | 2 | 75 | 62 | 0 | 75 | 11 | 10 | 0 | 13 | blocked | 0 | 0 | 0 | - |
| cloud-profile-switch | cloud | 2 | 75 | 62 | 0 | 75 | 9 | 8 | 0 | 13 | blocked | 0 | 0 | 0 | - |
| cloud-project-status | cloud | 1 | 38 | 30 | 0 | 30 | 8 | 7 | 0 | 8 | blocked | 0 | 0 | 0 | - |
| cloud-provider-list | cloud | 1 | 38 | 30 | 0 | 30 | 9 | 8 | 0 | 8 | blocked | 0 | 0 | 0 | - |
| cloud-status | cloud | 1 | 38 | 30 | 0 | 30 | 9 | 8 | 0 | 8 | blocked | 0 | 0 | 0 | - |
| cloud-sync-plan | cloud | 1 | 38 | 30 | 0 | 30 | 8 | 7 | 0 | 8 | blocked | 0 | 0 | 0 | - |
| cloud-sync-run | cloud | 2 | 75 | 62 | 0 | 75 | 10 | 9 | 0 | 13 | blocked | 0 | 0 | 1 | ai_new/modules/agent/cloud/__init__.py |
| console-chrome | demand_engine | 1 | 38 | 32 | 0 | 22 | 8 | 8 | 0 | 6 | blocked | 0 | 0 | 0 | - |
| console-shell | demand_engine | 1 | 38 | 32 | 0 | 22 | 9 | 9 | 0 | 6 | blocked | 0 | 0 | 0 | - |
| decompose-deps | decompose | 2 | 75 | 75 | 0 | 62 | 1 | 0 | 0 | 0 | blocked | 0 | 0 | 0 | - |
| decompose-index | decompose | 1 | 38 | 38 | 0 | 22 | 1 | 0 | 0 | 0 | blocked | 0 | 0 | 0 | - |
| decompose-inspect | decompose | 2 | 75 | 75 | 0 | 62 | 1 | 0 | 0 | 0 | blocked | 0 | 0 | 0 | - |
| decompose-install | store | 5 | 75 | 62 | 4 | 71 | 9 | 8 | 0 | 9 | blocked | 0 | 0 | 0 | - |
| decompose-register | store | 4 | 75 | 62 | 4 | 71 | 9 | 8 | 0 | 9 | blocked | 0 | 0 | 0 | - |
| demands-list | demand_engine | 1 | 38 | 0 | 0 | 38 | 38 | 38 | 0 | 38 | structural-pass | 0 | 0 | 0 | - |
| demands-manifest | demand_engine | 1 | 38 | 0 | 0 | 38 | 38 | 38 | 0 | 38 | structural-pass | 0 | 0 | 0 | - |
| deploy-topology | nodes | 1 | 38 | 0 | 0 | 38 | 38 | 38 | 0 | 38 | structural-pass | 0 | 0 | 0 | - |
| health-live | clock | 2 | 38 | 0 | 0 | 38 | 38 | 38 | 0 | 38 | structural-pass | 0 | 0 | 0 | - |
| health-self | demand_engine | 8 | 38 | 0 | 0 | 38 | 38 | 38 | 0 | 38 | structural-pass | 0 | 0 | 0 | - |
| knowledge-compose | config | 3 | 38 | 30 | 0 | 30 | 8 | 7 | 0 | 8 | blocked | 0 | 0 | 0 | - |
| knowledge-index | store | 4 | 38 | 30 | 6 | 24 | 3 | 2 | 0 | 2 | blocked | 0 | 0 | 1 | ai_new/modules/agent_common/store/private/_idem.py |
| knowledge-list | config | 7 | 38 | 30 | 0 | 30 | 8 | 7 | 0 | 8 | blocked | 0 | 0 | 0 | - |
| knowledge-overview | store | 2 | 38 | 30 | 6 | 24 | 3 | 2 | 0 | 2 | blocked | 0 | 0 | 0 | - |
| knowledge-read | config | 9 | 38 | 30 | 0 | 30 | 8 | 7 | 0 | 8 | blocked | 0 | 0 | 0 | - |
| knowledge-remove-project | config | 5 | 38 | 30 | 0 | 30 | 8 | 7 | 0 | 8 | blocked | 0 | 0 | 0 | - |
| knowledge-search | config | 4 | 38 | 30 | 0 | 30 | 8 | 7 | 0 | 8 | blocked | 0 | 0 | 0 | - |
| knowledge-write | knowledge | 2 | 75 | 75 | 0 | 62 | 1 | 0 | 0 | 0 | blocked | 0 | 0 | 0 | - |
| library-check | store | 4 | 38 | 30 | 6 | 24 | 3 | 2 | 0 | 2 | blocked | 0 | 0 | 0 | - |
| library-design | library | 9 | 75 | 62 | 0 | 75 | 6 | 5 | 0 | 13 | blocked | 0 | 0 | 0 | - |
| library-get | store | 4 | 38 | 30 | 6 | 24 | 3 | 2 | 0 | 2 | blocked | 0 | 0 | 0 | - |
| library-list | store | 4 | 38 | 30 | 6 | 24 | 3 | 2 | 0 | 2 | blocked | 0 | 0 | 0 | - |
| library-prompt-patch | store | 8 | 38 | 30 | 4 | 26 | 5 | 4 | 0 | 4 | blocked | 0 | 0 | 0 | - |
| library-role-prompt | store | 6 | 38 | 30 | 6 | 24 | 3 | 2 | 0 | 2 | blocked | 0 | 0 | 0 | - |
| library-summary | store | 4 | 38 | 30 | 6 | 24 | 3 | 2 | 0 | 2 | blocked | 0 | 0 | 0 | - |
| llm-chat-stream | llm | 1 | 38 | 38 | 0 | 22 | 1 | 0 | 0 | 0 | blocked | 0 | 0 | 0 | - |
| llm-chat | llm | 1 | 38 | 38 | 0 | 22 | 1 | 0 | 0 | 0 | blocked | 0 | 0 | 0 | - |
| logs-index | store | 3 | 39 | 0 | 6 | 33 | 19 | 19 | 0 | 33 | structural-pass | 0 | 0 | 0 | - |
| message-wire | sessions | 4 | 38 | 0 | 0 | 38 | 38 | 38 | 0 | 38 | structural-pass | 0 | 0 | 0 | - |
| node-bind | nodes | 2 | 75 | 0 | 0 | 75 | 75 | 75 | 0 | 75 | structural-pass | 0 | 0 | 0 | - |
| node-configure | nodes | 2 | 75 | 0 | 0 | 75 | 75 | 75 | 0 | 75 | structural-pass | 0 | 0 | 0 | - |
| nodes-acquire | nodes | 1 | 38 | 0 | 0 | 38 | 38 | 38 | 0 | 38 | structural-pass | 0 | 0 | 0 | - |
| nodes-backups | nodes | 1 | 38 | 0 | 0 | 38 | 38 | 38 | 0 | 38 | structural-pass | 0 | 0 | 0 | - |
| nodes-entry | nodes | 1 | 38 | 0 | 0 | 38 | 38 | 38 | 0 | 38 | structural-pass | 0 | 0 | 0 | - |
| nodes-fence-check | nodes | 1 | 38 | 0 | 0 | 38 | 38 | 38 | 0 | 38 | structural-pass | 0 | 0 | 0 | - |
| nodes-heartbeat | nodes | 1 | 38 | 0 | 0 | 38 | 38 | 38 | 0 | 38 | structural-pass | 0 | 0 | 0 | - |
| nodes-list | nodes | 1 | 38 | 0 | 0 | 38 | 38 | 38 | 0 | 38 | structural-pass | 0 | 0 | 0 | - |
| nodes-migrations | nodes | 1 | 38 | 0 | 0 | 38 | 38 | 38 | 0 | 38 | structural-pass | 0 | 0 | 0 | - |
| nodes-project-node | nodes | 1 | 38 | 0 | 0 | 38 | 38 | 38 | 0 | 38 | structural-pass | 0 | 0 | 0 | - |
| nodes-push-register | nodes | 2 | 38 | 0 | 0 | 38 | 38 | 38 | 0 | 38 | structural-pass | 0 | 0 | 0 | - |
| nodes-reassign | nodes | 1 | 38 | 0 | 0 | 38 | 38 | 38 | 0 | 38 | structural-pass | 0 | 0 | 0 | - |
| nodes-register | nodes | 1 | 38 | 0 | 0 | 38 | 38 | 38 | 0 | 38 | structural-pass | 0 | 0 | 0 | - |
| nodes-release | nodes | 1 | 38 | 0 | 0 | 38 | 38 | 38 | 0 | 38 | structural-pass | 0 | 0 | 0 | - |
| nodes-renew | nodes | 1 | 38 | 0 | 0 | 38 | 38 | 38 | 0 | 38 | structural-pass | 0 | 0 | 0 | - |
| nodes-role | nodes | 1 | 38 | 0 | 0 | 38 | 38 | 38 | 0 | 38 | structural-pass | 0 | 0 | 0 | - |
| ops-export | clock | 3 | 75 | 62 | 0 | 75 | 8 | 7 | 0 | 13 | blocked | 0 | 0 | 0 | - |
| ops-logs | config | 8 | 38 | 30 | 0 | 38 | 8 | 7 | 0 | 8 | blocked | 0 | 0 | 0 | - |
| ops-overview | config | 10 | 38 | 30 | 0 | 30 | 8 | 7 | 0 | 8 | blocked | 0 | 0 | 0 | - |
| ops-record | clock | 9 | 76 | 63 | 0 | 76 | 7 | 6 | 0 | 13 | blocked | 0 | 0 | 0 | - |
| ops-scan | demand_engine | 1 | 38 | 38 | 0 | 22 | 1 | 0 | 0 | 0 | blocked | 0 | 0 | 0 | - |
| platform-contract | - | 0 | 28 | 0 | 13 | 15 | 8 | 8 | 0 | 15 | structural-pass | 0 | 0 | 1 | ai_new/modules/agent_common/demand_engine/private/_engine.py |
| platform-ui-contract | - | 0 | 28 | 0 | 13 | 15 | 8 | 8 | 0 | 15 | structural-pass | 0 | 0 | 1 | ai_new/modules/agent_common/demand_engine/data/demands/platform-ui-contract.yaml |
| position-get | store | 7 | 38 | 30 | 6 | 24 | 3 | 2 | 0 | 2 | blocked | 0 | 0 | 0 | - |
| position-list | store | 4 | 38 | 30 | 6 | 24 | 3 | 2 | 0 | 2 | blocked | 0 | 0 | 0 | - |
| position-tools | store | 4 | 38 | 30 | 6 | 24 | 3 | 2 | 0 | 2 | blocked | 0 | 0 | 0 | - |
| project-override-toggle | projects | 2 | 75 | 62 | 0 | 75 | 6 | 5 | 0 | 13 | blocked | 0 | 0 | 0 | - |
| project-positions | store | 9 | 38 | 30 | 6 | 24 | 3 | 2 | 0 | 2 | blocked | 0 | 0 | 0 | - |
| project-skills | store | 8 | 38 | 30 | 6 | 24 | 3 | 2 | 0 | 2 | blocked | 0 | 0 | 0 | - |
| project-tools | store | 8 | 38 | 30 | 6 | 24 | 3 | 2 | 0 | 2 | blocked | 0 | 0 | 0 | - |
| project-tree | store | 4 | 38 | 30 | 6 | 24 | 3 | 2 | 0 | 2 | blocked | 0 | 0 | 1 | ai_new/modules/agent_common/store/private/_idem.py |
| project-workspace | projects | 1 | 38 | 30 | 0 | 30 | 5 | 4 | 0 | 8 | blocked | 0 | 0 | 0 | - |
| projects-archive | projects | 2 | 75 | 62 | 0 | 75 | 7 | 6 | 0 | 13 | blocked | 0 | 0 | 0 | - |
| projects-create | projects | 2 | 75 | 62 | 0 | 75 | 6 | 5 | 0 | 13 | blocked | 0 | 0 | 1 | ai_new/modules/agent/projects/private/_pure.py |
| projects-delete | projects | 2 | 75 | 62 | 0 | 75 | 6 | 5 | 0 | 13 | blocked | 0 | 0 | 0 | - |
| projects-get | store | 4 | 38 | 30 | 6 | 24 | 3 | 2 | 0 | 2 | blocked | 0 | 0 | 0 | - |
| projects-list | store | 2 | 38 | 30 | 6 | 24 | 3 | 2 | 0 | 2 | blocked | 0 | 0 | 1 | ai_new/modules/agent_common/store/private/_idem.py |
| projects-rename | projects | 2 | 75 | 62 | 0 | 75 | 7 | 6 | 0 | 13 | blocked | 0 | 0 | 0 | - |
| projects-set-root | projects | 2 | 75 | 62 | 0 | 75 | 6 | 5 | 0 | 13 | blocked | 0 | 0 | 0 | - |
| react-run | config | 7 | 75 | 62 | 0 | 75 | 8 | 7 | 0 | 13 | blocked | 0 | 0 | 0 | - |
| role-session-members | store | 4 | 38 | 30 | 6 | 24 | 3 | 2 | 0 | 2 | blocked | 0 | 0 | 0 | - |
| role-session-message | sessions | 2 | 75 | 75 | 0 | 62 | 1 | 0 | 0 | 0 | blocked | 0 | 0 | 0 | - |
| role-session-open | config | 15 | 75 | 62 | 0 | 75 | 8 | 7 | 0 | 13 | blocked | 0 | 0 | 0 | - |
| runtime-params | config | 1 | 38 | 0 | 0 | 38 | 38 | 38 | 0 | 38 | structural-pass | 0 | 0 | 0 | - |
| sandbox-capability | sandbox | 1 | 38 | 30 | 0 | 30 | 6 | 5 | 0 | 8 | blocked | 0 | 0 | 0 | - |
| sandbox-plan | sandbox | 1 | 38 | 30 | 0 | 30 | 7 | 6 | 0 | 8 | blocked | 0 | 0 | 0 | - |
| secretary-autoflush | demand_engine | 1 | 75 | 75 | 0 | 62 | 1 | 0 | 0 | 0 | blocked | 0 | 0 | 0 | - |
| secretary-discard | secretary | 2 | 75 | 62 | 0 | 75 | 7 | 6 | 0 | 13 | blocked | 0 | 0 | 0 | - |
| secretary-flush | secretary | 3 | 75 | 62 | 0 | 75 | 6 | 5 | 0 | 13 | blocked | 0 | 0 | 0 | - |
| secretary-index | secretary | 1 | 38 | 30 | 0 | 30 | 5 | 4 | 0 | 8 | blocked | 0 | 0 | 0 | - |
| secretary-intake | secretary | 4 | 75 | 62 | 0 | 75 | 7 | 6 | 0 | 13 | blocked | 0 | 0 | 0 | - |
| secretary-timers | secretary | 1 | 38 | 30 | 0 | 30 | 5 | 4 | 0 | 8 | blocked | 0 | 0 | 0 | - |
| session-ask | demand_engine | 3 | 38 | 37 | 0 | 22 | 2 | 1 | 0 | 1 | blocked | 0 | 0 | 0 | - |
| session-destroy | store | 8 | 75 | 62 | 6 | 69 | 7 | 6 | 0 | 7 | blocked | 0 | 0 | 0 | - |
| session-draft | runtime | 1 | 38 | 38 | 0 | 22 | 1 | 0 | 0 | 0 | blocked | 0 | 0 | 0 | - |
| session-finished | sessions | 24 | 75 | 75 | 0 | 62 | 1 | 0 | 0 | 0 | blocked | 0 | 0 | 0 | - |
| session-get | store | 5 | 38 | 30 | 6 | 24 | 3 | 2 | 0 | 2 | blocked | 0 | 0 | 0 | - |
| session-list | store | 2 | 38 | 30 | 6 | 24 | 3 | 2 | 0 | 2 | blocked | 0 | 0 | 1 | ai_new/modules/agent_common/store/private/_idem.py |
| session-machine | store | 9 | 75 | 62 | 6 | 69 | 7 | 6 | 0 | 7 | blocked | 0 | 0 | 0 | - |
| session-resume | config | 5 | 75 | 62 | 0 | 75 | 8 | 7 | 0 | 13 | blocked | 0 | 0 | 0 | - |
| session-run | config | 53 | 75 | 62 | 0 | 75 | 8 | 7 | 0 | 13 | blocked | 0 | 0 | 0 | - |
| session-send | sessions | 8 | 38 | 38 | 0 | 30 | 1 | 0 | 0 | 0 | blocked | 0 | 0 | 0 | - |
| session-spawn | config | 20 | 75 | 62 | 0 | 75 | 8 | 7 | 0 | 13 | blocked | 0 | 0 | 0 | - |
| session-state | demand_engine | 2 | 38 | 38 | 0 | 22 | 1 | 0 | 0 | 0 | blocked | 0 | 0 | 0 | - |
| session-stuck-scan | config | 5 | 75 | 62 | 0 | 75 | 8 | 7 | 0 | 13 | blocked | 0 | 0 | 0 | - |
| session-wait | sessions | 3 | 38 | 38 | 0 | 22 | 1 | 0 | 0 | 0 | blocked | 0 | 0 | 0 | - |
| skill-disable | store | 6 | 75 | 62 | 6 | 69 | 7 | 6 | 0 | 7 | blocked | 0 | 0 | 0 | - |
| skill-enable | store | 6 | 75 | 62 | 6 | 69 | 7 | 6 | 0 | 7 | blocked | 0 | 0 | 0 | - |
| skill-uninstall | store | 9 | 75 | 62 | 6 | 69 | 7 | 6 | 0 | 7 | blocked | 0 | 0 | 0 | - |
| skills-list | store | 4 | 38 | 30 | 6 | 24 | 3 | 2 | 0 | 2 | blocked | 0 | 0 | 0 | - |
| ticket-close | tickets | 2 | 75 | 0 | 0 | 75 | 75 | 75 | 0 | 75 | structural-pass | 0 | 0 | 0 | - |
| ticket-create-audit | tickets | 2 | 75 | 0 | 0 | 75 | 75 | 75 | 0 | 75 | structural-pass | 0 | 0 | 0 | - |
| ticket-create | tickets | 3 | 75 | 0 | 0 | 75 | 75 | 75 | 0 | 75 | structural-pass | 0 | 0 | 0 | - |
| ticket-file | tickets | 3 | 38 | 0 | 0 | 38 | 38 | 38 | 0 | 38 | structural-pass | 0 | 0 | 0 | - |
| ticket-files | tickets | 4 | 38 | 0 | 0 | 38 | 38 | 38 | 0 | 38 | structural-pass | 0 | 0 | 0 | - |
| ticket-freeze | tickets | 2 | 75 | 0 | 0 | 75 | 75 | 75 | 0 | 75 | structural-pass | 0 | 0 | 0 | - |
| ticket-get | tickets | 4 | 38 | 0 | 0 | 38 | 38 | 38 | 0 | 38 | structural-pass | 0 | 0 | 0 | - |
| ticket-list | config | 3 | 38 | 0 | 0 | 38 | 38 | 38 | 0 | 38 | structural-pass | 0 | 0 | 0 | - |
| ticket-message | tickets | 2 | 75 | 0 | 0 | 75 | 75 | 75 | 0 | 75 | structural-pass | 0 | 0 | 0 | - |
| ticket-note | tickets | 2 | 75 | 0 | 0 | 75 | 75 | 75 | 0 | 75 | structural-pass | 0 | 0 | 0 | - |
| ticket-role-spawn | tickets | 8 | 38 | 0 | 0 | 38 | 38 | 38 | 0 | 38 | structural-pass | 0 | 0 | 0 | - |
| ticket-role-task | tickets | 6 | 38 | 0 | 0 | 38 | 38 | 38 | 0 | 38 | structural-pass | 0 | 0 | 0 | - |
| ticket-roles | tickets | 3 | 38 | 0 | 0 | 38 | 38 | 38 | 0 | 38 | structural-pass | 0 | 0 | 0 | - |
| ticket-split | config | 5 | 75 | 0 | 0 | 75 | 75 | 75 | 0 | 75 | structural-pass | 0 | 0 | 1 | ai_new/modules/agent/tickets/private/_pure.py |
| ticket-stall-scan | config | 6 | 75 | 0 | 0 | 75 | 75 | 75 | 0 | 75 | structural-pass | 0 | 0 | 0 | - |
| ticket-thread | tickets | 11 | 38 | 0 | 0 | 38 | 38 | 38 | 0 | 38 | structural-pass | 0 | 0 | 0 | - |
| ticket-unfreeze | tickets | 2 | 75 | 0 | 0 | 75 | 75 | 75 | 0 | 75 | structural-pass | 0 | 0 | 0 | - |
| timer-create | timer | 2 | 75 | 75 | 0 | 62 | 1 | 0 | 0 | 0 | blocked | 0 | 0 | 0 | - |
| timer-delete | timer | 2 | 75 | 75 | 0 | 62 | 1 | 0 | 0 | 0 | blocked | 0 | 0 | 0 | - |
| timer-index | timer | 1 | 38 | 38 | 0 | 22 | 1 | 0 | 0 | 0 | blocked | 0 | 0 | 0 | - |
| timer-list | timer | 1 | 38 | 38 | 0 | 22 | 1 | 0 | 0 | 0 | blocked | 0 | 0 | 0 | - |
| timer-tick | config | 5 | 75 | 62 | 0 | 75 | 8 | 7 | 0 | 13 | blocked | 0 | 0 | 1 | ai_new/modules/agent/timer/private/_pure.py |
| timer-toggle | timer | 2 | 75 | 75 | 0 | 62 | 1 | 0 | 0 | 0 | blocked | 0 | 0 | 0 | - |
| timer-update | timer | 2 | 75 | 75 | 0 | 62 | 1 | 0 | 0 | 0 | blocked | 0 | 0 | 0 | - |
| todo-context | todos | 1 | 38 | 30 | 0 | 30 | 6 | 5 | 0 | 8 | blocked | 0 | 0 | 0 | - |
| todo-write | config | 5 | 75 | 62 | 0 | 75 | 8 | 7 | 0 | 13 | blocked | 0 | 0 | 0 | - |
| tool-external-run | tools | 1 | 38 | 38 | 0 | 22 | 1 | 0 | 0 | 0 | blocked | 0 | 0 | 0 | - |
| tools-deps | store | 4 | 38 | 30 | 6 | 24 | 3 | 2 | 0 | 2 | blocked | 0 | 0 | 0 | - |
| tools-install | store | 4 | 38 | 30 | 3 | 27 | 6 | 5 | 0 | 5 | blocked | 0 | 0 | 0 | - |
| tools-list | store | 2 | 38 | 30 | 6 | 24 | 3 | 2 | 0 | 2 | blocked | 0 | 0 | 1 | ai_new/modules/agent_common/store/private/_idem.py |
| trace-get | trace | 1 | 38 | 30 | 0 | 30 | 8 | 7 | 0 | 8 | blocked | 0 | 0 | 0 | - |
| trace-list | trace | 1 | 38 | 30 | 0 | 30 | 6 | 5 | 0 | 8 | blocked | 0 | 0 | 0 | - |
| trace-slow | trace | 1 | 38 | 30 | 0 | 30 | 6 | 5 | 0 | 8 | blocked | 0 | 0 | 0 | - |
| view-arch | - | 0 | 51 | 0 | 1 | 50 | 16 | 16 | 0 | 50 | structural-pass | 0 | 0 | 1 | ai_new/modules/agent_common/demand_engine/data/demands/view-arch.yaml |
| view-artifacts | - | 0 | 51 | 0 | 1 | 50 | 16 | 16 | 0 | 50 | structural-pass | 0 | 0 | 0 | - |
| view-click-machine | - | 0 | 51 | 0 | 1 | 50 | 16 | 16 | 0 | 50 | structural-pass | 0 | 0 | 0 | - |
| view-cloud-info | - | 0 | 51 | 0 | 1 | 50 | 16 | 16 | 0 | 50 | structural-pass | 0 | 0 | 0 | - |
| view-cloud | - | 0 | 51 | 0 | 1 | 50 | 16 | 16 | 0 | 50 | structural-pass | 0 | 0 | 0 | - |
| view-forms | - | 0 | 51 | 0 | 1 | 50 | 16 | 16 | 0 | 50 | structural-pass | 0 | 0 | 0 | - |
| view-knowledge-doc | - | 0 | 51 | 0 | 1 | 50 | 16 | 16 | 0 | 50 | structural-pass | 0 | 0 | 0 | - |
| view-knowledge | - | 0 | 51 | 0 | 1 | 50 | 16 | 16 | 0 | 50 | structural-pass | 0 | 0 | 0 | - |
| view-logs | - | 0 | 51 | 0 | 1 | 50 | 16 | 16 | 0 | 50 | structural-pass | 0 | 0 | 0 | - |
| view-node-chat | - | 0 | 51 | 0 | 1 | 50 | 16 | 16 | 0 | 50 | structural-pass | 0 | 0 | 0 | - |
| view-nodes | - | 0 | 51 | 0 | 1 | 50 | 16 | 16 | 0 | 50 | structural-pass | 0 | 0 | 0 | - |
| view-ops | - | 0 | 51 | 0 | 1 | 50 | 17 | 17 | 0 | 50 | structural-pass | 0 | 0 | 0 | - |
| view-position | - | 0 | 51 | 0 | 1 | 50 | 16 | 16 | 0 | 50 | structural-pass | 0 | 0 | 0 | - |
| view-positions | - | 0 | 51 | 0 | 1 | 50 | 16 | 16 | 0 | 50 | structural-pass | 0 | 0 | 0 | - |
| view-project-detail | - | 0 | 51 | 0 | 1 | 50 | 17 | 17 | 0 | 50 | structural-pass | 0 | 0 | 0 | - |
| view-projects-list | - | 0 | 51 | 0 | 1 | 50 | 17 | 17 | 0 | 50 | structural-pass | 0 | 0 | 0 | - |
| view-secretary-info | - | 0 | 51 | 0 | 1 | 50 | 16 | 16 | 0 | 50 | structural-pass | 0 | 0 | 0 | - |
| view-secretary | - | 0 | 51 | 0 | 1 | 50 | 16 | 16 | 0 | 50 | structural-pass | 0 | 0 | 0 | - |
| view-skill-chat | - | 0 | 51 | 0 | 1 | 50 | 16 | 16 | 0 | 50 | structural-pass | 0 | 0 | 0 | - |
| view-skill-decompose | - | 0 | 51 | 0 | 1 | 50 | 16 | 16 | 0 | 50 | structural-pass | 0 | 0 | 0 | - |
| view-skills | - | 0 | 51 | 0 | 1 | 50 | 17 | 17 | 0 | 50 | structural-pass | 0 | 0 | 0 | - |
| view-spec | demand_engine | 1 | 38 | 38 | 0 | 22 | 1 | 0 | 0 | 0 | blocked | 0 | 0 | 0 | - |
| view-ticket-thread | - | 0 | 51 | 0 | 1 | 50 | 17 | 17 | 0 | 50 | structural-pass | 0 | 0 | 0 | - |
| view-tickets | - | 0 | 51 | 0 | 1 | 50 | 16 | 16 | 0 | 50 | structural-pass | 0 | 0 | 0 | - |
| view-timer | - | 0 | 51 | 0 | 1 | 50 | 17 | 17 | 0 | 50 | structural-pass | 0 | 0 | 0 | - |
| view-tools | - | 0 | 51 | 0 | 1 | 50 | 16 | 16 | 0 | 50 | structural-pass | 0 | 0 | 0 | - |
| view-trace | - | 0 | 51 | 0 | 1 | 50 | 16 | 16 | 0 | 50 | structural-pass | 0 | 0 | 0 | - |
| view-traces | - | 0 | 51 | 0 | 1 | 50 | 16 | 16 | 0 | 50 | structural-pass | 0 | 0 | 0 | - |
| view-user | - | 0 | 51 | 0 | 1 | 50 | 17 | 17 | 0 | 50 | structural-pass | 0 | 0 | 0 | - |
| views-index | demand_engine | 1 | 38 | 0 | 0 | 38 | 38 | 38 | 0 | 38 | structural-pass | 0 | 0 | 0 | - |
| views-list | demand_engine | 1 | 38 | 0 | 0 | 38 | 38 | 38 | 0 | 38 | structural-pass | 0 | 0 | 0 | - |
| web-chat-reply | channel | 2 | 76 | 55 | 0 | 63 | 6 | 5 | 0 | 21 | blocked | 0 | 0 | 0 | - |
| web-page | web | 6 | 38 | 38 | 0 | 22 | 1 | 0 | 0 | 0 | blocked | 0 | 0 | 0 | - |
