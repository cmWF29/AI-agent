---
source: ai_new/modules/agent_test/private/test_nodes.py
hash: fd3c85a81de4b9cf423a515e2218f99cf629930b0b86e3d79cd580a5b0e9a3bc
symbols:
- _seed
- test_register_records_node_alive
- test_heartbeat_refreshes_load_and_seen
- test_heartbeat_unknown_node_rejected
- test_first_acquire_issues_epoch_and_token
- test_conflict_acquire_rejected_while_held
- test_same_node_reacquire_renews_without_epoch_bump
- test_acquire_unknown_or_lost_node_rejected
- test_expired_lease_released_then_standby_bumps_epoch
- test_stale_epoch_rejected
- test_fence_unknown_project_and_token_mismatch
- test_renew_extends_expiry
- test_renew_mismatch_or_expired_rejected
- test_release_mismatch_rejected
- test_nodes_view_carries_health_and_projects
- test_project_node_lookup
- test_assignments_include_released_for_audit
- test_expired_lease_released_even_if_node_still_alive
- test_reacquire_after_expiry_bumps_epoch
- test_fence_check_rejects_expired_lease_when_now_passed
- test_reassign_after_failover_bumps_epoch_and_records_migration
- test_reassign_refuses_live_lease_without_preempt
- test_reassign_no_candidate_records_failed
- test_pick_node_scores_alive_nodes_with_affinity
- test_recovered_node_does_not_reclaim_held_lease
- test_idem_key_stable_and_scoped
- test_nodes_view_carries_lease_count_and_remaining
- test_assignments_view_carries_remaining
- test_backups_view_normalizes_time_and_state
- test_status_view_composite_shape
- test_default_role_executor_and_not_exposed
- test_entry_node_marked_exposed
- test_view_exposes_masked_address_only
- test_mask_endpoint_hides_host_and_port
- test_status_route_registered
- test_plan_rejects_traversal_and_absolute
- test_verify_manifest_reports_missing_and_mismatch
- test_backup_record_and_view
- test_repeat_register_keeps_first_seen_and_refreshes_fields
- test_heartbeat_expiry_marks_lost_and_releases_lease
- __init__
- call
- __init__
- setUp
- test_open_mode_when_secret_empty
- test_wrong_token_rejected
- test_matching_token_allowed
- test_missing_token_rejected_when_secret_configured
- __init__
- read
- __enter__
- __exit__
- __init__
- open
- _client
- test_register_posts_capability_and_token
- test_heartbeat_posts_load
- test_ensure_registered_does_not_reregister
- test_reconnect_reregisters_after_registry_lost
- test_backoff_grows_and_caps
- test_network_failure_marked_then_reset_on_success
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:23'
---

# test_nodes.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

nodes 协调模块靶向单测：注册/心跳/租约/fencing/分配/快照台账。

## 符号

### `_seed`（function）— 源码第 26 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:26`

### `test_register_records_node_alive`（method）— 源码第 36 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:36`

### `test_heartbeat_refreshes_load_and_seen`（method）— 源码第 43 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:43`

### `test_heartbeat_unknown_node_rejected`（method）— 源码第 50 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:50`

### `test_first_acquire_issues_epoch_and_token`（method）— 源码第 58 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:58`

### `test_conflict_acquire_rejected_while_held`（method）— 源码第 68 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:68`

### `test_same_node_reacquire_renews_without_epoch_bump`（method）— 源码第 76 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:76`

### `test_acquire_unknown_or_lost_node_rejected`（method）— 源码第 85 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:85`

### `test_expired_lease_released_then_standby_bumps_epoch`（method）— 源码第 95 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:95`

### `test_stale_epoch_rejected`（method）— 源码第 114 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:114`

### `test_fence_unknown_project_and_token_mismatch`（method）— 源码第 123 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:123`

### `test_renew_extends_expiry`（method）— 源码第 133 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:133`

### `test_renew_mismatch_or_expired_rejected`（method）— 源码第 141 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:141`

