---
source: ai_new/modules/agent_common/demand_engine/private/_engine.py
hash: b102157727081b6614a6053a809b6a997d25b0bf4a17eb4da6063ab96c37d0f9
symbols:
- _store_base
- _slug
- _canon
- __init__
- _load
- _signature
- _read_all
- reload
- _views_using
- notify_write
- _publish_badges
- items
- view_index
- view_spec
- manifest
- console
- screens
- inventory
- chrome
- set_enabled
- _span
- _span_close
- run_callable
- arun_callable
- dispatch
- adispatch
- _run_callable
- _event_digest
- _claim
- _settle
- _dispatch
- _arun_callable
- _adispatch
- _as_hooks
- _md
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:22'
---

# _engine.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：docs/design/agent_common-demand_engine.md

## 概览

需求引擎实现：把 data/demands/*.json 读成"可执行的需求"，在 hook 触发时跑它们。

## 符号

### `_store_base`（function）— 源码第 30 行
- 职责: 数据根的可比较标识：真实模块用 root，测试桩用 _real('demands')。
- 位置: `ai_new/modules/agent_common/demand_engine/private/_engine.py:30`

### `_slug`（function）— 源码第 42 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/demand_engine/private/_engine.py:42`

### `_canon`（function）— 源码第 47 行
- 职责: 稳定文本：键按字典序、值递归，保证同一事实两次算出的摘要相同。
- 位置: `ai_new/modules/agent_common/demand_engine/private/_engine.py:47`

### `__init__`（method）— 源码第 64 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/demand_engine/private/_engine.py:64`

### `_load`（method）— 源码第 72 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/demand_engine/private/_engine.py:72`

### `_signature`（method）— 源码第 81 行
- 职责: 需求目录的指纹（文件名+大小+修改时刻）；无存储上下文时回 None，退化成不比对。
- 位置: `ai_new/modules/agent_common/demand_engine/private/_engine.py:81`

### `_read_all`（method）— 源码第 95 行
- 职责: 按文件名+大小+修改时刻做单文件解析缓存：只重解被改过的那一条。
- 位置: `ai_new/modules/agent_common/demand_engine/private/_engine.py:95`

### `reload`（method）— 源码第 124 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/demand_engine/private/_engine.py:124`

### `_views_using`（method）— 源码第 131 行
- 职责: 反查：哪些视图把某条数据源当 as 用；返回 [{view, as}]。
- 位置: `ai_new/modules/agent_common/demand_engine/private/_engine.py:131`

### `notify_write`（method）— 源码第 144 行
- 职责: 写需求跑完：声明了 touch 就按数据源推失效，没声明就不发（不噪）。
- 位置: `ai_new/modules/agent_common/demand_engine/private/_engine.py:144`

### `_publish_badges`（method）— 源码第 164 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/demand_engine/private/_engine.py:164`

### `items`（method）— 源码第 180 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/demand_engine/private/_engine.py:180`

### `view_index`（method）— 源码第 191 行
- 职责: 视图索引：路由骨架（key/params/default/nav/menu）+ 全局表单目录。
- 位置: `ai_new/modules/agent_common/demand_engine/private/_engine.py:191`

### `view_spec`（method）— 源码第 216 行
- 职责: 当前视图的完整规格：只回这一页，不再把全部页面随首屏一起搬。
- 位置: `ai_new/modules/agent_common/demand_engine/private/_engine.py:216`

### `manifest`（method）— 源码第 225 行
- 职责: 全量需求的可视化形状：每条需求的执行链 + 树节点（成形归模块，渲染只认节点）。
- 位置: `ai_new/modules/agent_common/demand_engine/private/_engine.py:225`

### `console`（method）— 源码第 285 行
- 职责: 控制台外壳：品牌、词表、配色 + 导航菜单一次下发。
- 位置: `ai_new/modules/agent_common/demand_engine/private/_engine.py:285`

### `screens`（method）— 源码第 324 行
- 职责: 界面状态图：节点=界面状态（页面/浮层），边=具体控件点下去到哪个状态。
- 位置: `ai_new/modules/agent_common/demand_engine/private/_engine.py:324`

### `inventory`（method）— 源码第 500 行
- 职责: 可点实例清单（由 scripts/ui_inventory.py 生成）：每条都带控件 id、状态机与点后去向。
- 位置: `ai_new/modules/agent_common/demand_engine/private/_engine.py:500`

### `chrome`（method）— 源码第 504 行
- 职责: 登录页要的那点字：品牌 + 登录文案。
- 位置: `ai_new/modules/agent_common/demand_engine/private/_engine.py:504`

### `set_enabled`（method）— 源码第 513 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/demand_engine/private/_engine.py:513`

### `_span`（method）— 源码第 525 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/demand_engine/private/_engine.py:525`

### `_span_close`（method）— 源码第 533 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/demand_engine/private/_engine.py:533`

### `run_callable`（method）— 源码第 543 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/demand_engine/private/_engine.py:543`

### `arun_callable`（method）— 源码第 555 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/demand_engine/private/_engine.py:555`

### `dispatch`（method）— 源码第 567 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/demand_engine/private/_engine.py:567`

### `adispatch`（method）— 源码第 579 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/demand_engine/private/_engine.py:579`

### `_run_callable`（method）— 源码第 591 行
- 职责: 按名跑一段"编排需求"（不挂在点上），返回最后一次调用的结果。
- 位置: `ai_new/modules/agent_common/demand_engine/private/_engine.py:591`

### `_event_digest`（method）— 源码第 628 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/demand_engine/private/_engine.py:628`

### `_claim`（method）— 源码第 636 行
- 职责: 拿执行权。台账不可用时宁可执行一次，也不丢活（fail-open 但留证据）。
- 位置: `ai_new/modules/agent_common/demand_engine/private/_engine.py:636`

### `_settle`（method）— 源码第 647 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/demand_engine/private/_engine.py:647`

### `_dispatch`（method）— 源码第 658 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/demand_engine/private/_engine.py:658`

### `_arun_callable`（method）— 源码第 679 行
- 职责: 异步轨：按名跑一段编排需求（不挂在点上），返回最后一次调用的结果。
- 位置: `ai_new/modules/agent_common/demand_engine/private/_engine.py:679`

### `_adispatch`（method）— 源码第 713 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/demand_engine/private/_engine.py:713`

### `_as_hooks`（function）— 源码第 747 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/demand_engine/private/_engine.py:747`

### `_md`（function）— 源码第 756 行
- 职责: 本模块自己的数据目录：数据跟着模块走，不是全系统一个筐。
- 位置: `ai_new/modules/agent_common/demand_engine/private/_engine.py:756`
