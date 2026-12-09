---
source: ai_new/modules/agent_test/private/test_asr.py
hash: 40f0e95ef71256927c937e0fc40f63454babcb1db188a93e1f2e1b17e19dccb8
symbols:
- __init__
- is_dir
- list_dir
- __init__
- own
- __init__
- api
- call
- setUp
- tearDown
- test_chunk_size_guards
- test_model_missing
- test_engine_import_error
- test_model_load_failed
- test_model_cache_hit
- test_transcribe_model_error_passthrough
- test_transcribe_bad_audio
- test_transcribe_bad_chunk_config
- test_transcribe_recognizer_import_error
- test_transcribe_chunks_tail_and_decode_failure
- test_route_transcribe_invalid_then_present
- test_setup_and_route_failure_and_pure_empty
- test_decode_json_bad_json
generated: gen_docs.py v1
updated_at: '2026-11-25T17:05:17'
---

# test_asr.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

ASR 适配层：无模型/无引擎/坏配置/损坏音频/分块识别全部走结构化错误或真识别分支。

## 符号

### `__init__`（method）— 源码第 18 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_asr.py:18`

### `is_dir`（method）— 源码第 23 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_asr.py:23`

### `list_dir`（method）— 源码第 26 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_asr.py:26`

### `__init__`（method）— 源码第 31 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_asr.py:31`

### `own`（method）— 源码第 34 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_asr.py:34`

### `__init__`（method）— 源码第 41 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_asr.py:41`

### `api`（method）— 源码第 46 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_asr.py:46`

### `call`（method）— 源码第 49 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_asr.py:49`

### `setUp`（method）— 源码第 57 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_asr.py:57`

### `tearDown`（method）— 源码第 60 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_asr.py:60`

### `test_chunk_size_guards`（method）— 源码第 63 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_asr.py:63`

### `test_model_missing`（method）— 源码第 70 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_asr.py:70`

### `test_engine_import_error`（method）— 源码第 75 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_asr.py:75`

### `test_model_load_failed`（method）— 源码第 82 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_asr.py:82`

### `test_model_cache_hit`（method）— 源码第 90 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_asr.py:90`

### `test_transcribe_model_error_passthrough`（method）— 源码第 100 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_asr.py:100`

### `test_transcribe_bad_audio`（method）— 源码第 104 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_asr.py:104`

### `test_transcribe_bad_chunk_config`（method）— 源码第 112 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_asr.py:112`

### `test_transcribe_recognizer_import_error`（method）— 源码第 125 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_asr.py:125`

### `test_transcribe_chunks_tail_and_decode_failure`（method）— 源码第 134 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_asr.py:134`

### `test_route_transcribe_invalid_then_present`（method）— 源码第 163 行
- 职责: 路由：坏音频直接回校验错误；好音频走识别并把文本交给 present。
- 位置: `ai_new/modules/agent_test/private/test_asr.py:163`

### `test_setup_and_route_failure_and_pure_empty`（method）— 源码第 176 行
- 职责: 装配登记、识别失败透出、空音频/空文本校验。
- 位置: `ai_new/modules/agent_test/private/test_asr.py:176`

### `test_decode_json_bad_json`（method）— 源码第 201 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_asr.py:201`
