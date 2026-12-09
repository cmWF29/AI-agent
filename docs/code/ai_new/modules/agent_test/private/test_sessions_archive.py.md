---
source: ai_new/modules/agent_test/private/test_sessions_archive.py
hash: 1fd942d72dc1bb9e11389c0509cfee81bed51fe2458a573a57a305dd2fd16a46
symbols:
- __init__
- call
- __init__
- _msgs
- test_archive_path
- test_weight
- test_split_config_invalid
- test_split_noop
- test_split_moves_and_appends
- test_split_byte_cap_pushes_cut
- test_split_bad_tpl
- test_merge
- test_merge_missing_messages
- test_strip
- test_strip_missing_len_keys
- test_hits
- test_read_by_id_and_path
- test_read_bad_payload
- test_archive_route_uses_config_tpl
- test_archive_read
- test_archive_read_segment_gone
- test_archive_search
- test_search_budget_shrinks
- test_recall_falls_back_to_archive
- test_recall_bad_args
- __init__
- call
- test_talk_emits_update_effect_not_full_snapshot
- test_spawn_in_flight_is_rejected_not_duplicated
- test_spawn_ghost_marks_broken_then_rebuilds
generated: gen_docs.py v1
updated_at: '2026-12-06T20:52:45'
---

# test_sessions_archive.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

会话归档：路径/切分/拼接/瘦身/检索五个纯函数，以及读写路由与冷段回退。

## 符号

### `__init__`（method）— 源码第 16 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_sessions_archive.py:16`

### `call`（method）— 源码第 20 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_sessions_archive.py:20`

### `__init__`（method）— 源码第 35 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_sessions_archive.py:35`

### `_msgs`（function）— 源码第 44 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_sessions_archive.py:44`

### `test_archive_path`（method）— 源码第 50 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_sessions_archive.py:50`

### `test_weight`（method）— 源码第 60 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_sessions_archive.py:60`

### `test_split_config_invalid`（method）— 源码第 65 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_sessions_archive.py:65`

### `test_split_noop`（method）— 源码第 75 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_sessions_archive.py:75`

### `test_split_moves_and_appends`（method）— 源码第 89 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_sessions_archive.py:89`

### `test_split_byte_cap_pushes_cut`（method）— 源码第 112 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_sessions_archive.py:112`

### `test_split_bad_tpl`（method）— 源码第 125 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_sessions_archive.py:125`

### `test_merge`（method）— 源码第 131 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_sessions_archive.py:131`

### `test_merge_missing_messages`（method）— 源码第 142 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_sessions_archive.py:142`

### `test_strip`（method）— 源码第 147 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_sessions_archive.py:147`

### `test_strip_missing_len_keys`（method）— 源码第 172 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_sessions_archive.py:172`

### `test_hits`（method）— 源码第 180 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_sessions_archive.py:180`

### `test_read_by_id_and_path`（method）— 源码第 220 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_sessions_archive.py:220`

### `test_read_bad_payload`（method）— 源码第 234 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_sessions_archive.py:234`

### `test_archive_route_uses_config_tpl`（method）— 源码第 240 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_sessions_archive.py:240`

### `test_archive_read`（method）— 源码第 264 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_sessions_archive.py:264`

### `test_archive_read_segment_gone`（method）— 源码第 295 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_sessions_archive.py:295`

### `test_archive_search`（method）— 源码第 301 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_sessions_archive.py:301`

### `test_search_budget_shrinks`（method）— 源码第 330 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_sessions_archive.py:330`

### `test_recall_falls_back_to_archive`（method）— 源码第 340 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_sessions_archive.py:340`

### `test_recall_bad_args`（method）— 源码第 370 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_sessions_archive.py:370`

### `__init__`（method）— 源码第 387 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_sessions_archive.py:387`

### `call`（method）— 源码第 393 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_sessions_archive.py:393`

### `test_talk_emits_update_effect_not_full_snapshot`（method）— 源码第 412 行
- 职责: 对话写回只交"追一条消息"的意图：整档快照会把收尾那一刻的写回覆盖掉（消息被吞）。
- 位置: `ai_new/modules/agent_test/private/test_sessions_archive.py:412`

### `test_spawn_in_flight_is_rejected_not_duplicated`（method）— 源码第 423 行
- 职责: 同签名正在创建时直接回 idem_in_flight：并发两次 spawn 曾并出两条同岗会话。
- 位置: `ai_new/modules/agent_test/private/test_sessions_archive.py:423`

### `test_spawn_ghost_marks_broken_then_rebuilds`（method）— 源码第 431 行
- 职责: 台账说 done、档案却不在：标 broken 后重建，不把一致性问题丢给人。
- 位置: `ai_new/modules/agent_test/private/test_sessions_archive.py:431`
