---
source: ai_new/modules/agent_test/private/test_e2e_scenes.py
hash: d26bd2dc068ea72b0c74f7f340762a676afc52b116fddfcfce285c8dc11d6017
symbols:
- _free_port
- _demand_records
- _dirty_payload
- _boot
- setUpClass
- tearDownClass
- setUpClass
- tearDownClass
- _live
- test_every_demand_first_capability_survives_dirty_payload
- test_every_view_serves_from_real_assembly
- test_every_demand_capability_concurrent_without_corruption
- test_parallel_appends_to_one_file_keep_every_line
- test_rebuild_from_disk_sees_the_same_records_and_reports_ready
- _spawn
- _outcomes
- test_every_demand_behaves_same_after_service_sigkill
- test_service_sigkilled_then_restarted_is_ready_and_keeps_record
- test_kill_mid_write_never_leaves_partial_target
- test_two_instances_share_data_root_without_losing_lines
generated: gen_docs.py v1
updated_at: '2026-12-09T23:15:34'
---

# test_e2e_scenes.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

真装配 / 真进程 / 真磁盘的场景用例：不是桩，也不是"重建个对象"。

## 符号

### `_free_port`（function）— 源码第 41 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_e2e_scenes.py:41`

### `_demand_records`（function）— 源码第 49 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_e2e_scenes.py:49`

### `_dirty_payload`（function）— 源码第 67 行
- 职责: 按能力名造脏载荷：未知字段 + 错类型必填 + 超大字符串。
- 位置: `ai_new/modules/agent_test/private/test_e2e_scenes.py:67`

### `_boot`（function）— 源码第 78 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_e2e_scenes.py:78`

### `setUpClass`（method）— 源码第 87 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_e2e_scenes.py:87`

### `tearDownClass`（method）— 源码第 98 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_e2e_scenes.py:98`

### `setUpClass`（method）— 源码第 107 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_e2e_scenes.py:107`

### `tearDownClass`（method）— 源码第 113 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_e2e_scenes.py:113`

### `_live`（method）— 源码第 122 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_e2e_scenes.py:122`

### `test_every_demand_first_capability_survives_dirty_payload`（method）— 源码第 131 行
- 职责: 每条需求的第一步能力，都喂一遍脏载荷：真实模块必须结构化拒绝或跑完，不许崩。
- 位置: `ai_new/modules/agent_test/private/test_e2e_scenes.py:131`

### `test_every_view_serves_from_real_assembly`（method）— 源码第 153 行
- 职责: 每条视图需求都从真实装配里真取一遍：view_spec 必须回本视图，脏 key 必须结构化拒绝。
- 位置: `ai_new/modules/agent_test/private/test_e2e_scenes.py:153`

### `test_every_demand_capability_concurrent_without_corruption`（method）— 源码第 203 行
- 职责: 每条需求的第一步能力，4 个线程同时压同一套真实装配：不许崩、不许把盘上状态串坏。
- 位置: `ai_new/modules/agent_test/private/test_e2e_scenes.py:203`

### `test_parallel_appends_to_one_file_keep_every_line`（method）— 源码第 237 行
- 职责: 8 线程同时往同一文件追加：真实 flock 争用，一行都不能丢。
- 位置: `ai_new/modules/agent_test/private/test_e2e_scenes.py:237`

### `test_rebuild_from_disk_sees_the_same_records_and_reports_ready`（method）— 源码第 262 行
- 职责: 再装配一份实例指向同一数据根：盘上的记录必须还在，就绪探针必须绿。
- 位置: `ai_new/modules/agent_test/private/test_e2e_scenes.py:262`

### `_spawn`（method）— 源码第 285 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_e2e_scenes.py:285`

### `_outcomes`（method）— 源码第 308 行
- 职责: 在当前装配下把每条需求的第一步走一遍，只记"跑通/结构化拒绝"这一档。
- 位置: `ai_new/modules/agent_test/private/test_e2e_scenes.py:308`

### `test_every_demand_behaves_same_after_service_sigkill`（method）— 源码第 336 行
- 职责: 真起服务→真 SIGKILL→真重启：每条需求的档位不能变，盘上的账不能丢。
- 位置: `ai_new/modules/agent_test/private/test_e2e_scenes.py:336`

### `test_service_sigkilled_then_restarted_is_ready_and_keeps_record`（method）— 源码第 384 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_e2e_scenes.py:384`

### `test_kill_mid_write_never_leaves_partial_target`（method）— 源码第 441 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_e2e_scenes.py:441`

### `test_two_instances_share_data_root_without_losing_lines`（method）— 源码第 481 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_e2e_scenes.py:481`
