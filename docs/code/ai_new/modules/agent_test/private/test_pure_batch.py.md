---
source: ai_new/modules/agent_test/private/test_pure_batch.py
hash: b8576a74bd1d852aa99b01a9e45c4db0a39960dd6662f7b8559ea80a634e1c50
symbols:
- test_assemble
- test_records
- test_shapes
- test_guards
- test_overrides
- test_norm
- test_apply
- test_brief_context
- test_merge
- test_limit_gate
- test_subprocess
- test_entries
- test_group
- test_fill_degrades_broken_template
- test_json_yaml
- test_json_salvage
- test_json_salvage_string_edges
- test_sse_base64_digest
- test_hex_wave
- test_channel
- test_sandbox
- test_prefix_segments
- test_guards
- test_config
- test_archive
- test_package_wrappers
generated: gen_docs.py v1
updated_at: '2026-11-26T02:51:40'
---

# test_pure_batch.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

纯函数批测：运维/项目/待办/图/日志/编解码/频道/沙箱/Windows 路径。

## 符号

### `test_assemble`（method）— 源码第 28 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_batch.py:28`

### `test_records`（method）— 源码第 55 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_batch.py:55`

### `test_shapes`（method）— 源码第 74 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_batch.py:74`

### `test_guards`（method）— 源码第 94 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_batch.py:94`

### `test_overrides`（method）— 源码第 113 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_batch.py:113`

### `test_norm`（method）— 源码第 140 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_batch.py:140`

### `test_apply`（method）— 源码第 151 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_batch.py:151`

### `test_brief_context`（method）— 源码第 187 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_batch.py:187`

### `test_merge`（method）— 源码第 201 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_batch.py:201`

### `test_limit_gate`（method）— 源码第 223 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_batch.py:223`

### `test_subprocess`（method）— 源码第 238 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_batch.py:238`

### `test_entries`（method）— 源码第 252 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_batch.py:252`

### `test_group`（method）— 源码第 271 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_batch.py:271`

### `test_fill_degrades_broken_template`（method）— 源码第 286 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_batch.py:286`

### `test_json_yaml`（method）— 源码第 302 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_batch.py:302`

### `test_json_salvage`（method）— 源码第 313 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_batch.py:313`

### `test_json_salvage_string_edges`（method）— 源码第 330 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_batch.py:330`

### `test_sse_base64_digest`（method）— 源码第 342 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_batch.py:342`

### `test_hex_wave`（method）— 源码第 361 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_batch.py:361`

### `test_channel`（method）— 源码第 385 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_batch.py:385`

### `test_sandbox`（method）— 源码第 397 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_batch.py:397`

### `test_prefix_segments`（method）— 源码第 426 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_batch.py:426`

### `test_guards`（method）— 源码第 444 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_batch.py:444`

### `test_config`（method）— 源码第 466 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_batch.py:466`

### `test_archive`（method）— 源码第 520 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_batch.py:520`

### `test_package_wrappers`（method）— 源码第 554 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_pure_batch.py:554`
