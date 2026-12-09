---
source: ai_new/modules/agent_test/private/test_health_ready.py
hash: 5dc02f99f8c84b96af4620af2be2a0df54684523ac7ecf23d994595ff129b20c
symbols:
- __init__
- test_all_checks_pass_means_ready
- test_empty_checks_is_still_ready
- test_any_failure_marks_not_ready_and_names_it
- setUp
- test_setup_registers_ready_route
- test_ready_reports_all_probes_ok
- test_probe_failure_is_a_result_not_an_exception
- test_probe_success_carries_a_detail
- test_not_ready_reports_503_and_names_the_dependency
- test_all_probes_failing_still_returns_structured_body
generated: gen_docs.py v1
updated_at: '2026-12-09T21:22:54'
---

# test_health_ready.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

就绪探针：ready = 逐项探测 + 全通过才算能对外服务。

## 符号

### `__init__`（method）— 源码第 19 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_health_ready.py:19`

### `test_all_checks_pass_means_ready`（method）— 源码第 32 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_health_ready.py:32`

### `test_empty_checks_is_still_ready`（method）— 源码第 37 行
- 职责: 没有探针可跑（例如极简装配）时不该报"不就绪"，否则探针本身成了故障源。
- 位置: `ai_new/modules/agent_test/private/test_health_ready.py:37`

### `test_any_failure_marks_not_ready_and_names_it`（method）— 源码第 41 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_health_ready.py:41`

### `setUp`（method）— 源码第 52 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_health_ready.py:52`

### `test_setup_registers_ready_route`（method）— 源码第 56 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_health_ready.py:56`

### `test_ready_reports_all_probes_ok`（method）— 源码第 61 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_health_ready.py:61`

### `test_probe_failure_is_a_result_not_an_exception`（method）— 源码第 68 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_health_ready.py:68`

### `test_probe_success_carries_a_detail`（method）— 源码第 77 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_health_ready.py:77`

### `test_not_ready_reports_503_and_names_the_dependency`（method）— 源码第 82 行
- 职责: 探针不能回 2xx：编排器靠状态码判"能不能接流量"，body 只是给人看原因。
- 位置: `ai_new/modules/agent_test/private/test_health_ready.py:82`

### `test_all_probes_failing_still_returns_structured_body`（method）— 源码第 92 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_health_ready.py:92`
