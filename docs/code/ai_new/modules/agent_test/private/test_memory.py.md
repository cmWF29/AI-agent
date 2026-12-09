---
source: ai_new/modules/agent_test/private/test_memory.py
hash: 3af2b07f775da455c05275f994041dc9abf7ea9cd91b6738d74ba14028efab98
symbols:
- __init__
- register
- call
- acall
- __init__
- registered
- test_empty_normalize_and_render
- test_render_fallback_mark_true_puts_literal_on_first_line
- test_render_fallback_false_keeps_exact_output
- test_context_view_prefers_memory_over_summary
- test_chunk
- test_source_items_dedupe_and_render_sections
- test_strip
- test_setup
- test_compress_empty_and_prompt_missing
- test_compress_llm_fail_json_fail_and_semantics_not_judged
- test_compress_chunks_merge
- test_compress_keeps_previous_paths_without_false_invented
- test_compress_replaces_superseded_previous
- test_compress_last_chunk_wins_without_semantic_gate
- test_compress_empty_state_keeps_previous
generated: gen_docs.py v1
updated_at: '2026-12-04T02:36:54'
---

# test_memory.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

工作记忆纯函数与压缩路由：保真校验、分块、失败兜底。

## 符号

### `__init__`（method）— 源码第 18 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_memory.py:18`

### `register`（method）— 源码第 24 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_memory.py:24`

### `call`（method）— 源码第 28 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_memory.py:28`

### `acall`（method）— 源码第 41 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_memory.py:41`

### `__init__`（method）— 源码第 49 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_memory.py:49`

### `registered`（method）— 源码第 53 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_memory.py:53`

### `test_empty_normalize_and_render`（method）— 源码第 58 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_memory.py:58`

### `test_render_fallback_mark_true_puts_literal_on_first_line`（method）— 源码第 80 行
- 职责: fallback=True：标记字面量独占首行，其后换行接原渲染内容。
- 位置: `ai_new/modules/agent_test/private/test_memory.py:80`

### `test_render_fallback_false_keeps_exact_output`（method）— 源码第 89 行
- 职责: fallback=False：输出与加标记前逐字节一致，断言完整期望串。
- 位置: `ai_new/modules/agent_test/private/test_memory.py:89`

### `test_context_view_prefers_memory_over_summary`（method）— 源码第 97 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_memory.py:97`

### `test_chunk`（method）— 源码第 109 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_memory.py:109`

### `test_source_items_dedupe_and_render_sections`（method）— 源码第 127 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_memory.py:127`

### `test_strip`（method）— 源码第 149 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_memory.py:149`

### `test_setup`（method）— 源码第 164 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_memory.py:164`

### `test_compress_empty_and_prompt_missing`（method）— 源码第 170 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_memory.py:170`

### `test_compress_llm_fail_json_fail_and_semantics_not_judged`（method）— 源码第 190 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_memory.py:190`

### `test_compress_chunks_merge`（method）— 源码第 217 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_memory.py:217`

### `test_compress_keeps_previous_paths_without_false_invented`（method）— 源码第 232 行
- 职责: 上一轮记忆里的真实路径被压缩者保留时，不能当成本轮编造而整批兜底。
- 位置: `ai_new/modules/agent_test/private/test_memory.py:232`

### `test_compress_replaces_superseded_previous`（method）— 源码第 251 行
- 职责: previous 里的旧状态可被新结论替换，不再与旧版一起累积。
- 位置: `ai_new/modules/agent_test/private/test_memory.py:251`

### `test_compress_last_chunk_wins_without_semantic_gate`（method）— 源码第 269 行
- 职责: 系统不替压缩者判语义：模型自己输出“完整状态”，末块给什么就用什么。
- 位置: `ai_new/modules/agent_test/private/test_memory.py:269`

### `test_compress_empty_state_keeps_previous`（method）— 源码第 287 行
- 职责: 压缩者回空状态时不能把已有记忆清空：没有新结论就沿用上一轮快照。
- 位置: `ai_new/modules/agent_test/private/test_memory.py:287`
