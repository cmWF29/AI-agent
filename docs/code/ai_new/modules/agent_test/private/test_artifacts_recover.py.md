---
source: ai_new/modules/agent_test/private/test_artifacts_recover.py
hash: cc5431b302b24abeb73aacb8bb202b4d3049102ac0b6e704eaee21460dd8611d
symbols:
- test_layered_paths_are_scoped
- test_escape_and_nul_are_refused
- test_bad_layer_names_the_layer
- test_runtime_leftovers_never_show_up
- test_truncated_read_is_flagged
- test_replayed_registration_does_not_duplicate
- test_resume_read_from_offset
- test_purge_clears_rows_of_deleted_owner
generated: gen_docs.py v1
updated_at: '2026-12-09T22:08:22'
---

# test_artifacts_recover.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

交付件的恢复口径：下电留残渣、重放登记、中断续读。

## 符号

### `test_layered_paths_are_scoped`（method）— 源码第 19 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_artifacts_recover.py:19`

### `test_escape_and_nul_are_refused`（method）— 源码第 27 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_artifacts_recover.py:27`

### `test_bad_layer_names_the_layer`（method）— 源码第 31 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_artifacts_recover.py:31`

### `test_runtime_leftovers_never_show_up`（method）— 源码第 38 行
- 职责: 下电留下的 .tmp / .lock / 缓存目录都是"点开头"，一律不算交付件。
- 位置: `ai_new/modules/agent_test/private/test_artifacts_recover.py:38`

### `test_truncated_read_is_flagged`（method）— 源码第 47 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_artifacts_recover.py:47`

### `test_replayed_registration_does_not_duplicate`（method）— 源码第 53 行
- 职责: 重启后补登记同一条：清单里还是一条，created 不被刷掉。
- 位置: `ai_new/modules/agent_test/private/test_artifacts_recover.py:53`

### `test_resume_read_from_offset`（method）— 源码第 62 行
- 职责: 读到一半断了，按 next_offset 续读，不重不漏。
- 位置: `ai_new/modules/agent_test/private/test_artifacts_recover.py:62`

### `test_purge_clears_rows_of_deleted_owner`（method）— 源码第 73 行
- 职责: 删项目/工单后清清单：只看归属字段也能清掉，不依赖路径前缀写得对。
- 位置: `ai_new/modules/agent_test/private/test_artifacts_recover.py:73`
