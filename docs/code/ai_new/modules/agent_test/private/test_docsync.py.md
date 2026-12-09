---
source: ai_new/modules/agent_test/private/test_docsync.py
hash: bd427489336638073de56fa0e9cd6f2fa3b3ebababb79e0083ca9ef3712a0e42
symbols:
- _load
- _make_root
- test_repo_docs_are_current
- test_green_after_generate
- test_new_function_missing_doc_symbol_red
- test_changed_body_stale_hash_red
- test_timestamp_bump_cannot_fake_freshness
- test_deleted_source_leaves_orphan_doc
generated: gen_docs.py v1
updated_at: '2026-11-23T04:19:50'
---

# test_docsync.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

代码-文档同步门禁自测：哈希 + 符号清单双向闭合，时间戳不能蒙混。

## 符号

### `_load`（function）— 源码第 22 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_docsync.py:22`

### `_make_root`（method）— 源码第 38 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_docsync.py:38`

### `test_repo_docs_are_current`（method）— 源码第 46 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_docsync.py:46`

### `test_green_after_generate`（method）— 源码第 51 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_docsync.py:51`

### `test_new_function_missing_doc_symbol_red`（method）— 源码第 57 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_docsync.py:57`

### `test_changed_body_stale_hash_red`（method）— 源码第 64 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_docsync.py:64`

### `test_timestamp_bump_cannot_fake_freshness`（method）— 源码第 71 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_docsync.py:71`

### `test_deleted_source_leaves_orphan_doc`（method）— 源码第 83 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_docsync.py:83`
