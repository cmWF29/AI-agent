---
source: ai_new/modules/agent/cloud/private/_seal.py
hash: b03d404fa4b325722266beba5b49a224ec1ce847c9839b0b2095113061d53f9b
symbols:
- __init__
- _b64encode
- _b64decode
- _nonce_bytes
- _random_key_material
- _key_path
- _decode_key
- _read_key_file
- _generate_key_file
- _load_key
- _aad
- is_sealed
- seal
- open_sealed
- seal_map
- open_map
- mask
- mask_map
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:19'
---

# _seal.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent-cloud.md 尚未写，按 docs/design/README.md 模板补）

## 概览

凭证封装层：AES-256-GCM 信封加密。

## 符号

### `__init__`（method）— 源码第 51 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_seal.py:51`

### `_b64encode`（function）— 源码第 58 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_seal.py:58`

### `_b64decode`（function）— 源码第 65 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_seal.py:65`

### `_nonce_bytes`（function）— 源码第 73 行
- 职责: 12 字节随机数：两个 nonce 令牌喂摘要，取前 12 字节；随机数能力归 codec。
- 位置: `ai_new/modules/agent/cloud/private/_seal.py:73`

### `_random_key_material`（function）— 源码第 82 行
- 职责: 32 字节密钥材料：nonce 令牌经摘要派生；熵来自 codec 安全随机令牌。
- 位置: `ai_new/modules/agent/cloud/private/_seal.py:82`

### `_key_path`（function）— 源码第 93 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_seal.py:93`

### `_decode_key`（function）— 源码第 99 行
- 职责: base64 文本 → 32 字节密钥；长度/编码非法抛 SealError。
- 位置: `ai_new/modules/agent/cloud/private/_seal.py:99`

### `_read_key_file`（function）— 源码第 110 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_seal.py:110`

### `_generate_key_file`（function）— 源码第 118 行
- 职责: 密钥文件缺失：0600 安全生成 32 字节随机密钥并原子落盘。
- 位置: `ai_new/modules/agent/cloud/private/_seal.py:118`

### `_load_key`（function）— 源码第 148 行
- 职责: 按优先级取 32 字节主密钥；任何来源失败都显式报错，不回退明文。
- 位置: `ai_new/modules/agent/cloud/private/_seal.py:148`

### `_aad`（function）— 源码第 162 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_seal.py:162`

### `is_sealed`（function）— 源码第 167 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_seal.py:167`

### `seal`（function）— 源码第 171 行
- 职责: 明文 → v1 信封串。secret 必须是非空字符串；明文不回写、不落日志。
- 位置: `ai_new/modules/agent/cloud/private/_seal.py:171`

### `open_sealed`（function）— 源码第 185 行
- 职责: v1 信封串 → 明文；格式不符、tag/AAD 校验失败抛 SealError。
- 位置: `ai_new/modules/agent/cloud/private/_seal.py:185`

### `seal_map`（function）— 源码第 204 行
- 职责: 整包凭证逐个密封；返回新字典，不改动入参。
- 位置: `ai_new/modules/agent/cloud/private/_seal.py:204`

### `open_map`（function）— 源码第 212 行
- 职责: 整包密封凭证逐个解封；返回明文字典（仅内存使用，勿回写、勿进视图）。
- 位置: `ai_new/modules/agent/cloud/private/_seal.py:212`

### `mask`（function）— 源码第 222 行
- 职责: 统一脱敏：任何凭证值进日志/消息/视图前替换为占位符。
- 位置: `ai_new/modules/agent/cloud/private/_seal.py:222`

### `mask_map`（function）— 源码第 227 行
- 职责: 整包凭证脱敏：键保留，值一律占位；不回显密封串或明文。
- 位置: `ai_new/modules/agent/cloud/private/_seal.py:227`
