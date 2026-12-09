---
source: ai_new/modules/agent_test/private/test_channel_routes.py
hash: 829ef47d412f2bfe295a5e6dee32388b8135794835f96dc64b5a8a0b59681527
symbols:
- __init__
- __init__
- register
- acall
- call
- __init__
- point
- emit
- make_ctx
- dump
- test_setup_registers_and_marks_stream
- test_watch_delegates_to_since_with_defaults
- test_watch_falls_back_when_no_result
- test_msg_tpl
- _watch_of
- test_template_path_and_filter_bad_rows
- test_no_template_uses_channel_id
- test_blank_lines_ignored
- test_cfg_paths
- test_channels_strips_extension
- test_split_and_make_defaults
- test_tail_and_since
- test_seq_is_atomic_not_row_count
- test_bad_limit_and_cursor_are_400_not_500
- test_plain_post_appends_and_emits
- test_no_hooks_still_posts
- test_no_channel_template_falls_back_to_id
- test_idem_claim_then_settle
- test_idem_done_reuses_result
- test_idem_inflight_conflicts
- test_read_since
- test_read_since_empty_cursor_zero
- test_read_tail_defaults_from_config
- test_read_tail_honours_explicit_limits
- test_non_user_role_skipped
- test_assistant_reply_posted
- test_llm_failure_becomes_system_message
- test_llm_failure_without_template
- _answer
- _no_tpl_call
generated: gen_docs.py v1
updated_at: '2026-11-26T09:53:20'
---

# test_channel_routes.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

频道模块路由单测：装配、读写游标、幂等发消息、网页回复闭环。

## 符号

### `__init__`（method）— 源码第 18 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_channel_routes.py:18`

### `__init__`（method）— 源码第 26 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_channel_routes.py:26`

### `register`（method）— 源码第 38 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_channel_routes.py:38`

### `acall`（method）— 源码第 41 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_channel_routes.py:41`

### `call`（method）— 源码第 48 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_channel_routes.py:48`

### `__init__`（method）— 源码第 88 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_channel_routes.py:88`

### `point`（method）— 源码第 92 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_channel_routes.py:92`

### `emit`（method）— 源码第 95 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_channel_routes.py:95`

### `make_ctx`（function）— 源码第 99 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_channel_routes.py:99`

### `dump`（function）— 源码第 114 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_channel_routes.py:114`

### `test_setup_registers_and_marks_stream`（method）— 源码第 119 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_channel_routes.py:119`

### `test_watch_delegates_to_since_with_defaults`（method）— 源码第 128 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_channel_routes.py:128`

### `test_watch_falls_back_when_no_result`（method）— 源码第 137 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_channel_routes.py:137`

### `test_msg_tpl`（method）— 源码第 143 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_channel_routes.py:143`

### `_watch_of`（function）— 源码第 148 行
- 职责: 从 setup 的注册表里取真实的 watch 实现：注册时闭包被吞，重新装配一次并截获。
- 位置: `ai_new/modules/agent_test/private/test_channel_routes.py:148`

### `test_template_path_and_filter_bad_rows`（method）— 源码第 162 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_channel_routes.py:162`

### `test_no_template_uses_channel_id`（method）— 源码第 167 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_channel_routes.py:167`

### `test_blank_lines_ignored`（method）— 源码第 171 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_channel_routes.py:171`

### `test_cfg_paths`（method）— 源码第 175 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_channel_routes.py:175`

### `test_channels_strips_extension`（method）— 源码第 181 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_channel_routes.py:181`

### `test_split_and_make_defaults`（method）— 源码第 189 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_channel_routes.py:189`

### `test_tail_and_since`（method）— 源码第 197 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_channel_routes.py:197`

### `test_seq_is_atomic_not_row_count`（method）— 源码第 213 行
- 职责: 序号必须单调发号：按行数+1 算，删行/分页/并发都会重号。
- 位置: `ai_new/modules/agent_test/private/test_channel_routes.py:213`

### `test_bad_limit_and_cursor_are_400_not_500`（method）— 源码第 222 行
- 职责: 非数字参数必须是结构化 4xx：旧实现 int('abc') 抛 ValueError → 500（R-06）。
- 位置: `ai_new/modules/agent_test/private/test_channel_routes.py:222`

### `test_plain_post_appends_and_emits`（method）— 源码第 233 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_channel_routes.py:233`

### `test_no_hooks_still_posts`（method）— 源码第 244 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_channel_routes.py:244`

### `test_no_channel_template_falls_back_to_id`（method）— 源码第 249 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_channel_routes.py:249`

### `test_idem_claim_then_settle`（method）— 源码第 254 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_channel_routes.py:254`

### `test_idem_done_reuses_result`（method）— 源码第 266 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_channel_routes.py:266`

### `test_idem_inflight_conflicts`（method）— 源码第 271 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_channel_routes.py:271`

### `test_read_since`（method）— 源码第 280 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_channel_routes.py:280`

### `test_read_since_empty_cursor_zero`（method）— 源码第 286 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_channel_routes.py:286`

### `test_read_tail_defaults_from_config`（method）— 源码第 290 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_channel_routes.py:290`

### `test_read_tail_honours_explicit_limits`（method）— 源码第 295 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_channel_routes.py:295`

### `test_non_user_role_skipped`（method）— 源码第 303 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_channel_routes.py:303`

### `test_assistant_reply_posted`（method）— 源码第 308 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_channel_routes.py:308`

### `test_llm_failure_becomes_system_message`（method）— 源码第 315 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_channel_routes.py:315`

### `test_llm_failure_without_template`（method）— 源码第 322 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_channel_routes.py:322`

### `_answer`（function）— 源码第 330 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_channel_routes.py:330`

### `_no_tpl_call`（function）— 源码第 336 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_channel_routes.py:336`
