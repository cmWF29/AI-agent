---
source: ai_new/modules/agent_test/private/test_security_boundaries.py
hash: 5832681580b98ec1be8b1759a5c04f6e60b087f7c2df57a14488f343974f70a1
symbols:
- test_valid_token_rejects_path_fragments
- test_credentials_fail_closed_on_empty_hash
- test_session_without_expiry_is_invalid
- test_build_session_without_ttl_does_not_crash
- test_change_password_requires_existing_and_old_digest
- test_session_path_requires_template
- setUp
- _sandbox
- test_virtual_path_normalizes_and_rejects_escape
- test_bwrap_rejects_cwd_and_destination_escape
- test_bwrap_rejects_missing_root_and_outside_bind
- test_bwrap_bind_mkdir_failure_is_fail_closed
- test_bwrap_accepts_valid_paths_and_binds
- test_chunk_size_rejects_zero_and_bad_values
- test_transcribe_bad_chunk_config_returns_503_without_loop
- test_validate_and_present
- tearDown
- test_routes_accept_none_payload_and_clamp_limits
- test_gate_public_only_login_and_assets
- test_rel_mime_and_console_path
- test_json_and_sse_reject_wrong_shapes_without_crashing
- test_digest_only_allows_known_hash_family
- test_nonce_length_is_bounded
- test_decode_hex_clamps_negative_limit_and_marks_binary
- test_wave_decode_rejects_non_bytes_and_bad_wav
- test_wave_decode_accepts_pcm_wav
- test_encode_rejects_bad_messages_tools_and_temperature
- test_decode_rejects_non_standard_response_shapes
- test_decode_sse_merges_fragments_and_rejects_bad_events
- test_wire_masks_secret_headers
- test_keys_do_not_lock_account_globally
- test_guard_cfg_clamps_bad_values_and_mutate_fails_closed
- test_check_and_update_lock_then_success_clears
- test_window_resets_and_malformed_entries_are_dropped
- test_check_ignores_bad_lock_values
- test_entries_are_pruned_and_capped
- test_validate_project_and_create_reject_wrong_types
- test_validate_split_rejects_non_list_and_bad_limit
- test_validate_text_and_rebind_reject_wrong_types
- test_slim_thread_survives_non_dict_messages
- test_validate_audio_requires_bytes
generated: gen_docs.py v1
updated_at: '2026-11-25T04:59:31'
---

# test_security_boundaries.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

边界 fail-closed：鉴权会话、沙箱虚拟路径、ASR 分块、静态资源门槛。

## 符号

### `test_valid_token_rejects_path_fragments`（method）— 源码第 29 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_security_boundaries.py:29`

### `test_credentials_fail_closed_on_empty_hash`（method）— 源码第 35 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_security_boundaries.py:35`

### `test_session_without_expiry_is_invalid`（method）— 源码第 45 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_security_boundaries.py:45`

### `test_build_session_without_ttl_does_not_crash`（method）— 源码第 56 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_security_boundaries.py:56`

### `test_change_password_requires_existing_and_old_digest`（method）— 源码第 65 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_security_boundaries.py:65`

### `test_session_path_requires_template`（method）— 源码第 88 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_security_boundaries.py:88`

### `setUp`（method）— 源码第 98 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_security_boundaries.py:98`

### `_sandbox`（method）— 源码第 101 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_security_boundaries.py:101`

### `test_virtual_path_normalizes_and_rejects_escape`（method）— 源码第 108 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_security_boundaries.py:108`

### `test_bwrap_rejects_cwd_and_destination_escape`（method）— 源码第 117 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_security_boundaries.py:117`

### `test_bwrap_rejects_missing_root_and_outside_bind`（method）— 源码第 129 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_security_boundaries.py:129`

### `test_bwrap_bind_mkdir_failure_is_fail_closed`（method）— 源码第 139 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_security_boundaries.py:139`

### `test_bwrap_accepts_valid_paths_and_binds`（method）— 源码第 155 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_security_boundaries.py:155`

### `test_chunk_size_rejects_zero_and_bad_values`（method）— 源码第 167 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_security_boundaries.py:167`

### `test_transcribe_bad_chunk_config_returns_503_without_loop`（method）— 源码第 175 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_security_boundaries.py:175`

### `test_validate_and_present`（method）— 源码第 195 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_security_boundaries.py:195`

### `tearDown`（method）— 源码第 205 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_security_boundaries.py:205`

### `test_routes_accept_none_payload_and_clamp_limits`（method）— 源码第 208 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_security_boundaries.py:208`

### `test_gate_public_only_login_and_assets`（method）— 源码第 221 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_security_boundaries.py:221`

### `test_rel_mime_and_console_path`（method）— 源码第 231 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_security_boundaries.py:231`

### `test_json_and_sse_reject_wrong_shapes_without_crashing`（method）— 源码第 247 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_security_boundaries.py:247`

### `test_digest_only_allows_known_hash_family`（method）— 源码第 254 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_security_boundaries.py:254`

### `test_nonce_length_is_bounded`（method）— 源码第 265 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_security_boundaries.py:265`

### `test_decode_hex_clamps_negative_limit_and_marks_binary`（method）— 源码第 271 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_security_boundaries.py:271`

### `test_wave_decode_rejects_non_bytes_and_bad_wav`（method）— 源码第 282 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_security_boundaries.py:282`

### `test_wave_decode_accepts_pcm_wav`（method）— 源码第 286 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_security_boundaries.py:286`

### `test_encode_rejects_bad_messages_tools_and_temperature`（method）— 源码第 303 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_security_boundaries.py:303`

### `test_decode_rejects_non_standard_response_shapes`（method）— 源码第 321 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_security_boundaries.py:321`

### `test_decode_sse_merges_fragments_and_rejects_bad_events`（method）— 源码第 338 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_security_boundaries.py:338`

### `test_wire_masks_secret_headers`（method）— 源码第 364 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_security_boundaries.py:364`

### `test_keys_do_not_lock_account_globally`（method）— 源码第 375 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_security_boundaries.py:375`

### `test_guard_cfg_clamps_bad_values_and_mutate_fails_closed`（method）— 源码第 382 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_security_boundaries.py:382`

### `test_check_and_update_lock_then_success_clears`（method）— 源码第 414 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_security_boundaries.py:414`

### `test_window_resets_and_malformed_entries_are_dropped`（method）— 源码第 435 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_security_boundaries.py:435`

### `test_check_ignores_bad_lock_values`（method）— 源码第 450 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_security_boundaries.py:450`

### `test_entries_are_pruned_and_capped`（method）— 源码第 457 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_security_boundaries.py:457`

### `test_validate_project_and_create_reject_wrong_types`（method）— 源码第 478 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_security_boundaries.py:478`

### `test_validate_split_rejects_non_list_and_bad_limit`（method）— 源码第 495 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_security_boundaries.py:495`

### `test_validate_text_and_rebind_reject_wrong_types`（method）— 源码第 507 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_security_boundaries.py:507`

### `test_slim_thread_survives_non_dict_messages`（method）— 源码第 516 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_security_boundaries.py:516`

### `test_validate_audio_requires_bytes`（method）— 源码第 522 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_security_boundaries.py:522`
