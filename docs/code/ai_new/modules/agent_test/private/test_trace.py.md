---
source: ai_new/modules/agent_test/private/test_trace.py
hash: 1bdb238a3f9010eb7777ffe0f2750226f856ca876fe81817726eb9f0f0bdc142
symbols:
- __init__
- dir
- append_text_locked
- read_text
- is_dir
- list_dir
- __init__
- own
- register
- setUp
- test_setup_attach_open_close
- test_sampling_and_queue_overflow
- test_read_day_filters_and_errors
- test_get_list_slow_recent
- test_flush_and_sampling_fallbacks
- test_setup_config_fallbacks
- test_flush_batch_writes_and_reports_errors
generated: gen_docs.py v1
updated_at: '2026-11-25T23:05:42'
---

# test_trace.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

trace 链路：开关/采样、span 开关、按天读回、列表与慢调用聚合。

## 符号

### `__init__`（method）— 源码第 17 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_trace.py:17`

### `dir`（method）— 源码第 22 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_trace.py:22`

### `append_text_locked`（method）— 源码第 25 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_trace.py:25`

### `read_text`（method）— 源码第 28 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_trace.py:28`

### `is_dir`（method）— 源码第 33 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_trace.py:33`

### `list_dir`（method）— 源码第 36 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_trace.py:36`

### `__init__`（method）— 源码第 42 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_trace.py:42`

### `own`（method）— 源码第 49 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_trace.py:49`

### `register`（method）— 源码第 52 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_trace.py:52`

### `setUp`（method）— 源码第 57 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_trace.py:57`

### `test_setup_attach_open_close`（method）— 源码第 64 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_trace.py:64`

### `test_sampling_and_queue_overflow`（method）— 源码第 91 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_trace.py:91`

### `test_read_day_filters_and_errors`（method）— 源码第 108 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_trace.py:108`

### `test_get_list_slow_recent`（method）— 源码第 122 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_trace.py:122`

### `test_flush_and_sampling_fallbacks`（method）— 源码第 158 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_trace.py:158`

### `test_setup_config_fallbacks`（method）— 源码第 177 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_trace.py:177`

### `test_flush_batch_writes_and_reports_errors`（method）— 源码第 191 行
- 职责: 写盘必须走真实存储面（append_text_locked）；失败要留痕，不许静默。
- 位置: `ai_new/modules/agent_test/private/test_trace.py:191`
