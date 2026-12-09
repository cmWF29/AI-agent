---
source: ai_new/modules/agent_test/private/test_deploy_profile_poweroff.py
hash: 9da71a3456a9ec506e63798f1ba5ccbde810677199147f33de17f0de0bf6c058
symbols:
- _profile_of
- test_ready_when_all_deps_present
- test_one_missing_cli_is_enough_to_block
- test_empty_env_value_counts_as_missing
- test_poweroff_blank_probes_never_mean_ready
- test_missing_profile_object_is_not_ready
- test_deps_restored_flips_back_to_ready
- test_layered_resolution_after_restart_keeps_precedence
generated: gen_docs.py v1
updated_at: '2026-12-09T22:08:23'
---

# test_deploy_profile_poweroff.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

部署侧的就绪判定：机器下电、重启、依赖被卸掉时的口径。

## 符号

### `_profile_of`（function）— 源码第 20 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_deploy_profile_poweroff.py:20`

### `test_ready_when_all_deps_present`（method）— 源码第 29 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_deploy_profile_poweroff.py:29`

### `test_one_missing_cli_is_enough_to_block`（method）— 源码第 37 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_deploy_profile_poweroff.py:37`

### `test_empty_env_value_counts_as_missing`（method）— 源码第 43 行
- 职责: 空串不是"配了"，否则缺 token 的机器会被判成可跑。
- 位置: `ai_new/modules/agent_test/private/test_deploy_profile_poweroff.py:43`

### `test_poweroff_blank_probes_never_mean_ready`（method）— 源码第 51 行
- 职责: 机器刚上电、探针一个都没回来：不许把空事实当成"什么都不缺"。
- 位置: `ai_new/modules/agent_test/private/test_deploy_profile_poweroff.py:51`

### `test_missing_profile_object_is_not_ready`（method）— 源码第 59 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_deploy_profile_poweroff.py:59`

### `test_deps_restored_flips_back_to_ready`（method）— 源码第 64 行
- 职责: 依赖装回来后，就绪度必须翻绿——不能因为缓存一直判不可用。
- 位置: `ai_new/modules/agent_test/private/test_deploy_profile_poweroff.py:64`

### `test_layered_resolution_after_restart_keeps_precedence`（method）— 源码第 72 行
- 职责: 重启后重新解析：最具体的层仍然赢，不会退回公共层旧值。
- 位置: `ai_new/modules/agent_test/private/test_deploy_profile_poweroff.py:72`
