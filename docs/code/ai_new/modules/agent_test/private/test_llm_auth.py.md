---
source: ai_new/modules/agent_test/private/test_llm_auth.py
hash: 7a18f48e857cd514f25137259c09ab1acb7557c2814c3ab7953791269ae309d1
symbols:
- __init__
- __init__
- _call
- _acall
- ctx
- test_encode
- test_encode_call_fail_wire
- test_chat
- test_timeout_from_config_and_payload_wins
- test_chat_stream
- test_encode_branches
- test_decode_branches
- test_decode_sse_branches
- test_wire
- ctx
- handlers
- test_setup_status_verify
- test_guard_cfg_check
- test_throttle
- test_login_change
- test_token_default_password
- test_credentials
- test_change_password
- test_session
- test_throttle
- test_usage_norm_deepseek_shape
- test_usage_norm_fallbacks
- test_decode_usage_normalized
- test_decode_sse_picks_tail_usage
- test_num_non_int_falls_to_zero
generated: gen_docs.py v1
updated_at: '2026-11-26T02:51:40'
---

# test_llm_auth.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

llm 路由与 auth 闸/登录/节流覆盖。

## 符号

### `__init__`（method）— 源码第 18 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_llm_auth.py:18`

### `__init__`（method）— 源码第 28 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_llm_auth.py:28`

### `_call`（method）— 源码第 44 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_llm_auth.py:44`

### `_acall`（method）— 源码第 101 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_llm_auth.py:101`

### `ctx`（method）— 源码第 111 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_llm_auth.py:111`

### `test_encode`（method）— 源码第 114 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_llm_auth.py:114`

### `test_encode_call_fail_wire`（method）— 源码第 129 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_llm_auth.py:129`

### `test_chat`（method）— 源码第 149 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_llm_auth.py:149`

### `test_timeout_from_config_and_payload_wins`（method）— 源码第 167 行
- 职责: 超时口径：调用方给的最优先，否则读 llm.timeout；都没有才交默认值。
- 位置: `ai_new/modules/agent_test/private/test_llm_auth.py:167`

### `test_chat_stream`（method）— 源码第 194 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_llm_auth.py:194`

### `test_encode_branches`（method）— 源码第 215 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_llm_auth.py:215`

### `test_decode_branches`（method）— 源码第 249 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_llm_auth.py:249`

### `test_decode_sse_branches`（method）— 源码第 271 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_llm_auth.py:271`

### `test_wire`（method）— 源码第 315 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_llm_auth.py:315`

### `ctx`（method）— 源码第 327 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_llm_auth.py:327`

### `handlers`（method）— 源码第 332 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_llm_auth.py:332`

### `test_setup_status_verify`（method）— 源码第 336 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_llm_auth.py:336`

### `test_guard_cfg_check`（method）— 源码第 382 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_llm_auth.py:382`

### `test_throttle`（method）— 源码第 403 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_llm_auth.py:403`

### `test_login_change`（method）— 源码第 421 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_llm_auth.py:421`

### `test_token_default_password`（method）— 源码第 464 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_llm_auth.py:464`

### `test_credentials`（method）— 源码第 477 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_llm_auth.py:477`

### `test_change_password`（method）— 源码第 488 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_llm_auth.py:488`

### `test_session`（method）— 源码第 501 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_llm_auth.py:501`

### `test_throttle`（method）— 源码第 520 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_llm_auth.py:520`

### `test_usage_norm_deepseek_shape`（method）— 源码第 562 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_llm_auth.py:562`

### `test_usage_norm_fallbacks`（method）— 源码第 571 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_llm_auth.py:571`

### `test_decode_usage_normalized`（method）— 源码第 580 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_llm_auth.py:580`

### `test_decode_sse_picks_tail_usage`（method）— 源码第 589 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_llm_auth.py:589`

### `test_num_non_int_falls_to_zero`（method）— 源码第 605 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_llm_auth.py:605`
