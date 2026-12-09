---
source: ai_new/modules/agent_test/private/test_secretary.py
hash: 9162de839895e26eb66f71382fc5fe63e8bfb7369466f022c2b9fae99c7c6cba
symbols:
- __call__
- setUpClass
- tearDownClass
- _run
- _project
- _push
- _flush
- _queue
- _ticket_record
- _timer
- _caller
- _project_ticket_ids
- test_last_batch_no_ignores_malformed
- test_concurrent_flush_on_same_project_creates_one_ticket
- test_batch_number_continues_after_restart
- test_autoflush_demand_processes_queue_without_manual_flush
- test_batch_merge_three_into_one_ticket
- test_idempotent_repush_and_reflush
- test_failure_preserves_queue_and_shows_error
- test_empty_flush_creates_no_ticket
- test_discarded_message_excluded_from_merge
- test_status_missing_project_returns_structured_error
- test_status_unknown_message_degrades_not_found
- test_status_known_message_reports_ok
- test_status_and_list_degrade_when_state_unavailable
- test_long_message_title_capped_and_goal_kept
- test_duplicate_message_flush_builds_single_ticket
- test_status_ok_with_content_under_enforce
- test_archive_resolve_abs_registered_with_matching_contract
- test_timer_create_dedup_and_project_scoped_list
- test_timer_forbidden_scope_is_visible
- test_ticket_scope_isolated_within_project
- test_secretary_caller_never_global
- test_timer_notify_enqueue_idempotent_and_merged
- test_spawn_ticket_same_slot_no_duplicate
- test_registered_timer_tools_are_scoped
- test_title_falls_back_when_goal_blank
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:23'
---

# test_secretary.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

项目秘书验收：队列、批量合并、后发修正、幂等与失败保留。

## 符号

### `__call__`（method）— 源码第 26 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_secretary.py:26`

### `setUpClass`（method）— 源码第 34 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_secretary.py:34`

### `tearDownClass`（method）— 源码第 50 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_secretary.py:50`

### `_run`（method）— 源码第 59 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_secretary.py:59`

### `_project`（method）— 源码第 63 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_secretary.py:63`

### `_push`（method）— 源码第 66 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_secretary.py:66`

### `_flush`（method）— 源码第 70 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_secretary.py:70`

### `_queue`（method）— 源码第 73 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_secretary.py:73`

### `_ticket_record`（method）— 源码第 76 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_secretary.py:76`

### `_timer`（method）— 源码第 82 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_secretary.py:82`

### `_caller`（method）— 源码第 90 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_secretary.py:90`

### `_project_ticket_ids`（method）— 源码第 94 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_secretary.py:94`

### `test_last_batch_no_ignores_malformed`（method）— 源码第 102 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_secretary.py:102`

### `test_concurrent_flush_on_same_project_creates_one_ticket`（method）— 源码第 110 行
- 职责: 同一项目两条消息同时触发 flush：必须串行，只建一张单，消息不丢。
- 位置: `ai_new/modules/agent_test/private/test_secretary.py:110`

### `test_batch_number_continues_after_restart`（method）— 源码第 133 行
- 职责: 进程重启后批次号必须从磁盘最大号续，不能从 B-0001 重来撞旧幂等键。
- 位置: `ai_new/modules/agent_test/private/test_secretary.py:133`

### `test_autoflush_demand_processes_queue_without_manual_flush`（method）— 源码第 144 行
- 职责: 入队触发的自动处理需求：派发 secretary.queued 就能建单，不需要有人手点。
- 位置: `ai_new/modules/agent_test/private/test_secretary.py:144`

### `test_batch_merge_three_into_one_ticket`（method）— 源码第 161 行
- 职责: 3 条消息合并成 1 张工单；后发修正覆盖同字段，来源可追溯。
- 位置: `ai_new/modules/agent_test/private/test_secretary.py:161`

### `test_idempotent_repush_and_reflush`（method）— 源码第 195 行
- 职责: 同 msg_id 重复投递只入队一次；同批次重复 flush 不二次建单。
- 位置: `ai_new/modules/agent_test/private/test_secretary.py:195`

### `test_failure_preserves_queue_and_shows_error`（method）— 源码第 216 行
- 职责: 建单失败：消息回待处理、attempts+1、last_error 可见，消息不丢、不出队。
- 位置: `ai_new/modules/agent_test/private/test_secretary.py:216`

### `test_empty_flush_creates_no_ticket`（method）— 源码第 248 行
- 职责: 空队列 flush：不建单、不造批次。
- 位置: `ai_new/modules/agent_test/private/test_secretary.py:248`

