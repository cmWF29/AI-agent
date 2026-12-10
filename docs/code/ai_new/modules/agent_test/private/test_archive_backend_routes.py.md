---
source: ai_new/modules/agent_test/private/test_archive_backend_routes.py
hash: ed4804a6f327ad429fb0cf916f2e25d0d24eb2ca8a3b8db2852401bbc6bba800
symbols:
- __init__
- register
- test_setup_registers_all_routes
- test_wrappers_forward_payload
- __init__
- ZstdCompressor
- ZstdDecompressor
- test_available_and_info_without_zstd
- test_available_and_info_with_zstd
- test_gzip_roundtrip_and_suffix
- test_zstd_paths_via_stub_module
- test_zstd_missing_library_raises
- test_unknown_algorithm_raises
- __init__
- call
- own
- exists
- read_text
- json_write
- yaml_read
- json_decode
- test_metrics_with_real_hits
generated: gen_docs.py v1
updated_at: '2026-11-26T10:30:59'
---

# test_archive_backend_routes.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

archive 装配面与压缩后端：路由注册/包装、zstd 可选接入、不支持的算法显式报错。

## 符号

### `__init__`（method）— 源码第 20 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_backend_routes.py:20`

### `register`（method）— 源码第 23 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_backend_routes.py:23`

### `test_setup_registers_all_routes`（method）— 源码第 31 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_backend_routes.py:31`

### `test_wrappers_forward_payload`（method）— 源码第 43 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_backend_routes.py:43`

### `__init__`（method）— 源码第 64 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_backend_routes.py:64`

### `ZstdCompressor`（method）— 源码第 68 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_backend_routes.py:68`

### `ZstdDecompressor`（method）— 源码第 77 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_backend_routes.py:77`

### `test_available_and_info_without_zstd`（method）— 源码第 88 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_backend_routes.py:88`

### `test_available_and_info_with_zstd`（method）— 源码第 95 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_backend_routes.py:95`

### `test_gzip_roundtrip_and_suffix`（method）— 源码第 100 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_backend_routes.py:100`

### `test_zstd_paths_via_stub_module`（method）— 源码第 111 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_backend_routes.py:111`

### `test_zstd_missing_library_raises`（method）— 源码第 121 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_backend_routes.py:121`

### `test_unknown_algorithm_raises`（method）— 源码第 130 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_backend_routes.py:130`

### `__init__`（method）— 源码第 142 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_backend_routes.py:142`

### `call`（method）— 源码第 153 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_backend_routes.py:153`

### `own`（method）— 源码第 161 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_backend_routes.py:161`

### `exists`（method）— 源码第 164 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_backend_routes.py:164`

### `read_text`（method）— 源码第 167 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_backend_routes.py:167`

### `json_write`（method）— 源码第 171 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_backend_routes.py:171`

### `yaml_read`（method）— 源码第 174 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_backend_routes.py:174`

### `json_decode`（method）— 源码第 178 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_backend_routes.py:178`

### `test_metrics_with_real_hits`（method）— 源码第 186 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_backend_routes.py:186`
