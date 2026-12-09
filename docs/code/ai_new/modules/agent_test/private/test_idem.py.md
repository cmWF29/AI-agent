---
source: ai_new/modules/agent_test/private/test_idem.py
hash: 95477b174ff8faad99240cf15d9cf35ab84501704311e6afd40ce2838a674331
symbols:
- now
- _claim
- _settle
- setUp
- tearDown
- test_first_claim_wins_and_second_sees_in_flight
- test_done_is_reused_not_reexecuted
- test_failed_allows_takeover_with_attempt_bump
- test_abandoned_is_not_taken_over
- test_lease_expiry_allows_takeover
- test_renew_extends_lease
- test_sweep_lists_and_marks_expired
- test_unsafe_key_chars_do_not_escape_bucket
- test_concurrent_claims_allow_exactly_one
- __init__
- call
- setUp
- tearDown
- test_same_event_runs_once
- test_different_event_runs_again
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:23'
---

# test_idem.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

幂等台账原语：占位/租约/结算/回收 的行为契约。

## 符号

### `now`（method）— 源码第 22 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_idem.py:22`

### `_claim`（function）— 源码第 34 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_idem.py:34`

### `_settle`（function）— 源码第 39 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_idem.py:39`

### `setUp`（method）— 源码第 46 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_idem.py:46`

### `tearDown`（method）— 源码第 51 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_idem.py:51`

### `test_first_claim_wins_and_second_sees_in_flight`（method）— 源码第 54 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_idem.py:54`

### `test_done_is_reused_not_reexecuted`（method）— 源码第 62 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_idem.py:62`

### `test_failed_allows_takeover_with_attempt_bump`（method）— 源码第 71 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_idem.py:71`

### `test_abandoned_is_not_taken_over`（method）— 源码第 79 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_idem.py:79`

### `test_lease_expiry_allows_takeover`（method）— 源码第 86 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_idem.py:86`

### `test_renew_extends_lease`（method）— 源码第 97 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_idem.py:97`

### `test_sweep_lists_and_marks_expired`（method）— 源码第 107 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_idem.py:107`

### `test_unsafe_key_chars_do_not_escape_bucket`（method）— 源码第 118 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_idem.py:118`

### `test_concurrent_claims_allow_exactly_one`（method）— 源码第 127 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_idem.py:127`

### `__init__`（method）— 源码第 151 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_idem.py:151`

### `call`（method）— 源码第 154 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_idem.py:154`

### `setUp`（method）— 源码第 173 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_idem.py:173`

### `tearDown`（method）— 源码第 184 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_idem.py:184`

### `test_same_event_runs_once`（method）— 源码第 187 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_idem.py:187`

### `test_different_event_runs_again`（method）— 源码第 196 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_idem.py:196`
