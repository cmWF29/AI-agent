---
source: ai_new/modules/agent_test/private/test_knowledge_concurrency.py
hash: 1088bac7f8dd8005eeafbd269d18f1cd53169ae57a63673e0ae7a0ee205c0f5b
symbols:
- _is_relative_to
- call
- _stub_ctx
- _spawn
- setUp
- tearDown
- test_relative_doc_resolves_under_root
- test_traversal_segment_rejected
- test_absolute_path_rejected
- test_symlink_escape_rejected
- setUp
- tearDown
- _write
- _read
- test_projects_are_isolated
- test_ticket_layer_isolated_per_ticket
- test_public_is_shared_but_project_not_leaked
- setUp
- test_concurrent_appends_do_not_lose_updates
- test_append_leaves_no_half_file
- test_init_and_check_match
- test_conflict_reports_both_sides
- test_bump_appends_history_and_caps
- setUp
- _body
- test_new_doc_writes_body_and_history
- test_valid_bump_increments_and_records_history
- test_stale_token_conflicts_and_does_not_overwrite
- test_lock_covers_create_and_save_paths
- test_concurrent_revision_appends_do_not_lose_updates
- test_capability_reports_in_process_and_cross_process
- setUp
- tearDown
- _md
- test_two_sessions_one_wins_other_conflicts
- test_stale_token_conflicts_and_reports_both_sides
- test_force_override_records_revision
- test_existing_doc_without_token_requires_token
- test_new_doc_without_token_succeeds
- test_new_doc_with_positive_token_conflicts
- test_history_grows_with_each_write
- test_new_process_reads_consistent_version
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:23'
---

# test_knowledge_concurrency.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

知识文档并发写保护与路径可见性契约。

## 符号

### `_is_relative_to`（function）— 源码第 24 行
- 职责: Py3.8 兼容：Path.is_relative_to 到 3.9 才有，门禁必须能在 3.8 跑。
- 位置: `ai_new/modules/agent_test/private/test_knowledge_concurrency.py:24`

### `call`（method）— 源码第 43 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_knowledge_concurrency.py:43`

### `_stub_ctx`（function）— 源码第 49 行
- 职责: 最小 ctx：只挂 codec 与 api 桩，供 store 修订闭环直测。
- 位置: `ai_new/modules/agent_test/private/test_knowledge_concurrency.py:49`

### `_spawn`（function）— 源码第 81 行
- 职责: 起独立子进程跑修订闭环；回传子进程读到/写到的元数据 JSON。
- 位置: `ai_new/modules/agent_test/private/test_knowledge_concurrency.py:81`

### `setUp`（method）— 源码第 95 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_knowledge_concurrency.py:95`

### `tearDown`（method）— 源码第 99 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_knowledge_concurrency.py:99`

### `test_relative_doc_resolves_under_root`（method）— 源码第 102 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_knowledge_concurrency.py:102`

### `test_traversal_segment_rejected`（method）— 源码第 107 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_knowledge_concurrency.py:107`

### `test_absolute_path_rejected`（method）— 源码第 113 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_knowledge_concurrency.py:113`

### `test_symlink_escape_rejected`（method）— 源码第 118 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_knowledge_concurrency.py:118`

### `setUp`（method）— 源码第 134 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_knowledge_concurrency.py:134`

### `tearDown`（method）— 源码第 138 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_knowledge_concurrency.py:138`

### `_write`（method）— 源码第 141 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_knowledge_concurrency.py:141`

### `_read`（method）— 源码第 146 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_knowledge_concurrency.py:146`

### `test_projects_are_isolated`（method）— 源码第 150 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_knowledge_concurrency.py:150`

### `test_ticket_layer_isolated_per_ticket`（method）— 源码第 160 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_knowledge_concurrency.py:160`

### `test_public_is_shared_but_project_not_leaked`（method）— 源码第 166 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_knowledge_concurrency.py:166`

### `setUp`（method）— 源码第 177 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_knowledge_concurrency.py:177`

### `test_concurrent_appends_do_not_lose_updates`（method）— 源码第 180 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_knowledge_concurrency.py:180`

### `test_append_leaves_no_half_file`（method）— 源码第 201 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_knowledge_concurrency.py:201`

### `test_init_and_check_match`（method）— 源码第 209 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_knowledge_concurrency.py:209`

### `test_conflict_reports_both_sides`（method）— 源码第 216 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_knowledge_concurrency.py:216`

### `test_bump_appends_history_and_caps`（method）— 源码第 224 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_knowledge_concurrency.py:224`

### `setUp`（method）— 源码第 235 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_knowledge_concurrency.py:235`

### `_body`（method）— 源码第 239 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_knowledge_concurrency.py:239`

### `test_new_doc_writes_body_and_history`（method）— 源码第 242 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_knowledge_concurrency.py:242`

### `test_valid_bump_increments_and_records_history`（method）— 源码第 253 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_knowledge_concurrency.py:253`

### `test_stale_token_conflicts_and_does_not_overwrite`（method）— 源码第 264 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_knowledge_concurrency.py:264`

### `test_lock_covers_create_and_save_paths`（method）— 源码第 277 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_knowledge_concurrency.py:277`

### `test_concurrent_revision_appends_do_not_lose_updates`（method）— 源码第 283 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_knowledge_concurrency.py:283`

### `test_capability_reports_in_process_and_cross_process`（method）— 源码第 303 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_knowledge_concurrency.py:303`

### `setUp`（method）— 源码第 316 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_knowledge_concurrency.py:316`

### `tearDown`（method）— 源码第 320 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_knowledge_concurrency.py:320`

### `_md`（method）— 源码第 323 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_knowledge_concurrency.py:323`

### `test_two_sessions_one_wins_other_conflicts`（method）— 源码第 326 行
- 职责: 并发两会话写同一文档：仅一方落盘，另一方 409 且拿到双方版本/作者。
- 位置: `ai_new/modules/agent_test/private/test_knowledge_concurrency.py:326`

### `test_stale_token_conflicts_and_reports_both_sides`（method）— 源码第 359 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_knowledge_concurrency.py:359`

### `test_force_override_records_revision`（method）— 源码第 375 行
- 职责: 显式覆盖跳过令牌比对，但覆盖动作仍记入修订历史并标 forced。
- 位置: `ai_new/modules/agent_test/private/test_knowledge_concurrency.py:375`

### `test_existing_doc_without_token_requires_token`（method）— 源码第 389 行
- 职责: 已存在文档覆盖却不带令牌：409 token_required，正文与历史不变。
- 位置: `ai_new/modules/agent_test/private/test_knowledge_concurrency.py:389`

### `test_new_doc_without_token_succeeds`（method）— 源码第 403 行
- 职责: 新建文档不带令牌：放行并 init_meta，version 从 1 起。
- 位置: `ai_new/modules/agent_test/private/test_knowledge_concurrency.py:403`

### `test_new_doc_with_positive_token_conflicts`（method）— 源码第 411 行
- 职责: 新建文档却带正版本令牌：服务端无该版本，409 且不落盘。
- 位置: `ai_new/modules/agent_test/private/test_knowledge_concurrency.py:411`

### `test_history_grows_with_each_write`（method）— 源码第 421 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_knowledge_concurrency.py:421`

### `test_new_process_reads_consistent_version`（method）— 源码第 431 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_knowledge_concurrency.py:431`
