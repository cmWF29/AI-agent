<!-- 由 scripts/gate_demand_tests.py 生成，勿手改；改了跑 --write 刷新 -->

# 需求 → 用例语义映射

共 205 条需求，23 个检查项；每条需求至少被一个具体用例节点覆盖。

| 需求 | 业务域 | 检查项 | 用例节点 | 最终状态断言 |
| --- | --- | --- | --- | --- |
| api-notify | core | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| api-snapshot | core | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| archive-gc | archive | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| archive-gc | archive | archive | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| archive-observability | archive | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| archive-observability | archive | archive | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| archive-transparent-read | archive | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| archive-transparent-read | archive | archive | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| artifacts-index | artifact | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| artifacts-list | artifact | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| artifacts-read | artifact | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| artifacts-stats | artifact | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| artifacts-write | artifact | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| artifacts-write | artifact | agent-bench | cross-module-final-state | 知识正文/交付件正文/工单 closed/项目 archived 四处落盘读回 |
| asr-transcribe | asr | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| asr-transcribe | asr | boundaries | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| auth-change-password | auth | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| auth-change-password | auth | boundaries | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| auth-change-password | auth | http-gate | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| auth-login | auth | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| auth-login | auth | boundaries | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| auth-login | auth | http-gate | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| auth-logout | auth | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| auth-logout | auth | boundaries | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| auth-status | auth | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| auth-status | auth | boundaries | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| auth-status | auth | http-gate | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| channel-list | channel | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| channel-post | channel | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| channel-since | channel | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| channel-tail | channel | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| click-machine | view | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| cloud-audit-list | cloud | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| cloud-audit-list | cloud | cloud | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| cloud-configure | cloud | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| cloud-configure | cloud | cloud | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| cloud-connection-test | cloud | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| cloud-connection-test | cloud | cloud | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| cloud-probe-roundtrip | cloud | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| cloud-probe-roundtrip | cloud | cloud | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| cloud-profile-delete | cloud | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| cloud-profile-delete | cloud | cloud | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| cloud-profile-get | cloud | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| cloud-profile-get | cloud | cloud | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| cloud-profile-list | cloud | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| cloud-profile-list | cloud | cloud | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| cloud-profile-save | cloud | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| cloud-profile-save | cloud | cloud | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| cloud-profile-switch | cloud | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| cloud-profile-switch | cloud | cloud | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| cloud-project-status | cloud | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| cloud-project-status | cloud | cloud | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| cloud-provider-list | cloud | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| cloud-provider-list | cloud | cloud | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| cloud-status | cloud | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| cloud-status | cloud | cloud | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| cloud-sync-plan | cloud | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| cloud-sync-plan | cloud | cloud | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| cloud-sync-run | cloud | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| cloud-sync-run | cloud | cloud | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| code-docs | docs | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| code-docs-group | docs | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| code-docs-read | docs | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| console-chrome | view | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| console-chrome | view | boundaries | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| console-chrome | view | http-gate | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| console-shell | view | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| console-shell | view | boundaries | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| console-shell | view | http-gate | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| decompose-deps | library | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| decompose-deps | library | skill-decompose | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| decompose-index | library | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| decompose-index | library | skill-decompose | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| decompose-inspect | library | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| decompose-inspect | library | skill-decompose | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| decompose-install | tool | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| decompose-register | library | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| decompose-register | library | skill-decompose | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| demands-list | contract | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| demands-manifest | view | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| deploy-topology | nodes | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| deploy-topology | nodes | nodes | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| health-live | core | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| health-self | write | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| knowledge-compose | knowledge | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| knowledge-index | knowledge | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| knowledge-list | knowledge | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| knowledge-overview | knowledge | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| knowledge-read | knowledge | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| knowledge-remove-project | knowledge | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| knowledge-search | knowledge | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| knowledge-write | knowledge | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| knowledge-write | knowledge | agent-bench | cross-module-final-state | 知识正文/交付件正文/工单 closed/项目 archived 四处落盘读回 |
| library-check | library | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| library-design | library | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| library-get | library | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| library-list | library | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| library-prompt-patch | library | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| library-role-prompt | library | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| library-summary | library | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| llm-chat | llm | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| llm-chat-stream | llm | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| logs-index | log | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| message-wire | session | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| node-bind | nodes | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| node-bind | nodes | nodes | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| node-configure | nodes | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| node-configure | nodes | nodes | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| nodes-acquire | nodes | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| nodes-acquire | nodes | nodes | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| nodes-acquire | nodes | nodes-cloud | test_two_nodes_race_single_winner | 两台同时申领同一项目只一个成功，另一个拿到 holder，不出现双主 |
| nodes-acquire | nodes | nodes-cloud | test_same_millisecond_race_only_one_epoch | 同一毫秒两路并发只加一次 epoch，不产生两条 e1 租约 |
| nodes-acquire | nodes | nodes-cloud | test_unknown_or_lost_node_cannot_claim | 未知节点/已失联节点申领被拒，且失联判定来自心跳超期而非猜测 |
| nodes-acquire | nodes | nodes-cloud | test_takeover_bumps_epoch_and_old_token_is_rejected | 接管后 epoch+1，旧节点凭旧 token 回写被 fence_check 拦下 |
| nodes-backups | nodes | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| nodes-backups | nodes | nodes | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| nodes-entry | nodes | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| nodes-entry | nodes | nodes | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| nodes-fence-check | nodes | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| nodes-fence-check | nodes | nodes | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| nodes-fence-check | nodes | nodes-cloud | test_wrong_token_cannot_write | token 不匹配的写入被拒，正确 token+epoch 放行 |
| nodes-fence-check | nodes | nodes-cloud | test_takeover_bumps_epoch_and_old_token_is_rejected | 接管后 epoch+1，旧节点凭旧 token 回写被 fence_check 拦下 |
| nodes-heartbeat | nodes | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| nodes-heartbeat | nodes | nodes | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| nodes-heartbeat | nodes | nodes-cloud | test_holder_poweroff_releases_lease | 持有节点心跳停摆被判失联，其租约释放，项目可重调度 |
| nodes-list | nodes | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| nodes-list | nodes | nodes | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| nodes-migrations | nodes | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| nodes-migrations | nodes | nodes | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| nodes-project-node | nodes | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| nodes-project-node | nodes | nodes | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| nodes-push-register | nodes | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| nodes-push-register | nodes | nodes | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| nodes-reassign | nodes | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| nodes-reassign | nodes | nodes | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| nodes-reassign | nodes | nodes-cloud | test_holder_poweroff_releases_lease | 持有节点心跳停摆被判失联，其租约释放，项目可重调度 |
| nodes-register | nodes | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| nodes-register | nodes | nodes | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| nodes-register | nodes | nodes-cloud | test_capacity_expand_and_shrink | 新节点登记即进池，失联节点被扫出池，容量口径随扩缩变化 |
| nodes-register | nodes | nodes-cloud | test_reregister_keeps_first_registered_at | 重启后重复登记不刷新首次注册时间，只更新 endpoint |
| nodes-release | nodes | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| nodes-release | nodes | nodes | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| nodes-renew | nodes | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| nodes-renew | nodes | nodes | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| nodes-role | nodes | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| nodes-role | nodes | nodes | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| ops-export | ops | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| ops-logs | ops | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| ops-overview | ops | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| ops-record | ops | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| ops-scan | ops | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| position-get | position | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| position-list | position | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| position-tools | position | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| project-override-toggle | project | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| project-positions | project | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| project-skills | project | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| project-tools | project | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| project-tree | project | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| project-workspace | project | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| projects-archive | project | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| projects-archive | project | agent-bench | cross-module-final-state | 知识正文/交付件正文/工单 closed/项目 archived 四处落盘读回 |
| projects-archive | project | agent-bench | archived-project-policy | 空项目归档后建单被拒，归档项目树不出现工单 |
| projects-create | project | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| projects-delete | project | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| projects-get | project | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| projects-list | project | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| projects-rename | project | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| projects-set-root | project | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| react-run | write | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| role-session-members | session | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| role-session-message | session | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| role-session-open | session | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| runtime-params | view | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| sandbox-capability | sandbox | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| sandbox-capability | sandbox | sandbox | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| sandbox-capability | sandbox | boundaries | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| sandbox-plan | sandbox | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| sandbox-plan | sandbox | sandbox | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| sandbox-plan | sandbox | boundaries | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| secretary-autoflush | secretary | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| secretary-autoflush | secretary | secretary | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| secretary-discard | secretary | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| secretary-discard | secretary | secretary | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| secretary-flush | secretary | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| secretary-flush | secretary | secretary | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| secretary-index | secretary | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| secretary-index | secretary | secretary | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| secretary-intake | secretary | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| secretary-intake | secretary | secretary | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| secretary-timers | secretary | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| secretary-timers | secretary | secretary | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| session-ask | session | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| session-destroy | session | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| session-draft | session | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| session-finished | session | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| session-finished | session | session-contract | test_flow_repush_with_unknown_stage_goes_idle | 回催无有效 stage 时只产生 write、不产生 dispatch，最终 status=idle 且末条为 note |
| session-finished | session | agent-bench | multiturn-state | 三轮逐轮 human 原文落盘、assistant 新轮出现、线程回 idle |
| session-get | session | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| session-list | session | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| session-machine | session | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| session-resume | session | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| session-run | session | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| session-run | session | agent-bench | multiturn-state | 三轮逐轮 human 原文落盘、assistant 新轮出现、线程回 idle |
| session-run | session | agent-bench | passk-3of3 | 同一建单→对话→结单流程独立三次全过，三次 id 不重复 |
| session-send | session | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| session-spawn | session | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| session-state | session | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| session-stuck-scan | session | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| session-wait | session | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| skill-disable | library | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| skill-enable | library | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| skill-uninstall | library | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| skills-list | library | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| store-tmp-sweep | store | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| ticket-close | ticket | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| ticket-close | ticket | agent-bench | cross-module-final-state | 知识正文/交付件正文/工单 closed/项目 archived 四处落盘读回 |
| ticket-close | ticket | agent-bench | passk-3of3 | 同一建单→对话→结单流程独立三次全过，三次 id 不重复 |
| ticket-create | ticket | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| ticket-create | ticket | agent-bench | idempotent-ticket-create | 同项目同标题同目标重投复用原单，项目树只有一条 |
| ticket-create | ticket | agent-bench | reject-without-orphan | 缺项目/超长标题被拒，项目树不新增孤儿单，已有单不丢 |
| ticket-create | ticket | agent-bench | archived-project-policy | 空项目归档后建单被拒，归档项目树不出现工单 |
| ticket-create-audit | ticket | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| ticket-file | ticket | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| ticket-files | ticket | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| ticket-freeze | ticket | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| ticket-freeze | ticket | ticket-freeze | test_freeze_locks_unfinished_and_stops | frozen 位与 manual_freeze 锁一次落盘、在途 stop，completed 会话不打锁，重复冻结不重复记账 |
| ticket-freeze | ticket | ticket-freeze | test_freeze_guard_paths | 缺单/已结单/归档项目被拒，不产生冻结锁与 frozen 位 |
| ticket-get | ticket | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| ticket-list | ticket | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| ticket-message | ticket | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| ticket-message | ticket | agent-bench | policy-after-close | 结单后消息/备注被拒，历史无越权文本 |
| ticket-note | ticket | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| ticket-note | ticket | agent-bench | policy-after-close | 结单后消息/备注被拒，历史无越权文本 |
| ticket-note | ticket | agent-bench | concurrent-merge | 挂子单与追加备注并发后 children 与 note 都留下，旧快照不覆盖 |
| ticket-note | ticket | agent-bench | input-boundary | 20001 字备注被拒且不落 note；20000 字完整落盘且长度仍为 20000 |
| ticket-role-spawn | ticket | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| ticket-role-task | ticket | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| ticket-roles | ticket | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| ticket-split | ticket | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| ticket-split | ticket | agent-bench | concurrent-merge | 挂子单与追加备注并发后 children 与 note 都留下，旧快照不覆盖 |
| ticket-stall-scan | ticket | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| ticket-thread | ticket | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| ticket-unfreeze | ticket | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| ticket-unfreeze | ticket | ticket-freeze | test_unfreeze_releases_and_redrives | 清 frozen 位与冻结锁并派发 session-run；机制锁不随解冻放开 |
| ticket-unfreeze | ticket | ticket-freeze | test_unfreeze_noop_keeps_history | 未冻结且无锁时幂等返回，不追加解冻事件 |
| timer-create | timer | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| timer-create | timer | timer | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| timer-delete | timer | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| timer-delete | timer | timer | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| timer-index | timer | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| timer-index | timer | timer | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| timer-list | timer | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| timer-list | timer | timer | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| timer-tick | timer | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| timer-tick | timer | timer | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| timer-toggle | timer | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| timer-toggle | timer | timer | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| timer-update | timer | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| timer-update | timer | timer | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| todo-context | todo | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| todo-write | todo | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| tool-external-run | tool | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| tools-deps | tool | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| tools-install | tool | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| tools-list | tool | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| trace-get | ops | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| trace-list | ops | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| trace-slow | ops | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| view-arch | view | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| view-architecture | view | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| view-artifacts | view | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| view-click-machine | view | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| view-cloud | cloud | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| view-cloud | cloud | cloud | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| view-cloud-info | cloud | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| view-cloud-info | cloud | cloud | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| view-code-doc | view | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| view-forms | view | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| view-knowledge | view | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| view-knowledge-doc | view | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| view-logs | view | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| view-node-chat | session | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| view-node-chat | session | nodes | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| view-nodes | nodes | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| view-nodes | nodes | nodes | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| view-ops | view | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| view-position | view | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| view-positions | view | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| view-project-detail | view | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| view-projects-list | view | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| view-secretary | view | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| view-secretary | view | secretary | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| view-secretary-info | view | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| view-secretary-info | view | secretary | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| view-skill-chat | session | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| view-skill-chat | session | skill-decompose | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| view-skill-decompose | view | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| view-skill-decompose | view | skill-decompose | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| view-skills | view | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| view-spec | view | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| view-ticket-thread | view | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| view-tickets | view | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| view-timer | view | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| view-timer | view | timer | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| view-tools | view | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| view-trace | view | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| view-traces | view | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| view-user | view | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| views-index | view | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| views-list | view | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| web-chat-reply | channel | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
| web-page | web | demands | 需求契约逐条执行 | 调用顺序/载荷符合 expect |
