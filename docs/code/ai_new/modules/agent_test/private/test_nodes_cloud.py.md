---
source: ai_new/modules/agent_test/private/test_nodes_cloud.py
hash: 3b10e26b1ff5ebaaaa87588322d2c75290ff836908d62e8bbc61bb3e19702030
symbols:
- _keep_alive
- _state_with
- test_single_node_acquire_then_renew_keeps_epoch
- test_unknown_or_lost_node_cannot_claim
- test_wrong_token_cannot_write
- test_two_nodes_race_single_winner
- test_same_millisecond_race_only_one_epoch
- test_holder_poweroff_releases_lease
- test_expired_lease_without_sweep_also_takeable
- test_takeover_bumps_epoch_and_old_token_is_rejected
- test_recover_keeps_checkpoint_for_resume
- test_capacity_expand_and_shrink
- test_reregister_keeps_first_registered_at
generated: gen_docs.py v1
updated_at: '2026-12-09T22:26:00'
---

# test_nodes_cloud.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

云化多节点的真实处境：抢租、失联回收、接管、脑裂回写。

## 符号

### `_keep_alive`（function）— 源码第 21 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes_cloud.py:21`

### `_state_with`（function）— 源码第 26 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes_cloud.py:26`

### `test_single_node_acquire_then_renew_keeps_epoch`（method）— 源码第 35 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes_cloud.py:35`

### `test_unknown_or_lost_node_cannot_claim`（method）— 源码第 46 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes_cloud.py:46`

### `test_wrong_token_cannot_write`（method）— 源码第 52 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_nodes_cloud.py:52`

### `test_two_nodes_race_single_winner`（method）— 源码第 62 行
- 职责: 两台同时抢：只许一个拿到租约，另一个被告知谁持有（不能都以为自己是主）。
- 位置: `ai_new/modules/agent_test/private/test_nodes_cloud.py:62`

### `test_same_millisecond_race_only_one_epoch`（method）— 源码第 72 行
- 职责: 同一毫秒两路并发：epoch 只加一次，不出现两条 e1 租约。
- 位置: `ai_new/modules/agent_test/private/test_nodes_cloud.py:72`

### `test_holder_poweroff_releases_lease`（method）— 源码第 82 行
- 职责: 持有节点心跳停了：扫一遍就该判失联并释放它的租约，项目才能被重调度。
- 位置: `ai_new/modules/agent_test/private/test_nodes_cloud.py:82`

### `test_expired_lease_without_sweep_also_takeable`（method）— 源码第 93 行
- 职责: 即使还没扫，租约自然过期后另一台也能接手：不能因为没人扫就一直锁着。
- 位置: `ai_new/modules/agent_test/private/test_nodes_cloud.py:93`

### `test_takeover_bumps_epoch_and_old_token_is_rejected`（method）— 源码第 103 行
- 职责: 接管后 epoch+1；旧节点醒来凭旧 token 回写一律拒（脑裂窗口的唯一护栏）。
- 位置: `ai_new/modules/agent_test/private/test_nodes_cloud.py:103`

### `test_recover_keeps_checkpoint_for_resume`（method）— 源码第 115 行
- 职责: 接管时带上检查点：新节点知道从哪继续，而不是从头重跑。
- 位置: `ai_new/modules/agent_test/private/test_nodes_cloud.py:115`

### `test_capacity_expand_and_shrink`（method）— 源码第 127 行
- 职责: 扩容：新节点登记即进池；缩容：失联节点被扫出池，容量口径跟着变。
- 位置: `ai_new/modules/agent_test/private/test_nodes_cloud.py:127`

### `test_reregister_keeps_first_registered_at`（method）— 源码第 139 行
- 职责: 重启后重复登记：注册时间不刷新，否则"新节点"会把老账冲掉。
- 位置: `ai_new/modules/agent_test/private/test_nodes_cloud.py:139`