### `test_discarded_message_excluded_from_merge`（method）— 源码第 258 行
- 职责: 撤回的消息不参与合并：只并入未撤回的那条。
- 位置: `ai_new/modules/agent_test/private/test_secretary.py:258`

### `test_status_missing_project_returns_structured_error`（method）— 源码第 278 行
- 职责: 缺项目：回包 ok:false + 明确错误码，调用方可整块降级。
- 位置: `ai_new/modules/agent_test/private/test_secretary.py:278`

### `test_status_unknown_message_degrades_not_found`（method）— 源码第 286 行
- 职责: 给了 msg_id 但队列里找不到：ok:false/not_found，不静默当成空状态。
- 位置: `ai_new/modules/agent_test/private/test_secretary.py:286`

### `test_status_known_message_reports_ok`（method）— 源码第 296 行
- 职责: 正常路径：ok:true 且带状态枚举与合法迁移。
- 位置: `ai_new/modules/agent_test/private/test_secretary.py:296`

### `test_status_and_list_degrade_when_state_unavailable`（method）— 源码第 307 行
- 职责: 读档/成形异常不裸抛：status 与 list 都回结构化 ok:false。
- 位置: `ai_new/modules/agent_test/private/test_secretary.py:307`

### `test_long_message_title_capped_and_goal_kept`（method）— 源码第 329 行
- 职责: 长消息不能因 title 超 200 字整批失败：标题首行截断，goal 保全文。
- 位置: `ai_new/modules/agent_test/private/test_secretary.py:329`

### `test_duplicate_message_flush_builds_single_ticket`（method）— 源码第 344 行
- 职责: 合并幂等：同一 msg_id 重复投递只入队一次；一批 flush 只建一张单。
- 位置: `ai_new/modules/agent_test/private/test_secretary.py:344`

### `test_status_ok_with_content_under_enforce`（method）— 源码第 365 行
- 职责: enforce 跨模块闸下：status/list 正常回包，不被 store→archive 内部协作误拒。
- 位置: `ai_new/modules/agent_test/private/test_secretary.py:365`

### `test_archive_resolve_abs_registered_with_matching_contract`（method）— 源码第 387 行
- 职责: archive.resolve_abs 确由 archive 注册，入参 abs / 出参 exists,raw 签名匹配。
- 位置: `ai_new/modules/agent_test/private/test_secretary.py:387`

### `test_timer_create_dedup_and_project_scoped_list`（method）— 源码第 400 行
- 职责: 同义重复建定时器幂等去重；秘书代理只列本项目，不暴露别的项目。
- 位置: `ai_new/modules/agent_test/private/test_secretary.py:400`

### `test_timer_forbidden_scope_is_visible`（method）— 源码第 415 行
- 职责: 跨项目写操作被 timer 侧拒绝；返回 forbidden_scope，秘书侧不静默吞掉。
- 位置: `ai_new/modules/agent_test/private/test_secretary.py:415`

### `test_ticket_scope_isolated_within_project`（method）— 源码第 430 行
- 职责: 同项目内：工单 T1 的定时器对 T2 不可见；T2 写 T1 被拒；T1 可读写自己的。
- 位置: `ai_new/modules/agent_test/private/test_secretary.py:430`

### `test_secretary_caller_never_global`（method）— 源码第 460 行
- 职责: 秘书侧 caller 只由会话记录构造：project/ticket 作用域，绝不抬到 global。
- 位置: `ai_new/modules/agent_test/private/test_secretary.py:460`

### `test_timer_notify_enqueue_idempotent_and_merged`（method）— 源码第 472 行
- 职责: timer notify 入队：来源/定时器 id/slot 可见；同 slot 重复投递不丢不重；随批合并进工单。
- 位置: `ai_new/modules/agent_test/private/test_secretary.py:472`

### `test_spawn_ticket_same_slot_no_duplicate`（method）— 源码第 496 行
- 职责: spawn_ticket 同槽位重复触发不重复建单（工单内容一致走建单幂等）。
- 位置: `ai_new/modules/agent_test/private/test_secretary.py:496`

### `test_registered_timer_tools_are_scoped`（method）— 源码第 507 行
- 职责: 定时器工具登记给 pm/secretary；参数含周期/标题；project 由会话上下文注入。
- 位置: `ai_new/modules/agent_test/private/test_secretary.py:507`

### `test_title_falls_back_when_goal_blank`（method）— 源码第 523 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_secretary.py:523`
