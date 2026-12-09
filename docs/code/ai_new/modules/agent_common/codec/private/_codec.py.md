---
source: ai_new/modules/agent_common/codec/private/_codec.py
hash: aefdc9570cf40a8fd2b0281e7c3f925e36b05b319a08721720f9c734154cbda8
symbols:
- json_encode
- json_decode
- _jsonish
- _json_field
- _json_array
- json_salvage
- fill
- yaml_encode
- yaml_encode_flow
- yaml_decode
- sse_decode
- base64_decode_bytes
- base64_encode
- digest
- nonce
- decode_hex
- hex_from_base64
- wave_decode
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:21'
---

# _codec.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_common-codec.md 尚未写，按 docs/design/README.md 模板补）

## 概览

JSON / SSE / 模板填充。失败是结果：{ok: False, error}，不是异常。

## 符号

### `json_encode`（function）— 源码第 31 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/codec/private/_codec.py:31`

### `json_decode`（function）— 源码第 38 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/codec/private/_codec.py:38`

### `_jsonish`（function）— 源码第 44 行
- 职责: 尽量解一段 JSON 字面量：先严格，再把模型写坏的反斜杠去掉重试。
- 位置: `ai_new/modules/agent_common/codec/private/_codec.py:44`

### `_json_field`（function）— 源码第 54 行
- 职责: 从坏 JSON 里抽一个字符串字段：只认开引号后的原文，按 JSON 字符串规则收口。
- 位置: `ai_new/modules/agent_common/codec/private/_codec.py:54`

### `_json_array`（function）— 源码第 79 行
- 职责: 从坏 JSON 里抽数组字段：按括号深度和字符串状态截取，再走同一套容错解码。
- 位置: `ai_new/modules/agent_common/codec/private/_codec.py:79`

### `json_salvage`（function）— 源码第 108 行
- 职责: 坏收口报文的最小抢救：逐字段抽字符串/数组，抽到任何一项就算结构化。
- 位置: `ai_new/modules/agent_common/codec/private/_codec.py:108`

### `fill`（function）— 源码第 129 行
- 职责: 模板 + 变量 → 文本：坏模板是结果，不是异常。
- 位置: `ai_new/modules/agent_common/codec/private/_codec.py:129`

### `yaml_encode`（function）— 源码第 147 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/codec/private/_codec.py:147`

### `yaml_encode_flow`（function）— 源码第 156 行
- 职责: 报文/SSE 用：YAML flow 单行，保持现有分帧与 Content-Length。
- 位置: `ai_new/modules/agent_common/codec/private/_codec.py:156`

### `yaml_decode`（function）— 源码第 167 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/codec/private/_codec.py:167`

### `sse_decode`（function）— 源码第 174 行
- 职责: 把 `data: {...}` 行解析成对象列表；非 data 行（注释/空行）忽略。
- 位置: `ai_new/modules/agent_common/codec/private/_codec.py:174`

### `base64_decode_bytes`（function）— 源码第 195 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/codec/private/_codec.py:195`

### `base64_encode`（function）— 源码第 202 行
- 职责: 文本/字节 → base64 文本；与 base64_decode_bytes 成对，供契约里成对声明的调用方使用。
- 位置: `ai_new/modules/agent_common/codec/private/_codec.py:202`

### `digest`（function）— 源码第 216 行
- 职责: 摘要：内容指纹，不是业务语义。
- 位置: `ai_new/modules/agent_common/codec/private/_codec.py:216`

### `nonce`（function）— 源码第 235 行
- 职责: 安全随机令牌：URL 安全，给会话/一次性凭证用。
- 位置: `ai_new/modules/agent_common/codec/private/_codec.py:235`

### `decode_hex`（function）— 源码第 248 行
- 职责: hex 字节 → utf8 文本；非 utf8 退 base64 承载。截断阈值与截断标记在此成形。
- 位置: `ai_new/modules/agent_common/codec/private/_codec.py:248`

### `hex_from_base64`（function）— 源码第 268 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/codec/private/_codec.py:268`

### `wave_decode`（function）— 源码第 275 行
- 职责: WAV(PCM) 字节 → {pcm 字节, rate, channels}；压缩/解析失败结构化报错。
- 位置: `ai_new/modules/agent_common/codec/private/_codec.py:275`
