---
source: ai_new/modules/agent/sandbox/private/_pure.py
hash: 7450e444ad30bcf6c013eea918e7462fe2d17240ad343d12f53e5072303fb7be
symbols:
- describe
- _root_segments
- validate_root
- pick_tier
- plan
- _posix_norm
- _posix_guard
- guard_path
- mechanism_diff
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:20'
---

# _pure.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent-sandbox.md 尚未写，按 docs/design/README.md 模板补）

## 概览

隔离档位策略纯计算：轻/强两档描述、切换条件、资源开销、执行计划。

## 符号

### `describe`（function）— 源码第 91 行
- 职责: 两档描述 + 条件 + 开销表（只读策略数据，不含本机探测结果）。
- 位置: `ai_new/modules/agent/sandbox/private/_pure.py:91`

### `_root_segments`（function）— 源码第 101 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/sandbox/private/_pure.py:101`

### `validate_root`（function）— 源码第 113 行
- 职责: 项目根路径校验：必须绝对、无 .. 穿越片段。
- 位置: `ai_new/modules/agent/sandbox/private/_pure.py:113`

### `pick_tier`（function）— 源码第 121 行
- 职责: 按策略选择档位。
- 位置: `ai_new/modules/agent/sandbox/private/_pure.py:121`

### `plan`（function）— 源码第 142 行
- 职责: 生成执行计划（纯计划，不起进程、不写盘）。
- 位置: `ai_new/modules/agent/sandbox/private/_pure.py:142`

### `_posix_norm`（function）— 源码第 177 行
- 职责: POSIX 纯字符串归一：``.`` 丢弃，``..`` 弹栈；不解析真实链接。
- 位置: `ai_new/modules/agent/sandbox/private/_pure.py:177`

### `_posix_guard`（function）— 源码第 191 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/sandbox/private/_pure.py:191`

### `guard_path`（function）— 源码第 211 行
- 职责: 平台感知的根包含守卫（纯判定，不读 stdlib）。
- 位置: `ai_new/modules/agent/sandbox/private/_pure.py:211`

### `mechanism_diff`（function）— 源码第 286 行
- 职责: 轻/强档五维度机制对照（只读策略数据，不含本机探测结果）。
- 位置: `ai_new/modules/agent/sandbox/private/_pure.py:286`
