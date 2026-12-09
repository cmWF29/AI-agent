---
source: ai_new/modules/agent_test/private/test_channel_poweroff.py
hash: 597b4ed06763900cfe2ca6a181d09486b2194df6806d837662395ef79949363f
symbols:
- json_decode
- json_encode
- _row
- __init__
- call
- _lines
- test_all_whole_lines_are_read
- test_non_json_line_is_skipped_not_fatal
- test_empty_channel_reads_nothing
- test_half_written_last_line_is_dropped
- test_cursor_stops_before_half_line
- test_half_line_in_the_middle_keeps_later_lines
- test_resume_from_old_cursor_skips_nothing
- test_bad_cursor_is_400_not_500
generated: gen_docs.py v1
updated_at: '2026-12-09T22:08:22'
---

# test_channel_poweroff.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

频道日志的下电语义：一频道一行一消息，追加写最怕留个半截末行。

## 符号

### `json_decode`（method）— 源码第 23 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_channel_poweroff.py:23`

### `json_encode`（method）— 源码第 30 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_channel_poweroff.py:30`

### `_row`（function）— 源码第 34 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_channel_poweroff.py:34`

### `__init__`（method）— 源码第 40 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_channel_poweroff.py:40`

### `call`（method）— 源码第 45 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_channel_poweroff.py:45`

### `_lines`（function）— 源码第 59 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_channel_poweroff.py:59`

### `test_all_whole_lines_are_read`（method）— 源码第 65 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_channel_poweroff.py:65`

### `test_non_json_line_is_skipped_not_fatal`（method）— 源码第 72 行
- 职责: 运维误写一行纯文本不许让整个频道读不出来。
- 位置: `ai_new/modules/agent_test/private/test_channel_poweroff.py:72`

### `test_empty_channel_reads_nothing`（method）— 源码第 77 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_channel_poweroff.py:77`

### `test_half_written_last_line_is_dropped`（method）— 源码第 82 行
- 职责: 下电时最后一行只写了一半：读出来的必须是前两条完整消息。
- 位置: `ai_new/modules/agent_test/private/test_channel_poweroff.py:82`

### `test_cursor_stops_before_half_line`（method）— 源码第 89 行
- 职责: 游标只能停到最后一条完整行，跨过坏行就等于永久丢消息。
- 位置: `ai_new/modules/agent_test/private/test_channel_poweroff.py:89`

### `test_half_line_in_the_middle_keeps_later_lines`（method）— 源码第 99 行
- 职责: 坏行夹在中间：后面完整行仍要读出来，不能因为一行坏就截断。
- 位置: `ai_new/modules/agent_test/private/test_channel_poweroff.py:99`

### `test_resume_from_old_cursor_skips_nothing`（method）— 源码第 106 行
- 职责: 重启后补写两条：since 从旧游标续，既不重读也不漏读。
- 位置: `ai_new/modules/agent_test/private/test_channel_poweroff.py:106`

### `test_bad_cursor_is_400_not_500`（method）— 源码第 119 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_channel_poweroff.py:119`
