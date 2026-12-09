---
source: ai_new/modules/agent_common/clock/private/_clock.py
hash: 600752bfd86f52b7d0b45cb5417efa510a9e36f98f1df4d4d119d6eb83422135
symbols:
- now
- iso
- parse
- sleep
- monotonic
- setup
- since
- _load_tz
- _cron_field
- _parse_cron
- _cron_match
- _slot_of
- _parse_once
- schedule_next
- due_slots
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:21'
---

# _clock.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_common-clock.md 尚未写，按 docs/design/README.md 模板补）

## 概览

时间能力实现：读时钟、睡觉、时间戳与文本互换；定时调度的时刻推算也归这里。

## 符号

### `now`（function）— 源码第 26 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/clock/private/_clock.py:26`

### `iso`（function）— 源码第 31 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/clock/private/_clock.py:31`

### `parse`（function）— 源码第 36 行
- 职责: ISO 文本 → 秒级时间戳；解析不了就是失败结果。
- 位置: `ai_new/modules/agent_common/clock/private/_clock.py:36`

### `sleep`（function）— 源码第 44 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/clock/private/_clock.py:44`

### `monotonic`（function）— 源码第 49 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/clock/private/_clock.py:49`

### `setup`（function）— 源码第 53 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/clock/private/_clock.py:53`

### `since`（function）— 源码第 64 行
- 职责: 某条 ISO 时间距今多少秒。解析时间归时钟，业务只拿数字。
- 位置: `ai_new/modules/agent_common/clock/private/_clock.py:64`

### `_load_tz`（function）— 源码第 80 行
- 职责: 时区名 → tzinfo；解析不了返回 None。
- 位置: `ai_new/modules/agent_common/clock/private/_clock.py:80`

### `_cron_field`（function）— 源码第 100 行
- 职责: 解析单个 cron 字段：`*` / 列表 / 区间 / 步长；非法返回 None。
- 位置: `ai_new/modules/agent_common/clock/private/_clock.py:100`

### `_parse_cron`（function）— 源码第 134 行
- 职责: 五段表达式 → {minute, hour, dom, month, dow}；非法返回 None。
- 位置: `ai_new/modules/agent_common/clock/private/_clock.py:134`

### `_cron_match`（function）— 源码第 149 行
- 职责: aware 时刻是否命中 cron 五段；dow 0=周日（Python weekday+1 取模）。
- 位置: `ai_new/modules/agent_common/clock/private/_clock.py:149`

### `_slot_of`（function）— 源码第 163 行
- 职责: 槽位标识：目标时区下的分钟桶（YYYY-MM-DDTHH:MM）。
- 位置: `ai_new/modules/agent_common/clock/private/_clock.py:163`

### `_parse_once`（function）— 源码第 169 行
- 职责: once 表达式（ISO）→ 时间戳；naive 按时区解释。失败回 bad_time/bad_tz。
- 位置: `ai_new/modules/agent_common/clock/private/_clock.py:169`

### `schedule_next`（function）— 源码第 185 行
- 职责: 推算下一次触发：once 取指定时刻；cron 取 after 之后首个命中分钟。
- 位置: `ai_new/modules/agent_common/clock/private/_clock.py:185`

### `due_slots`（function）— 源码第 221 行
- 职责: 枚举 after 到 now 之间到期的槽位；once 至多一个，cron 按分钟命中，受 limit 截断。
- 位置: `ai_new/modules/agent_common/clock/private/_clock.py:221`
