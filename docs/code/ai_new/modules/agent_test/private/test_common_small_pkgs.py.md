---
source: ai_new/modules/agent_test/private/test_common_small_pkgs.py
hash: bb493930d20b6dbcf4195037a0164809dd71727d40449fc70c882dcce3bc16a2
symbols:
- test_wrappers_delegate
- test_setup_mounts_and_registers
- test_routes
- test_setup_registers_five_routes
- test_wrappers
- test_yaml_output_has_no_anchors
- ctx
- test_setup_skips_register_when_tool_exists
- test_setup_registers_tool_once
- test_apply_with_flat_args
- test_context
- test_as_handler_keeps_supplied_tpl
- test_as_handler_reads_tpl_when_absent
- test_purge_without_project_prefix_and_bad_ticket
- test_assemble_counts_statuses
- test_assemble_empty
- test_live
- __init__
- recv
- sendall
- test_unpack_fallback
- test_pack_without_token
- test_pack_and_send
- test_read_frame_partial_head_then_eof
- test_read_frame_bad_length
- test_read_frame_truncated_body
- test_read_frame_ok_split
- root
- build
- test_build_default_and_routes
- test_route_literals_skips_products
- test_build_rejections
generated: gen_docs.py v1
updated_at: '2026-11-26T10:56:28'
---

# test_common_small_pkgs.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

平台小包装配面与协议边角：hooks/runtime/codec/todos/logs/health、帧收发与通道编译。

## 符号

### `test_wrappers_delegate`（method）— 源码第 19 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_common_small_pkgs.py:19`

### `test_setup_mounts_and_registers`（method）— 源码第 30 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_common_small_pkgs.py:30`

### `test_routes`（method）— 源码第 41 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_common_small_pkgs.py:41`

### `test_setup_registers_five_routes`（method）— 源码第 51 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_common_small_pkgs.py:51`

### `test_wrappers`（method）— 源码第 63 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_common_small_pkgs.py:63`

### `test_yaml_output_has_no_anchors`（method）— 源码第 69 行
- 职责: 同一对象重复出现也不打锚点：&id001/*id001 是非 YAML 调用方读不懂的噪音。
- 位置: `ai_new/modules/agent_test/private/test_common_small_pkgs.py:69`

### `ctx`（method）— 源码第 81 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_common_small_pkgs.py:81`

### `test_setup_skips_register_when_tool_exists`（method）— 源码第 90 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_common_small_pkgs.py:90`

### `test_setup_registers_tool_once`（method）— 源码第 96 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_common_small_pkgs.py:96`

### `test_apply_with_flat_args`（method）— 源码第 101 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_common_small_pkgs.py:101`

### `test_context`（method）— 源码第 110 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_common_small_pkgs.py:110`

### `test_as_handler_keeps_supplied_tpl`（method）— 源码第 117 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_common_small_pkgs.py:117`

### `test_as_handler_reads_tpl_when_absent`（method）— 源码第 125 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_common_small_pkgs.py:125`

### `test_purge_without_project_prefix_and_bad_ticket`（method）— 源码第 135 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_common_small_pkgs.py:135`

### `test_assemble_counts_statuses`（method）— 源码第 157 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_common_small_pkgs.py:157`

### `test_assemble_empty`（method）— 源码第 165 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_common_small_pkgs.py:165`

### `test_live`（method）— 源码第 170 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_common_small_pkgs.py:170`

### `__init__`（method）— 源码第 175 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_common_small_pkgs.py:175`

### `recv`（method）— 源码第 179 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_common_small_pkgs.py:179`

### `sendall`（method）— 源码第 184 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_common_small_pkgs.py:184`

### `test_unpack_fallback`（method）— 源码第 189 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_common_small_pkgs.py:189`

### `test_pack_without_token`（method）— 源码第 195 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_common_small_pkgs.py:195`

### `test_pack_and_send`（method）— 源码第 201 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_common_small_pkgs.py:201`

### `test_read_frame_partial_head_then_eof`（method）— 源码第 210 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_common_small_pkgs.py:210`

### `test_read_frame_bad_length`（method）— 源码第 213 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_common_small_pkgs.py:213`

### `test_read_frame_truncated_body`（method）— 源码第 217 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_common_small_pkgs.py:217`

### `test_read_frame_ok_split`（method）— 源码第 220 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_common_small_pkgs.py:220`

### `root`（method）— 源码第 225 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_common_small_pkgs.py:225`

### `build`（method）— 源码第 232 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_common_small_pkgs.py:232`

### `test_build_default_and_routes`（method）— 源码第 238 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_common_small_pkgs.py:238`

### `test_route_literals_skips_products`（method）— 源码第 247 行
- 职责: 源码字面量扫描：跳过 data/ 与 __pycache__ 产物，只收本仓模块的 模块.函数 串。
- 位置: `ai_new/modules/agent_test/private/test_common_small_pkgs.py:247`

### `test_build_rejections`（method）— 源码第 264 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_common_small_pkgs.py:264`
