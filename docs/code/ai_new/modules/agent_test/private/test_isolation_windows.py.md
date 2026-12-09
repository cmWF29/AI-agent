---
source: ai_new/modules/agent_test/private/test_isolation_windows.py
hash: bd91ae624bc90954f29d123a6baccc7c023b0e0455c735a57072f40c74ad6f5e
symbols:
- test_case_and_slash_mix_normalized_equal
- test_drive_escape_rejected
- test_trailing_dot_and_space_stripped
- test_reserved_base_names_rejected
- test_reserved_com_lpt_rejected
- test_normal_name_allowed
- test_same_share_within_root
- test_different_share_rejected
- test_different_server_rejected
- test_long_unc_prefix_parsed
- test_long_drive_prefix_matches_plain_drive
- test_long_prefix_segments
- test_traversal_segment_rejected
- test_cross_kind_rejected
- test_relative_root_rejected
- test_normal_relative_allowed
- test_absolute_drive_unc_rejected
- test_traversal_and_reserved_rejected
- test_default_posix_branch_rejects_windows_drive
- test_explicit_windows_branch
- test_posix_guard_traversal_and_escape
- test_five_dimensions_both_tiers_both_platforms
- test_weak_lock_mechanism_matches_reported_tiers
- test_multilevel_backslash_traversal_rejected
- test_mixed_separators_normalized
- test_trailing_dot_only_stripped
- test_trailing_space_only_stripped
- test_drive_case_insensitive_root_target
- test_rel_multilevel_backslash_traversal_rejected
- test_rel_mixed_separators_allowed
- test_guard_path_route_registered_and_callable
- setUp
- _spawn_child
- test_capability_reports_platform_lock
- test_contended_lock_times_out_then_releases
- test_tcp_roundtrip_and_sidecar_cleanup
- test_shared_memory_block_roundtrip
- test_job_probe_shape_and_platform_expectation
- test_capability_strong_slot_is_normalized
- test_job_object_lifecycle_interface
generated: gen_docs.py v1
updated_at: '2026-11-23T09:13:18'
---

# test_isolation_windows.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

Windows 档路径语义靶向单测（在 Linux 上跑纯判定函数，CI windows-latest 真机复跑）。

## 符号

### `test_case_and_slash_mix_normalized_equal`（method）— 源码第 27 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation_windows.py:27`

### `test_drive_escape_rejected`（method）— 源码第 34 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation_windows.py:34`

### `test_trailing_dot_and_space_stripped`（method）— 源码第 40 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation_windows.py:40`

### `test_reserved_base_names_rejected`（method）— 源码第 47 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation_windows.py:47`

### `test_reserved_com_lpt_rejected`（method）— 源码第 53 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation_windows.py:53`

### `test_normal_name_allowed`（method）— 源码第 60 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation_windows.py:60`

### `test_same_share_within_root`（method）— 源码第 66 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation_windows.py:66`

### `test_different_share_rejected`（method）— 源码第 71 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation_windows.py:71`

### `test_different_server_rejected`（method）— 源码第 76 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation_windows.py:76`

### `test_long_unc_prefix_parsed`（method）— 源码第 81 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation_windows.py:81`

### `test_long_drive_prefix_matches_plain_drive`（method）— 源码第 92 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation_windows.py:92`

### `test_long_prefix_segments`（method）— 源码第 97 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation_windows.py:97`

### `test_traversal_segment_rejected`（method）— 源码第 105 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation_windows.py:105`

### `test_cross_kind_rejected`（method）— 源码第 110 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation_windows.py:110`

### `test_relative_root_rejected`（method）— 源码第 115 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation_windows.py:115`

### `test_normal_relative_allowed`（method）— 源码第 122 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation_windows.py:122`

### `test_absolute_drive_unc_rejected`（method）— 源码第 126 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation_windows.py:126`

### `test_traversal_and_reserved_rejected`（method）— 源码第 130 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation_windows.py:130`

### `test_default_posix_branch_rejects_windows_drive`（method）— 源码第 137 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation_windows.py:137`

### `test_explicit_windows_branch`（method）— 源码第 143 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation_windows.py:143`

### `test_posix_guard_traversal_and_escape`（method）— 源码第 147 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation_windows.py:147`

### `test_five_dimensions_both_tiers_both_platforms`（method）— 源码第 157 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation_windows.py:157`

### `test_weak_lock_mechanism_matches_reported_tiers`（method）— 源码第 167 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation_windows.py:167`

### `test_multilevel_backslash_traversal_rejected`（method）— 源码第 174 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation_windows.py:174`

### `test_mixed_separators_normalized`（method）— 源码第 179 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation_windows.py:179`

### `test_trailing_dot_only_stripped`（method）— 源码第 184 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation_windows.py:184`

### `test_trailing_space_only_stripped`（method）— 源码第 189 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation_windows.py:189`

### `test_drive_case_insensitive_root_target`（method）— 源码第 194 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation_windows.py:194`

### `test_rel_multilevel_backslash_traversal_rejected`（method）— 源码第 200 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation_windows.py:200`

### `test_rel_mixed_separators_allowed`（method）— 源码第 203 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation_windows.py:203`

### `test_guard_path_route_registered_and_callable`（method）— 源码第 208 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation_windows.py:208`

### `setUp`（method）— 源码第 230 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation_windows.py:230`

### `_spawn_child`（method）— 源码第 235 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation_windows.py:235`

### `test_capability_reports_platform_lock`（method）— 源码第 250 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation_windows.py:250`

### `test_contended_lock_times_out_then_releases`（method）— 源码第 257 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation_windows.py:257`

### `test_tcp_roundtrip_and_sidecar_cleanup`（method）— 源码第 292 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation_windows.py:292`

### `test_shared_memory_block_roundtrip`（method）— 源码第 321 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation_windows.py:321`

### `test_job_probe_shape_and_platform_expectation`（method）— 源码第 343 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation_windows.py:343`

### `test_capability_strong_slot_is_normalized`（method）— 源码第 355 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation_windows.py:355`

### `test_job_object_lifecycle_interface`（method）— 源码第 371 行
- 职责: 同一接口在两端都可调用：POSIX 显式 no-op，Windows 真 assign + close 收树。
- 位置: `ai_new/modules/agent_test/private/test_isolation_windows.py:371`
