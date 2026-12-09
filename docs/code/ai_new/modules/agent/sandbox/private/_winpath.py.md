---
source: ai_new/modules/agent/sandbox/private/_winpath.py
hash: 4c53e8a4e14d9034964a07ccb0e52b6ee0c465a3633d893973700867474539c2
symbols:
- strip_long_prefix
- is_reserved_name
- normalize_segment
- split_root
- canonical
- _segment_codes
- guard_rel
- guard_path
generated: gen_docs.py v1
updated_at: '2026-11-23T09:13:12'
---

# _winpath.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent-sandbox.md 尚未写，按 docs/design/README.md 模板补）

## 概览

Windows 路径语义纯判定（不碰 OS、不读盘，可在 Linux/macOS 上跑同一批单测）。

## 符号

### `strip_long_prefix`（function）— 源码第 31 行
- 职责: 剥离长路径前缀。
- 位置: `ai_new/modules/agent/sandbox/private/_winpath.py:31`

### `is_reserved_name`（function）— 源码第 45 行
- 职责: 段名是否为 Win32 保留设备名（大小写不敏感，忽略扩展名）。
- 位置: `ai_new/modules/agent/sandbox/private/_winpath.py:45`

### `normalize_segment`（function）— 源码第 56 行
- 职责: 段归一：剥段尾点号 / 空格，转小写（Win32 大小写不敏感比较）。
- 位置: `ai_new/modules/agent/sandbox/private/_winpath.py:56`

### `split_root`（function）— 源码第 63 行
- 职责: 把路径拆成根类型 + 根标识 + 分段。
- 位置: `ai_new/modules/agent/sandbox/private/_winpath.py:63`

### `canonical`（function）— 源码第 100 行
- 职责: 生成用于包含比较的规范形式（小写、段尾点空格剥离、``/`` 分隔）。
- 位置: `ai_new/modules/agent/sandbox/private/_winpath.py:100`

### `_segment_codes`（function）— 源码第 115 行
- 职责: 分段级违规判定：穿越 / 保留名。返回错误码或 None。
- 位置: `ai_new/modules/agent/sandbox/private/_winpath.py:115`

### `guard_rel`（function）— 源码第 125 行
- 职责: 相对路径守卫：拒绝绝对路径、盘符、UNC、穿越段、保留设备名。
- 位置: `ai_new/modules/agent/sandbox/private/_winpath.py:125`

### `guard_path`（function）— 源码第 144 行
- 职责: 根目录包含守卫（Windows 语义）。
- 位置: `ai_new/modules/agent/sandbox/private/_winpath.py:144`
