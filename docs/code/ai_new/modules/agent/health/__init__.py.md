---
source: ai_new/modules/agent/health/__init__.py
hash: d55bf9c4366874cb0e23fa7847ee04505614789558c928f58ed90fe1077c9999
symbols:
- setup
- _probe
- _route_ready
- start
- mount
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:19'
---

# __init__.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：docs/design/agent-health.md

## 概览

健康模块：探针与聚合的纯计算；uptime 起点在装配期注入。

## 符号

### `setup`（function）— 源码第 9 行
- 职责: 装配入口：只收数据（起点先占位，模块清单在 start 期补齐）。
- 位置: `ai_new/modules/agent/health/__init__.py:9`

### `_probe`（function）— 源码第 31 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/health/__init__.py:31`

### `_route_ready`（function）— 源码第 38 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/health/__init__.py:38`

### `start`（function）— 源码第 53 行
- 职责: 上线入口：起点与模块清单都是数据，一次性注入。
- 位置: `ai_new/modules/agent/health/__init__.py:53`

### `mount`（function）— 源码第 60 行
- 职责: 装配数据：谁要算 uptime，就把这份数据当入参传进来。
- 位置: `ai_new/modules/agent/health/__init__.py:60`
