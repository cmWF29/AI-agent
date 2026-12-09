---
source: ai_new/modules/agent/auth/__init__.py
hash: eb8926db6e0c3ccad836555487776606a49f868b822ceaa51b850e7b6401234b
symbols:
- _auth_cfg
- _weak_digest
- _default_warning
- _msg_tpl
- _cfg_paths
- _guard_cfg
- _throttle_read
- _throttle_mutate
- _guard_check
- _as_handler
- setup
- _too_many
- _route_login
- _route_change_password
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:19'
---

# __init__.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent-auth.md 尚未写，按 docs/design/README.md 模板补）

## 概览

鉴权模块：凭据比对、会话形状，以及给 HTTP 闸用的系统校验路由。

## 符号

### `_auth_cfg`（function）— 源码第 14 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/auth/__init__.py:14`

### `_weak_digest`（function）— 源码第 19 行
- 职责: 默认口令 ``salt:123456`` 的摘要；算不出返回空串，纯判定侧按非默认处理。
- 位置: `ai_new/modules/agent/auth/__init__.py:19`

### `_default_warning`（function）— 源码第 27 行
- 职责: 默认/空口令判定：读配置 → 算默认口令摘要 → 交纯函数判定。
- 位置: `ai_new/modules/agent/auth/__init__.py:27`

### `_msg_tpl`（function）— 源码第 33 行
- 职责: 消息模板表：auth 模块自己的 data，读不到就退化成空。
- 位置: `ai_new/modules/agent/auth/__init__.py:33`

### `_cfg_paths`（function）— 源码第 40 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/auth/__init__.py:40`

### `_guard_cfg`（function）— 源码第 50 行
- 职责: 登录节流配置：缺失走安全默认；非法数字回默认，不让坏配置把登录打 500。
- 位置: `ai_new/modules/agent/auth/__init__.py:50`

### `_throttle_read`（function）— 源码第 66 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/auth/__init__.py:66`

### `_throttle_mutate`（function）— 源码第 73 行
- 职责: CAS 更新节流台账：并发失败重读重算；台账写不进去按 fail-closed 返回错误。
- 位置: `ai_new/modules/agent/auth/__init__.py:73`

### `_guard_check`（function）— 源码第 95 行
- 职责: 登录前只读检查；配置关闭时直接放行，连台账都不读。
- 位置: `ai_new/modules/agent/auth/__init__.py:95`

### `_as_handler`（function）— 源码第 108 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/auth/__init__.py:108`

### `setup`（function）— 源码第 117 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/auth/__init__.py:117`

### `_too_many`（function）— 源码第 199 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/auth/__init__.py:199`

### `_route_login`（function）— 源码第 206 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/auth/__init__.py:206`

### `_route_change_password`（function）— 源码第 256 行
- 职责: 改密闭环：读配置 → 摘要旧/新/确认 → 纯函数校验 → 写配置新摘要。不落会话。
- 位置: `ai_new/modules/agent/auth/__init__.py:256`
