---
source: ai_new/modules/agent/artifacts/__init__.py
hash: 826ef260a98c920b0ec541d6e00b117b51a5a2b39de28e41448ea0e2c2441c68
symbols:
- setup
- _cfg_paths
- _msg_tpl
- _as_handler
- _cfg
- _scope
- _scope_raw
- _route_resolve
- _route_purge
- _route_save
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:19'
---

# __init__.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent-artifacts.md 尚未写，按 docs/design/README.md 模板补）

## 概览

交付件模块：分层路径与读取成形。落盘/取盘在 artifacts-* 需求里。

## 符号

### `setup`（function）— 源码第 7 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/artifacts/__init__.py:7`

### `_cfg_paths`（function）— 源码第 49 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/artifacts/__init__.py:49`

### `_msg_tpl`（function）— 源码第 54 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/artifacts/__init__.py:54`

### `_as_handler`（function）— 源码第 60 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/artifacts/__init__.py:60`

### `_cfg`（function）— 源码第 69 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/artifacts/__init__.py:69`

### `_scope`（function）— 源码第 74 行
- 职责: 范围归一只有 scope 一处实现：交付件只消费 canonical id。
- 位置: `ai_new/modules/agent/artifacts/__init__.py:74`

### `_scope_raw`（function）— 源码第 79 行
- 职责: 档案/目录反查要保留原始大小写：工单目录是 `T-...`，落盘键才是小写。
- 位置: `ai_new/modules/agent/artifacts/__init__.py:79`

### `_route_resolve`（function）— 源码第 84 行
- 职责: 交付件归属解析：工单层以工单档案的项目为准；项目层用显式 project。
- 位置: `ai_new/modules/agent/artifacts/__init__.py:84`

### `_route_purge`（function）— 源码第 108 行
- 职责: 删项目/工单时清交付件索引：目录删掉后，清单条目也必须随归属一起消失。
- 位置: `ai_new/modules/agent/artifacts/__init__.py:108`

### `_route_save`（function）— 源码第 139 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/artifacts/__init__.py:139`
