---
source: ai_new/modules/agent_common/store/private/_docpath.py
hash: 177d9372ce7e6ca713ebc61fb8224b0575bf282f33455960588cda8498fe79f6
symbols:
- _decode_twice
- _segments
- guard_pattern
- guard
- resolve
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:22'
---

# _docpath.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：docs/design/agent_common-store.md

## 概览

文档路径越界校验：相对路径解析成 realpath 后必须落在模块数据根之内。

## 符号

### `_decode_twice`（function）— 源码第 23 行
- 职责: 剥两层百分号编码：单层 ``%2e%2e`` 与双重 ``%252e%252e`` 都还原成字面片段再判。
- 位置: `ai_new/modules/agent_common/store/private/_docpath.py:23`

### `_segments`（function）— 源码第 31 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/private/_docpath.py:31`

### `guard_pattern`（function）— 源码第 35 行
- 职责: glob/walk 的 pattern 校验：保留通配符，其余按 guard 同规格逐段判定。
- 位置: `ai_new/modules/agent_common/store/private/_docpath.py:35`

### `guard`（function）— 源码第 63 行
- 职责: 集中越界/注入校验。
- 位置: `ai_new/modules/agent_common/store/private/_docpath.py:63`

### `resolve`（function）— 源码第 104 行
- 职责: 解析模块数据根之下的相对路径。
- 位置: `ai_new/modules/agent_common/store/private/_docpath.py:104`
