---
source: ai_new/modules/agent_test/private/test_timer.py
hash: f5f4842f33ce45a327b333751c1b70f67c0868da1616ac459716fce2208144bc
symbols:
- _future_iso
- setUpClass
- tearDownClass
- _stub_push
- _stub_tickets
- _apply
- _create
- _project_caller
- _ticket_caller
- _global_caller
- _audit_rows
- _records
- test_delete_one_keeps_siblings
- _tick
- test_create_once_next_at_and_view_row
- test_create_cron_next_at
- test_cron_next_at_strictly_after_fire
- test_tick_notify_pushes_to_secretary_queue
- test_tick_spawn_ticket_creates_ticket_with_meta
- test_spawn_ticket_uses_payload_title_and_goal
- test_idempotent_create_returns_original_id
- test_cross_project_read_write_delete_forbidden
- test_console_operator_manages_cross_project
- test_cross_ticket_forbidden_and_same_ticket_rw
- test_project_secretary_manages_all_timers_in_project
- test_quota_exceeded
- test_pause_resume_delete
- test_bad_cron_bad_tz_rejected
- test_failure_preserved_visible_and_retryable
- test_cron_catchup_truncated_and_continuable
- test_paused_timer_is_not_ticked
- test_update_reschedules_and_rejects_bad_cron
- test_spawn_failure_keeps_slot_and_retries
- test_index_groups_by_project
- test_history_rejects_cross_scope
- __call__
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:23'
---

# test_timer.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

定时器验收：调度推算、notify/spawn_ticket 两路触发、幂等、作用域隔离与审计。

## 符号

### `_future_iso`（function）— 源码第 23 行
- 职责: 相对当前 UTC 时刻的 ISO 时间（秒后），供 once 表达式使用。
- 位置: `ai_new/modules/agent_test/private/test_timer.py:23`

### `setUpClass`（method）— 源码第 31 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_timer.py:31`

### `tearDownClass`（method）— 源码第 54 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_timer.py:54`

### `_stub_push`（method）— 源码第 62 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_timer.py:62`

### `_stub_tickets`（method）— 源码第 69 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_timer.py:69`

### `_apply`（method）— 源码第 77 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_timer.py:77`

### `_create`（method）— 源码第 82 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_timer.py:82`

### `_project_caller`（method）— 源码第 90 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_timer.py:90`

### `_ticket_caller`（method）— 源码第 95 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_timer.py:95`

### `_global_caller`（method）— 源码第 100 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_timer.py:100`

### `_audit_rows`（method）— 源码第 104 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_timer.py:104`

### `_records`（method）— 源码第 116 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_timer.py:116`

### `test_delete_one_keeps_siblings`（method）— 源码第 122 行
- 职责: 删一条定时器只该删那条记录：项目级台账是共享文件，删文件等于全清。
- 位置: `ai_new/modules/agent_test/private/test_timer.py:122`

### `_tick`（method）— 源码第 135 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_timer.py:135`

### `test_create_once_next_at_and_view_row`（method）— 源码第 142 行
- 职责: once 建单：下次触发时刻落档，列表行字段齐全。
- 位置: `ai_new/modules/agent_test/private/test_timer.py:142`

### `test_create_cron_next_at`（method）— 源码第 159 行
- 职责: cron 建单：每天九点的规则推算出下次触发分钟。
- 位置: `ai_new/modules/agent_test/private/test_timer.py:159`

### `test_cron_next_at_strictly_after_fire`（method）— 源码第 167 行
- 职责: cron 触发后 next_at 必须严格前移：停在刚触发那一分就是下一拍原地打转。
- 位置: `ai_new/modules/agent_test/private/test_timer.py:167`

### `test_tick_notify_pushes_to_secretary_queue`（method）— 源码第 187 行
- 职责: 到期 notify：秘书队列收到幂等 msg_id，字段带来源 timer/timer_id/slot。
- 位置: `ai_new/modules/agent_test/private/test_timer.py:187`

### `test_tick_spawn_ticket_creates_ticket_with_meta`（method）— 源码第 209 行
- 职责: 到期 spawn_ticket：建工单，meta 记 source=timer/timer_id/slot，同槽位不重复建。
- 位置: `ai_new/modules/agent_test/private/test_timer.py:209`

