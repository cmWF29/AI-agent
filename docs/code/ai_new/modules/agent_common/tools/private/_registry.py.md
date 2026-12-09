---
source: ai_new/modules/agent_common/tools/private/_registry.py
hash: d92e8d9918dd32dabc4466e6079163016fd401ac821fbdcc9c57e91839cdb043
symbols:
- __init__
- register_demand
- register
- has
- list_tools
- tools_for
- pick
- _tpl
- execute
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:22'
---

# _registry.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_common-tools.md 尚未写，按 docs/design/README.md 模板补）

## 概览

工具注册表与输出策略。

## 符号

### `__init__`（method）— 源码第 8 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/tools/private/_registry.py:8`

### `register_demand`（method）— 源码第 12 行
- 职责: 工具就是一个需求 id：执行=跑那条需求，工具本身不再持有实现。
- 位置: `ai_new/modules/agent_common/tools/private/_registry.py:12`

### `register`（method）— 源码第 17 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/tools/private/_registry.py:17`

### `has`（method）— 源码第 27 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/tools/private/_registry.py:27`

### `list_tools`（method）— 源码第 30 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/tools/private/_registry.py:30`

### `tools_for`（method）— 源码第 39 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/tools/private/_registry.py:39`

### `pick`（method）— 源码第 43 行
- 职责: 工具名单全量放行：岗位名单/会话类型都不裁剪，项目禁用由路由层收口。
- 位置: `ai_new/modules/agent_common/tools/private/_registry.py:43`

### `_tpl`（method）— 源码第 49 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/tools/private/_registry.py:49`

### `execute`（method）— 源码第 54 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/tools/private/_registry.py:54`
