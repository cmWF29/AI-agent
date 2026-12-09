---
source: ai_new/modules/agent_test/private/test_gate_diff_coverage.py
hash: 320793dae2969b3535d15911f76085ee4135da3d227c0508dc410fd4cc6ccc5a
symbols:
- test_only_product_python_lines_are_counted
- test_test_code_and_non_python_are_excluded
- test_coverage_lookup_uses_executed_and_missing
- test_evaluate_ignores_non_executable_and_rejects_low_coverage
- test_unmeasured_new_file_fails_even_when_other_lines_are_covered
- test_evaluate_zero_executable_is_pass_but_visible
generated: gen_docs.py v1
updated_at: '2026-11-25T03:45:56'
---

# test_gate_diff_coverage.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

改动行覆盖率门禁的解析口径：只认产品代码新增行，可执行性由 coverage 判定。

## 符号

### `test_only_product_python_lines_are_counted`（method）— 源码第 16 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_gate_diff_coverage.py:16`

### `test_test_code_and_non_python_are_excluded`（method）— 源码第 30 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_gate_diff_coverage.py:30`

### `test_coverage_lookup_uses_executed_and_missing`（method）— 源码第 44 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_gate_diff_coverage.py:44`

### `test_evaluate_ignores_non_executable_and_rejects_low_coverage`（method）— 源码第 53 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_gate_diff_coverage.py:53`

### `test_unmeasured_new_file_fails_even_when_other_lines_are_covered`（method）— 源码第 61 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_gate_diff_coverage.py:61`

### `test_evaluate_zero_executable_is_pass_but_visible`（method）— 源码第 70 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_gate_diff_coverage.py:70`
