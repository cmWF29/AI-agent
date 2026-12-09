---
source: ai_new/modules/agent_test/private/test_isolation.py
hash: 36aaeb1bb4655289bb741ca4dd458c1e14ec5726dd6bbb7f0e6ab537dcd489e6
symbols:
- _is_relative_to
- setUp
- _dir_of
- test_legacy_dirs_under_owning_module_data
- test_configured_root_dirs_all_under_root
- test_configured_root_carries_sandbox_spec
- test_non_absolute_root_rejected
- test_traversal_segment_rejected
- test_is_within_bounds
- test_report_does_not_claim_unverified_tier
- test_build_and_view_carry_root
- test_build_root_defaults_empty
- test_workspace_route_registered_and_callable
- _root
- test_default_cwd_is_repo_root
- test_other_ticket_and_escape_rejected
- test_shared_layer_allowed
- test_legacy_keeps_caller_cwd
- test_project_root_is_mounted_and_host_is_hidden
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:23'
---

# test_isolation.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

项目/工单工作区隔离：路径解析、越界校验与 capability 上报契约。

## 符号

### `_is_relative_to`（function）— 源码第 21 行
- 职责: Py3.8 兼容：Path.is_relative_to 到 3.9 才有，门禁必须能在 3.8 跑。
- 位置: `ai_new/modules/agent_test/private/test_isolation.py:21`

### `setUp`（method）— 源码第 36 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation.py:36`

### `_dir_of`（method）— 源码第 39 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation.py:39`

### `test_legacy_dirs_under_owning_module_data`（method）— 源码第 42 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation.py:42`

### `test_configured_root_dirs_all_under_root`（method）— 源码第 61 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation.py:61`

### `test_configured_root_carries_sandbox_spec`（method）— 源码第 76 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation.py:76`

### `test_non_absolute_root_rejected`（method）— 源码第 97 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation.py:97`

### `test_traversal_segment_rejected`（method）— 源码第 103 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation.py:103`

### `test_is_within_bounds`（method）— 源码第 109 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation.py:109`

### `test_report_does_not_claim_unverified_tier`（method）— 源码第 119 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation.py:119`

### `test_build_and_view_carry_root`（method）— 源码第 140 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation.py:140`

### `test_build_root_defaults_empty`（method）— 源码第 145 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation.py:145`

### `test_workspace_route_registered_and_callable`（method）— 源码第 152 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation.py:152`

### `_root`（method）— 源码第 201 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation.py:201`

### `test_default_cwd_is_repo_root`（method）— 源码第 204 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation.py:204`

### `test_other_ticket_and_escape_rejected`（method）— 源码第 212 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation.py:212`

### `test_shared_layer_allowed`（method）— 源码第 222 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation.py:222`

### `test_legacy_keeps_caller_cwd`（method）— 源码第 230 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation.py:230`

### `test_project_root_is_mounted_and_host_is_hidden`（method）— 源码第 251 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation.py:251`
