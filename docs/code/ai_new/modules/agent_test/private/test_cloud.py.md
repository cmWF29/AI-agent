---
source: ai_new/modules/agent_test/private/test_cloud.py
hash: abfd14b5381c775e247ee447daef06cfff1e0fab71ba50fab4212cecac2d958a
symbols:
- _global_caller
- _project_caller
- setUpClass
- tearDownClass
- setUp
- _apply
- _save
- _stage_local_file
- test_validate_profile_accepts_and_rejects
- test_provider_contract_and_http_dir
- test_cloud_pure_edges
- test_fake_provider_roundtrip_digest
- test_save_profile_masks_and_no_secret_leak
- test_sync_idempotent_second_run
- test_retry_then_success_and_backoff
- test_multi_profile_isolation
- test_project_role_config_denied
- test_conflict_remote_not_overwritten
- test_profile_route_errors_and_delete
- test_connection_and_probe_paths
- test_sync_edges_and_prune
- test_resume_recovery_and_manifest_failure_guard
- _state
- _write_state
- test_archive_seam_degrades
- test_guard_endpoint_and_redirect_edges
- test_seal_edges
- test_cloud_helper_edges_and_tools
- test_sanitize_key_traversal
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:22'
---

# test_cloud.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

云端资料库验收：适配层 mock 全链路、凭证不泄漏、增量幂等、重试退避、多公司隔离、越权拒绝。

## 符号

### `_global_caller`（function）— 源码第 27 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud.py:27`

### `_project_caller`（function）— 源码第 32 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud.py:32`

### `setUpClass`（method）— 源码第 39 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud.py:39`

### `tearDownClass`（method）— 源码第 60 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud.py:60`

### `setUp`（method）— 源码第 69 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud.py:69`

### `_apply`（method）— 源码第 77 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud.py:77`

### `_save`（method）— 源码第 82 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud.py:82`

### `_stage_local_file`（method）— 源码第 97 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud.py:97`

### `test_validate_profile_accepts_and_rejects`（method）— 源码第 103 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud.py:103`

### `test_provider_contract_and_http_dir`（method）— 源码第 143 行
- 职责: 提供方适配层：抽象基类未实现、内存桩/HTTP 目录/占位通道、注册表与元数据。
- 位置: `ai_new/modules/agent_test/private/test_cloud.py:143`

### `test_cloud_pure_edges`（method）— 源码第 232 行
- 职责: cloud 纯函数：权限未知动作、缺字段校验、差分幂等/删除传播。
- 位置: `ai_new/modules/agent_test/private/test_cloud.py:232`

### `test_fake_provider_roundtrip_digest`（method）— 源码第 263 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud.py:263`

### `test_save_profile_masks_and_no_secret_leak`（method）— 源码第 274 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud.py:274`

### `test_sync_idempotent_second_run`（method）— 源码第 293 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud.py:293`

### `test_retry_then_success_and_backoff`（method）— 源码第 311 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud.py:311`

### `test_multi_profile_isolation`（method）— 源码第 332 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud.py:332`

### `test_project_role_config_denied`（method）— 源码第 367 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud.py:367`

### `test_conflict_remote_not_overwritten`（method）— 源码第 393 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud.py:393`

### `test_profile_route_errors_and_delete`（method）— 源码第 414 行
- 职责: 配置路由的拒绝/更新/删除分支：非法端点、空凭证、沿用旧凭证、未知 id、删默认。
- 位置: `ai_new/modules/agent_test/private/test_cloud.py:414`

### `test_connection_and_probe_paths`（method）— 源码第 465 行
- 职责: 连通/往返：未知 id、端点复检、密封失败、提供方错误、体积上限、成功。
- 位置: `ai_new/modules/agent_test/private/test_cloud.py:465`

### `test_sync_edges_and_prune`（method）— 源码第 528 行
- 职责: 同步边界：无 profile、远端清单来源、清单损坏、重试耗尽、prune 删除与阻断、清单写失败。
- 位置: `ai_new/modules/agent_test/private/test_cloud.py:528`

### `test_resume_recovery_and_manifest_failure_guard`（method）— 源码第 590 行
- 职责: 断点续传：上次 pending 快照在本轮计划里恢复并优先重传。
- 位置: `ai_new/modules/agent_test/private/test_cloud.py:590`

### `_state`（method）— 源码第 606 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud.py:606`

### `_write_state`（method）— 源码第 610 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud.py:610`

### `test_archive_seam_degrades`（method）— 源码第 615 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud.py:615`

### `test_guard_endpoint_and_redirect_edges`（method）— 源码第 620 行
- 职责: 端点/跳转校验：IPv6、缺协议、私网、白名单与相对跳转。
- 位置: `ai_new/modules/agent_test/private/test_cloud.py:620`

### `test_seal_edges`（method）— 源码第 647 行
- 职责: 信封层：空明文、缺 crypto、格式不符、截断、篡改、密钥来源失败。
- 位置: `ai_new/modules/agent_test/private/test_cloud.py:647`

### `test_cloud_helper_edges_and_tools`（method）— 源码第 688 行
- 职责: 云端内部接缝：jitter 退化、mtime 异常、归档条目回读、远端清单损坏、工具注册。
- 位置: `ai_new/modules/agent_test/private/test_cloud.py:688`

### `test_sanitize_key_traversal`（method）— 源码第 755 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud.py:755`
