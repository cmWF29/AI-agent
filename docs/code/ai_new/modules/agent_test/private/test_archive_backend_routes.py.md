---
source: ai_new/modules/agent_test/private/test_archive_backend_routes.py
hash: eb6464486f3e214befd2cd3f3d743597e4a3753068b597b4eeaaaf68a5e3d48a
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

### `test_setup_registers_all_routes`（method）— 源码第 28 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_backend_routes.py:28`

### `test_wrappers_forward_payload`（method）— 源码第 40 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_backend_routes.py:40`

### `__init__`（method）— 源码第 61 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_backend_routes.py:61`

### `ZstdCompressor`（method）— 源码第 65 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_backend_routes.py:65`

### `ZstdDecompressor`（method）— 源码第 74 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_backend_routes.py:74`

### `test_available_and_info_without_zstd`（method）— 源码第 85 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_backend_routes.py:85`

### `test_available_and_info_with_zstd`（method）— 源码第 92 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_backend_routes.py:92`

### `test_gzip_roundtrip_and_suffix`（method）— 源码第 97 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_backend_routes.py:97`

### `test_zstd_paths_via_stub_module`（method）— 源码第 108 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_backend_routes.py:108`

### `test_zstd_missing_library_raises`（method）— 源码第 118 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_backend_routes.py:118`

### `test_unknown_algorithm_raises`（method）— 源码第 127 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_backend_routes.py:127`

### `__init__`（method）— 源码第 139 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_backend_routes.py:139`

### `call`（method）— 源码第 150 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_backend_routes.py:150`

### `own`（method）— 源码第 158 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_backend_routes.py:158`

### `exists`（method）— 源码第 161 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_backend_routes.py:161`

### `read_text`（method）— 源码第 164 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_backend_routes.py:164`

### `json_write`（method）— 源码第 168 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_backend_routes.py:168`

### `yaml_read`（method）— 源码第 171 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_backend_routes.py:171`

### `json_decode`（method）— 源码第 175 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_backend_routes.py:175`

### `test_metrics_with_real_hits`（method）— 源码第 183 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_archive_backend_routes.py:183`
