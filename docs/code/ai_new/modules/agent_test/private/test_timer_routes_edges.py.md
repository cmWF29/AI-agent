---
source: ai_new/modules/agent_test/private/test_timer_routes_edges.py
hash: c11968a0bac5b77f953dd98222a1eb60305d1623ad09df539d6676ce20216cbc
symbols:
- __init__
- call
- __init__
- apply
- __init__
- has
- register
- __init__
- apply
- caller
- payload
- apply
- tick
- test_record_missing_and_already_fired
- test_report_skips_non_objects_and_tick_non_dict
- test_create_scope_and_quota
- test_list_update_toggle_and_missing
- test_tick_due_failures_and_cron_advance
- test_history_blank_lines_and_tools
- test_start_loop_effect_and_error
- test_budget_idle_ticks_then_pause_then_progress
- test_budget_missing_scope_empty_ticket_scope_and_off
- test_same_id_replaced_new_appended_drop_removed
- test_missing_base_starts_from_empty
- test_non_dict_items_ignored
- test_record_emits_merge_intent
- test_delete_drops_one_record_not_the_file
- test_create_marks_create_for_first_file
generated: gen_docs.py v1
updated_at: '2026-11-26T00:01:33'
---

# test_timer_routes_edges.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

timer 路由边界：跨域拒绝、更新/翻转、tick 失败与 cron 重排、工具接线与后台循环。

## 符号

### `__init__`（method）— 源码第 23 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_timer_routes_edges.py:23`

### `call`（method）— 源码第 27 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_timer_routes_edges.py:27`

### `__init__`（method）— 源码第 79 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_timer_routes_edges.py:79`

### `apply`（method）— 源码第 82 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_timer_routes_edges.py:82`

### `__init__`（method）— 源码第 87 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_timer_routes_edges.py:87`

### `has`（method）— 源码第 90 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_timer_routes_edges.py:90`

### `register`（method）— 源码第 93 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_timer_routes_edges.py:93`

### `__init__`（method）— 源码第 98 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_timer_routes_edges.py:98`

### `apply`（method）— 源码第 114 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_timer_routes_edges.py:114`

### `caller`（function）— 源码第 118 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_timer_routes_edges.py:118`

### `payload`（function）— 源码第 123 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_timer_routes_edges.py:123`

### `apply`（function）— 源码第 130 行
- 职责: 测试替身：按真实存储语义落盘 —— write 整档覆盖，update 锁内按 id 合并。
- 位置: `ai_new/modules/agent_test/private/test_timer_routes_edges.py:130`

### `tick`（function）— 源码第 149 行
- 职责: 测试替身：按 timer-tick 需求的显式顺序跑 plan → 触发 → record。
- 位置: `ai_new/modules/agent_test/private/test_timer_routes_edges.py:149`

### `test_record_missing_and_already_fired`（method）— 源码第 179 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_timer_routes_edges.py:179`

### `test_report_skips_non_objects_and_tick_non_dict`（method）— 源码第 190 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_timer_routes_edges.py:190`

### `test_create_scope_and_quota`（method）— 源码第 203 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_timer_routes_edges.py:203`

### `test_list_update_toggle_and_missing`（method）— 源码第 220 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_timer_routes_edges.py:220`

### `test_tick_due_failures_and_cron_advance`（method）— 源码第 255 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_timer_routes_edges.py:255`

### `test_history_blank_lines_and_tools`（method）— 源码第 289 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_timer_routes_edges.py:289`

### `test_start_loop_effect_and_error`（method）— 源码第 325 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_timer_routes_edges.py:325`

### `test_budget_idle_ticks_then_pause_then_progress`（method）— 源码第 372 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_timer_routes_edges.py:372`

### `test_budget_missing_scope_empty_ticket_scope_and_off`（method）— 源码第 412 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_timer_routes_edges.py:412`

### `test_same_id_replaced_new_appended_drop_removed`（method）— 源码第 436 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_timer_routes_edges.py:436`

### `test_missing_base_starts_from_empty`（method）— 源码第 443 行
- 职责: 项目第一次写台账时文件还不存在：按空档起算，不能因为没底档就丢掉这批。
- 位置: `ai_new/modules/agent_test/private/test_timer_routes_edges.py:443`

### `test_non_dict_items_ignored`（method）— 源码第 448 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_timer_routes_edges.py:448`

### `test_record_emits_merge_intent`（method）— 源码第 457 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_timer_routes_edges.py:457`

### `test_delete_drops_one_record_not_the_file`（method）— 源码第 470 行
- 职责: 删除是删记录：旧写法 remove 整个项目 timers.yaml，删一条等于清空全项目。
- 位置: `ai_new/modules/agent_test/private/test_timer_routes_edges.py:470`

### `test_create_marks_create_for_first_file`（method）— 源码第 484 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_timer_routes_edges.py:484`