### `test_release_mismatch_rejected`（method）— 源码第 150 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:150`

### `test_nodes_view_carries_health_and_projects`（method）— 源码第 161 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:161`

### `test_project_node_lookup`（method）— 源码第 171 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:171`

### `test_assignments_include_released_for_audit`（method）— 源码第 180 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:180`

### `test_expired_lease_released_even_if_node_still_alive`（method）— 源码第 190 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:190`

### `test_reacquire_after_expiry_bumps_epoch`（method）— 源码第 199 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:199`

### `test_fence_check_rejects_expired_lease_when_now_passed`（method）— 源码第 207 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:207`

### `test_reassign_after_failover_bumps_epoch_and_records_migration`（method）— 源码第 217 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:217`

### `test_reassign_refuses_live_lease_without_preempt`（method）— 源码第 243 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:243`

### `test_reassign_no_candidate_records_failed`（method）— 源码第 252 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:252`

### `test_pick_node_scores_alive_nodes_with_affinity`（method）— 源码第 263 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:263`

### `test_recovered_node_does_not_reclaim_held_lease`（method）— 源码第 272 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:272`

### `test_idem_key_stable_and_scoped`（method）— 源码第 288 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:288`

### `test_nodes_view_carries_lease_count_and_remaining`（method）— 源码第 296 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:296`

### `test_assignments_view_carries_remaining`（method）— 源码第 308 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:308`

### `test_backups_view_normalizes_time_and_state`（method）— 源码第 315 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:315`

### `test_status_view_composite_shape`（method）— 源码第 323 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:323`

### `test_default_role_executor_and_not_exposed`（method）— 源码第 342 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:342`

### `test_entry_node_marked_exposed`（method）— 源码第 348 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:348`

### `test_view_exposes_masked_address_only`（method）— 源码第 356 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:356`

### `test_mask_endpoint_hides_host_and_port`（method）— 源码第 364 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:364`

### `test_status_route_registered`（method）— 源码第 371 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:371`

### `test_plan_rejects_traversal_and_absolute`（method）— 源码第 393 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:393`

### `test_verify_manifest_reports_missing_and_mismatch`（method）— 源码第 402 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:402`

### `test_backup_record_and_view`（method）— 源码第 414 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:414`

### `test_repeat_register_keeps_first_seen_and_refreshes_fields`（method）— 源码第 426 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:426`

### `test_heartbeat_expiry_marks_lost_and_releases_lease`（method）— 源码第 438 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:438`

### `__init__`（method）— 源码第 450 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:450`

### `call`（method）— 源码第 454 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:454`

### `__init__`（method）— 源码第 463 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:463`

### `setUp`（method）— 源码第 470 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:470`

### `test_open_mode_when_secret_empty`（method）— 源码第 474 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:474`

### `test_wrong_token_rejected`（method）— 源码第 477 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:477`

### `test_matching_token_allowed`（method）— 源码第 482 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:482`

### `test_missing_token_rejected_when_secret_configured`（method）— 源码第 486 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:486`

### `__init__`（method）— 源码第 492 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:492`

### `read`（method）— 源码第 495 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:495`

### `__enter__`（method）— 源码第 498 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:498`

### `__exit__`（method）— 源码第 501 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:501`

### `__init__`（method）— 源码第 506 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:506`

### `open`（method）— 源码第 511 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:511`

### `_client`（method）— 源码第 522 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:522`

### `test_register_posts_capability_and_token`（method）— 源码第 528 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:528`

### `test_heartbeat_posts_load`（method）— 源码第 540 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:540`

### `test_ensure_registered_does_not_reregister`（method）— 源码第 550 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:550`

### `test_reconnect_reregisters_after_registry_lost`（method）— 源码第 557 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:557`

### `test_backoff_grows_and_caps`（method）— 源码第 566 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:566`

### `test_network_failure_marked_then_reset_on_success`（method）— 源码第 579 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes.py:579`
