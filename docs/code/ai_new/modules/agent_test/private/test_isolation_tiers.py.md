---
source: ai_new/modules/agent_test/private/test_isolation_tiers.py
hash: 7d157909406f5d553dce8137b8d30ff6bce1a9ecd411525ff9c4e95430b50a39
symbols:
- test_describe_both_tiers_with_overhead
- test_pick_tier_explicit_wins
- test_pick_tier_flag_upgrades_to_strong
- test_pick_tier_default_weak
- test_plan_weak_constrains_cwd_and_lock
- test_plan_strong_carries_wrap_descriptor
- test_plan_rejects_relative_and_traversal_root
- setUp
- test_capability_reports_cross_process_lock
- test_cross_process_exclusion
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:23'
---

# test_isolation_tiers.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

隔离两档靶向单测：档位策略、切换条件、执行计划、跨进程锁互斥。

## 符号

### `test_describe_both_tiers_with_overhead`（method）— 源码第 23 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation_tiers.py:23`

### `test_pick_tier_explicit_wins`（method）— 源码第 33 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation_tiers.py:33`

### `test_pick_tier_flag_upgrades_to_strong`（method）— 源码第 37 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation_tiers.py:37`

### `test_pick_tier_default_weak`（method）— 源码第 44 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation_tiers.py:44`

### `test_plan_weak_constrains_cwd_and_lock`（method）— 源码第 49 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation_tiers.py:49`

### `test_plan_strong_carries_wrap_descriptor`（method）— 源码第 57 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation_tiers.py:57`

### `test_plan_rejects_relative_and_traversal_root`（method）— 源码第 63 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation_tiers.py:63`

### `setUp`（method）— 源码第 70 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation_tiers.py:70`

### `test_capability_reports_cross_process_lock`（method）— 源码第 74 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation_tiers.py:74`

### `test_cross_process_exclusion`（method）— 源码第 83 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_isolation_tiers.py:83`