### `test_spawn_ticket_uses_payload_title_and_goal`（method）— 源码第 231 行
- 职责: payload 里显式声明的 title/goal 要生效：这是入参，不是摆设。
- 位置: `ai_new/modules/agent_test/private/test_timer.py:231`

### `test_idempotent_create_returns_original_id`（method）— 源码第 244 行
- 职责: 同义重复创建：返回原 id 且 deduped=true，只落一条记录。
- 位置: `ai_new/modules/agent_test/private/test_timer.py:244`

### `test_cross_project_read_write_delete_forbidden`（method）— 源码第 255 行
- 职责: 项目秘书跨项目：读取/修改/删除一律 forbidden_scope，且各留 deny 审计。
- 位置: `ai_new/modules/agent_test/private/test_timer.py:255`

### `test_console_operator_manages_cross_project`（method）— 源码第 281 行
- 职责: 操作员（global）能跨项目暂停/恢复/删除，审计记到操作员身份。
- 位置: `ai_new/modules/agent_test/private/test_timer.py:281`

### `test_cross_ticket_forbidden_and_same_ticket_rw`（method）— 源码第 319 行
- 职责: 工单岗位：同项目其他工单的定时器不可见不可改；本工单可读写。
- 位置: `ai_new/modules/agent_test/private/test_timer.py:319`

### `test_project_secretary_manages_all_timers_in_project`（method）— 源码第 349 行
- 职责: 项目秘书可管本项目全部工单下的定时器；global 可跨项目查看。
- 位置: `ai_new/modules/agent_test/private/test_timer.py:349`

### `test_quota_exceeded`（method）— 源码第 375 行
- 职责: 超量创建 → quota_exceeded，deny 审计留痕。
- 位置: `ai_new/modules/agent_test/private/test_timer.py:375`

### `test_pause_resume_delete`（method）— 源码第 398 行
- 职责: 暂停 → 恢复 → 删除：状态翻转落档，allow 审计齐全。
- 位置: `ai_new/modules/agent_test/private/test_timer.py:398`

### `test_bad_cron_bad_tz_rejected`（method）— 源码第 427 行
- 职责: 非法表达式 → bad_cron；非法时区 → bad_tz。
- 位置: `ai_new/modules/agent_test/private/test_timer.py:427`

### `test_failure_preserved_visible_and_retryable`（method）— 源码第 440 行
- 职责: 触发失败：last_run 留可见错误、attempts 累加、槽位保留；恢复后可重试成功。
- 位置: `ai_new/modules/agent_test/private/test_timer.py:440`

### `test_cron_catchup_truncated_and_continuable`（method）— 源码第 470 行
- 职责: 漏跑补触发受 max_catchup 截断：一轮最多补 N 个槽位，剩下的下一轮继续，不丢不重。
- 位置: `ai_new/modules/agent_test/private/test_timer.py:470`

### `test_paused_timer_is_not_ticked`（method）— 源码第 496 行
- 职责: 暂停态不参与扫描：即使到期也不触发，恢复后才补。
- 位置: `ai_new/modules/agent_test/private/test_timer.py:496`

### `test_update_reschedules_and_rejects_bad_cron`（method）— 源码第 513 行
- 职责: 改表达式要重排下次触发；改成坏 cron 必须拒绝且原记录保持可用。
- 位置: `ai_new/modules/agent_test/private/test_timer.py:513`

### `test_spawn_failure_keeps_slot_and_retries`（method）— 源码第 548 行
- 职责: 到点建单失败：last_run 留错、槽位不丢，恢复后同槽位只成功一次。
- 位置: `ai_new/modules/agent_test/private/test_timer.py:548`

### `test_index_groups_by_project`（method）— 源码第 585 行
- 职责: 定时器总览必须按项目分组，而不是只在表格里放一列项目名。
- 位置: `ai_new/modules/agent_test/private/test_timer.py:585`

### `test_history_rejects_cross_scope`（method）— 源码第 598 行
- 职责: history 同样受作用域守卫：跨项目读取被拒并留 deny 审计。
- 位置: `ai_new/modules/agent_test/private/test_timer.py:598`

### `__call__`（method）— 源码第 615 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_timer.py:615`
