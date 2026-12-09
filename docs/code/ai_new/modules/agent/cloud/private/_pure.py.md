---
source: ai_new/modules/agent/cloud/private/_pure.py
hash: 5c0bcb60df71ff9842a6975f5dde741ad96564bbeef25687a0fe22db39e5e904
symbols:
- empty_state
- build_entry
- normalize_caller
- authorize
- validate_profile
- is_hidden_rel
- sanitize_key
- diff_plan
- backoff_delay
- backoff_jittered
- mask_profile
- status_view
- project_sync_view
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:19'
---

# _pure.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent-cloud.md 尚未写，按 docs/design/README.md 模板补）

## 概览

云端资料库纯计算：profile 校验、权限判定、清单差分、退避、视图脱敏。

## 符号

### `empty_state`（function）— 源码第 55 行
- 职责: 空台账：profiles / active / manifests（上次推送清单）/ ledger / resume（断点续传）。
- 位置: `ai_new/modules/agent/cloud/private/_pure.py:55`

### `build_entry`（function）— 源码第 60 行
- 职责: 清单条目成形：sha256 + size + mtime 三件套齐备，供增量比对与断点续传。
- 位置: `ai_new/modules/agent/cloud/private/_pure.py:60`

### `normalize_caller`（function）— 源码第 79 行
- 职责: 会话/请求上下文 → 权限调用方；角色、项目、工单以传入上下文为准，模型参数不可改写。
- 位置: `ai_new/modules/agent/cloud/private/_pure.py:79`

### `authorize`（function）— 源码第 94 行
- 职责: 权限判定：配置动作仅 global 作用域或管理员角色；只读动作放行。
- 位置: `ai_new/modules/agent/cloud/private/_pure.py:94`

### `validate_profile`（function）— 源码第 111 行
- 职责: 校验并规范化 profile。返回 ``{"ok", "errors", "profile"}``；errors 为代码列表。
- 位置: `ai_new/modules/agent/cloud/private/_pure.py:111`

### `is_hidden_rel`（function）— 源码第 179 行
- 职责: 同步清单是否属于内部隐藏路径：任意一段以 ``.`` 开头即视为内部件。
- 位置: `ai_new/modules/agent/cloud/private/_pure.py:179`

### `sanitize_key`（function）— 源码第 189 行
- 职责: 远端对象键校验：委托给 _guard；返回规范化 posix 键或 None。
- 位置: `ai_new/modules/agent/cloud/private/_pure.py:189`

### `diff_plan`（function）— 源码第 196 行
- 职责: 本地清单 × 上次推送清单 × 远端现状 → 推送计划。
- 位置: `ai_new/modules/agent/cloud/private/_pure.py:196`

### `backoff_delay`（function）— 源码第 241 行
- 职责: 指数退避：第 attempt 次失败后的等待秒数；attempt 从 0 起。
- 位置: `ai_new/modules/agent/cloud/private/_pure.py:241`

### `backoff_jittered`（function）— 源码第 248 行
- 职责: 指数退避 + 抖动：在指数值上叠加 ``ratio`` 比例内抖动，封顶 cap_s。
- 位置: `ai_new/modules/agent/cloud/private/_pure.py:248`

### `mask_profile`（function）— 源码第 264 行
- 职责: 脱敏视图：凭证值一律替换，密封串与明文都不进前端/日志。
- 位置: `ai_new/modules/agent/cloud/private/_pure.py:264`

### `status_view`（function）— 源码第 271 行
- 职责: 全局同步状态：当前 profile 脱敏视图 + 最近一次运行摘要 + 计数。
- 位置: `ai_new/modules/agent/cloud/private/_pure.py:271`

### `project_sync_view`（function）— 源码第 290 行
- 职责: 项目只读视图：是否已纳入全局同步；不返回端点与凭证。
- 位置: `ai_new/modules/agent/cloud/private/_pure.py:290`
