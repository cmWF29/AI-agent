---
source: ai_new/modules/agent_test/private/test_cloud_guard.py
hash: eecb03a4e83ee2feb22d038b27ec9175ae35d73f470ef094e5545d73fd6361fb
symbols:
- test_plain_tokens_pass_through
- test_metacharacters_are_rejected
- test_http_rejected_by_default
- test_userinfo_is_rejected
- test_https_allowed
- test_file_scheme_rejected
- test_missing_scheme_rejected
- test_loopback_v4_blocked
- test_loopback_v6_blocked
- test_localhost_blocked
- test_zero_address_blocked
- test_private_10_blocked
- test_private_172_16_blocked
- test_private_172_31_blocked
- test_private_192_168_blocked
- test_link_local_blocked
- test_ipv6_ula_blocked
- test_ipv6_link_local_blocked
- test_public_ip_not_blocked
- test_domain_not_resolved_here
- test_resolved_private_ip_rejected
- test_resolved_public_ip_allowed
- test_unresolvable_text_unknown
- test_redirect_to_metadata_ip_rejected
- test_redirect_to_http_rejected
- test_relative_redirect_allowed
- test_redirect_to_private_v6_rejected
- test_dotdot_traversal_rejected
- test_encoded_dotdot_rejected
- test_encoded_backslash_rejected
- test_absolute_path_rejected
- test_unc_path_rejected
- test_windows_reserved_name_rejected
- test_normal_key_kept
- setUp
- tearDown
- test_symlink_escape_rejected
- test_inside_path_allowed
- test_oversize_body_rejected
- test_body_within_limit_returns_size
- test_zero_limit_means_unlimited
- test_lock_file_is_hidden
- test_normal_doc_is_visible
- test_parent_segment_is_not_hidden
generated: gen_docs.py v1
updated_at: '2026-11-23T09:50:02'
---

# test_cloud_guard.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

SSRF / 协议 / 路径穿越 / 体积上限负向用例：每条断言对应一类拒绝面。

## 符号

### `test_plain_tokens_pass_through`（method）— 源码第 21 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_guard.py:21`

### `test_metacharacters_are_rejected`（method）— 源码第 26 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_guard.py:26`

### `test_http_rejected_by_default`（method）— 源码第 35 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_guard.py:35`

### `test_userinfo_is_rejected`（method）— 源码第 39 行
- 职责: 守卫按整串判主机、客户端按 hostname 连：userinfo 会让两边分叉（R-02）。
- 位置: `ai_new/modules/agent_test/private/test_cloud_guard.py:39`

### `test_https_allowed`（method）— 源码第 48 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_guard.py:48`

### `test_file_scheme_rejected`（method）— 源码第 52 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_guard.py:52`

### `test_missing_scheme_rejected`（method）— 源码第 56 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_guard.py:56`

### `test_loopback_v4_blocked`（method）— 源码第 62 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_guard.py:62`

### `test_loopback_v6_blocked`（method）— 源码第 65 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_guard.py:65`

### `test_localhost_blocked`（method）— 源码第 68 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_guard.py:68`

### `test_zero_address_blocked`（method）— 源码第 71 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_guard.py:71`

### `test_private_10_blocked`（method）— 源码第 74 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_guard.py:74`

### `test_private_172_16_blocked`（method）— 源码第 77 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_guard.py:77`

### `test_private_172_31_blocked`（method）— 源码第 80 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_guard.py:80`

### `test_private_192_168_blocked`（method）— 源码第 83 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_guard.py:83`

### `test_link_local_blocked`（method）— 源码第 86 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_guard.py:86`

### `test_ipv6_ula_blocked`（method）— 源码第 89 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_guard.py:89`

### `test_ipv6_link_local_blocked`（method）— 源码第 93 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_guard.py:93`

### `test_public_ip_not_blocked`（method）— 源码第 96 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_guard.py:96`

### `test_domain_not_resolved_here`（method）— 源码第 99 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_guard.py:99`

### `test_resolved_private_ip_rejected`（method）— 源码第 105 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_guard.py:105`

### `test_resolved_public_ip_allowed`（method）— 源码第 108 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_guard.py:108`

### `test_unresolvable_text_unknown`（method）— 源码第 111 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_guard.py:111`

### `test_redirect_to_metadata_ip_rejected`（method）— 源码第 116 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_guard.py:116`

### `test_redirect_to_http_rejected`（method）— 源码第 122 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_guard.py:122`

### `test_relative_redirect_allowed`（method）— 源码第 126 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_guard.py:126`

### `test_redirect_to_private_v6_rejected`（method）— 源码第 130 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_guard.py:130`

### `test_dotdot_traversal_rejected`（method）— 源码第 136 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_guard.py:136`

### `test_encoded_dotdot_rejected`（method）— 源码第 139 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_guard.py:139`

### `test_encoded_backslash_rejected`（method）— 源码第 142 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_guard.py:142`

### `test_absolute_path_rejected`（method）— 源码第 145 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_guard.py:145`

### `test_unc_path_rejected`（method）— 源码第 148 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_guard.py:148`

### `test_windows_reserved_name_rejected`（method）— 源码第 152 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_guard.py:152`

### `test_normal_key_kept`（method）— 源码第 158 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_guard.py:158`

### `setUp`（method）— 源码第 163 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_guard.py:163`

### `tearDown`（method）— 源码第 177 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_guard.py:177`

### `test_symlink_escape_rejected`（method）— 源码第 182 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_guard.py:182`

### `test_inside_path_allowed`（method）— 源码第 187 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_guard.py:187`

### `test_oversize_body_rejected`（method）— 源码第 196 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_guard.py:196`

### `test_body_within_limit_returns_size`（method）— 源码第 201 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_guard.py:201`

### `test_zero_limit_means_unlimited`（method）— 源码第 205 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_guard.py:205`

### `test_lock_file_is_hidden`（method）— 源码第 213 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_guard.py:213`

### `test_normal_doc_is_visible`（method）— 源码第 217 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_guard.py:217`

### `test_parent_segment_is_not_hidden`（method）— 源码第 221 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_cloud_guard.py:221`
