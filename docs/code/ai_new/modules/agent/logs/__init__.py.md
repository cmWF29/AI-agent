---
source: ai_new/modules/agent/logs/__init__.py
hash: f644a1ec19a9ca70b1de28eb46927c69d592849d09ce44193a26188057b7dd17
symbols:
- setup
- _as_handler
- _msg_tpl
- _cfg_paths
- _route_record
- _route_purge
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:19'
---

# __init__.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent-logs.md 尚未写，按 docs/design/README.md 模板补）

## 概览

日志模块：日志数据归属与统一索引清单。成形/分组纯计算在此，落盘由需求 apply。

## 符号

### `setup`（function）— 源码第 11 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/logs/__init__.py:11`

### `_as_handler`（function）— 源码第 21 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/logs/__init__.py:21`

### `_msg_tpl`（function）— 源码第 30 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/logs/__init__.py:30`

### `_cfg_paths`（function）— 源码第 36 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/logs/__init__.py:36`

### `_route_record`（function）— 源码第 41 行
- 职责: 登记清单：不自己 apply，清单写盘效果交调用方并入 effects 串。
- 位置: `ai_new/modules/agent/logs/__init__.py:41`

### `_route_purge`（function）— 源码第 67 行
- 职责: 剔除清单：不自己 apply，清单写盘效果交调用方并入 effects 串。
- 位置: `ai_new/modules/agent/logs/__init__.py:67`
