---
source: ai_new/modules/agent_test/private/test_memory.py
hash: be494828e1c2949cd6b3b3a944bee8fcf0e83ef52ed99eb81919b0d8d790bf5e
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
- test_merge_dedupe_and_ids
- test_entities_and_validate
- test_fallback_and_chunk
- test_source_items_dedupe_and_render_sections
- test_strip
- test_setup
- test_compress_empty_and_prompt_missing
- test_compress_llm_fail_json_fail_and_invented
- test_compress_chunks_merge
- test_compress_keeps_previous_paths_without_false_invented
- test_compress_replaces_superseded_previous
- test_compress_fallback_keeps_latest_state_after_chunks
- test_compress_empty_state_keeps_previous
generated: gen_docs.py v1
updated_at: '2026-12-04T02:36:54'
---

# test_memory.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 职责/入参出参/副作用/依赖/不变量/关联需求由人工在下方补充；生成器只提取 docstring 与符号。

## 概览

工作记忆纯函数与压缩路由：保真校验、分块、失败兜底。

## 符号

### `__init__`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `register`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `call`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `acall`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `__init__`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `registered`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_empty_normalize_and_render`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_render_fallback_mark_true_puts_literal_on_first_line`（method）
- 职责: fallback=True：标记字面量独占首行，其后换行接原渲染内容。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_render_fallback_false_keeps_exact_output`（method）
- 职责: fallback=False：输出与加标记前逐字节一致，断言完整期望串。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_context_view_prefers_memory_over_summary`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_merge_dedupe_and_ids`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_entities_and_validate`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_fallback_and_chunk`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_source_items_dedupe_and_render_sections`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_strip`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_setup`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_compress_empty_and_prompt_missing`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_compress_llm_fail_json_fail_and_invented`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_compress_chunks_merge`（method）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_compress_keeps_previous_paths_without_false_invented`（method）
- 职责: 上一轮记忆里的真实路径被压缩者保留时，不能当成本轮编造而整批兜底。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_compress_replaces_superseded_previous`（method）
- 职责: previous 里的旧状态可被新结论替换，不再与旧版一起累积。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_compress_fallback_keeps_latest_state_after_chunks`（method）
- 职责: 末块校验失败时用最后一个中间状态兜底，不能退回原始 previous。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `test_compress_empty_state_keeps_previous`（method）
- 职责: 压缩者回空状态时不能把已有记忆清空：没有新结论就沿用上一轮快照。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充
