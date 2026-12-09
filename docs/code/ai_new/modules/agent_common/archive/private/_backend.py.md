---
source: ai_new/modules/agent_common/archive/private/_backend.py
hash: dc3b22ff5876cc6bdb6a598650cb98ef275235e23366b311dd34e128484a56b6
symbols:
- available_algorithms
- backend_info
- _zstd_compress
- _zstd_decompress
- compress_bytes
- decompress_bytes
- suffix_for
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:21'
---

# _backend.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_common-archive.md 尚未写，按 docs/design/README.md 模板补）

## 概览

压缩后端：gzip 为必然可用基线，zstd 为可选接入点。

## 符号

### `available_algorithms`（function）— 源码第 18 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/archive/private/_backend.py:18`

### `backend_info`（function）— 源码第 25 行
- 职责: 后端档位上报：zstd 未装时显式标未接入，不冒充支持。
- 位置: `ai_new/modules/agent_common/archive/private/_backend.py:25`

### `_zstd_compress`（function）— 源码第 38 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/archive/private/_backend.py:38`

### `_zstd_decompress`（function）— 源码第 43 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/archive/private/_backend.py:43`

### `compress_bytes`（function）— 源码第 48 行
- 职责: 压缩原始字节；返回 ``{data, algorithm}``。
- 位置: `ai_new/modules/agent_common/archive/private/_backend.py:48`

### `decompress_bytes`（function）— 源码第 61 行
- 职责: 按记录里的算法解压；算法不匹配 / 流损坏抛异常，不静默返回坏数据。
- 位置: `ai_new/modules/agent_common/archive/private/_backend.py:61`

### `suffix_for`（function）— 源码第 77 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/archive/private/_backend.py:77`
