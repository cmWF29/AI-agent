---
source: ai_new/modules/agent_common/tools/private/_pure.py
hash: 5543d7aea9cc62ca6cf722ef95a2e96e7600bb2b9b1a1d48d47c864517729b44
symbols:
- merge
- pickp
- scope
- _missing_for
- probe
- _dep_label
- _deps_text
- _missing_text
- install_plan
- _group_deps
- deps_report
- external_pending
- listing
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:22'
---

# _pure.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_common-tools.md 尚未写，按 docs/design/README.md 模板补）

## 概览

工具库纯函数：记录合并、依赖就绪判定、清单成形。不读盘、不探测、不执行。

## 符号

### `merge`（function）— 源码第 13 行
- 职责: 内置注册表清单 ∪ 外部登记记录（data/tools.yaml）；内置优先，外部不覆盖同名。
- 位置: `ai_new/modules/agent_common/tools/private/_pure.py:13`

### `pickp`（function）— 源码第 36 行
- 职责: 运行名单全量放行：不按名单、不按会话类型裁剪，只按显式禁用收口。
- 位置: `ai_new/modules/agent_common/tools/private/_pure.py:36`

### `scope`（function）— 源码第 51 行
- 职责: 按来源裁剪清单：builtin=代码内置工具库，external=外部登记/拆解来的工具，all=全量。
- 位置: `ai_new/modules/agent_common/tools/private/_pure.py:51`

### `_missing_for`（function）— 源码第 64 行
- 职责: 按依赖分类对照快照，列出缺项；resources 不在在线探测范围，只登记不判。
- 位置: `ai_new/modules/agent_common/tools/private/_pure.py:64`

### `probe`（function）— 源码第 86 行
- 职责: 单条工具依赖 → 就绪状态；缺什么记清楚，不在这里装东西。
- 位置: `ai_new/modules/agent_common/tools/private/_pure.py:86`

### `_dep_label`（function）— 源码第 93 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/tools/private/_pure.py:93`

### `_deps_text`（function）— 源码第 97 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/tools/private/_pure.py:97`

### `_missing_text`（function）— 源码第 107 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/tools/private/_pure.py:107`

### `install_plan`（function）— 源码第 114 行
- 职责: 合并后工具清单 + 在位快照 → 安装计划：pip 包可自动装，cli/env/config 需人工处理。
- 位置: `ai_new/modules/agent_common/tools/private/_pure.py:114`

### `_group_deps`（function）— 源码第 138 行
- 职责: 遍历工具依赖，按类别聚合成在位 / 缺失两组；缺失项带归属工具。resources 只登记不判。
- 位置: `ai_new/modules/agent_common/tools/private/_pure.py:138`

### `deps_report`（function）— 源码第 177 行
- 职责: 依赖盘点：合并清单 + 在位快照 → 分类在位/缺失、工具就绪统计与安装计划。
- 位置: `ai_new/modules/agent_common/tools/private/_pure.py:177`

### `external_pending`（function）— 源码第 202 行
- 职责: 外部工具执行占位：后端未接入前回显登记与依赖提示；不碰主机、不执行。
- 位置: `ai_new/modules/agent_common/tools/private/_pure.py:202`

### `listing`（function）— 源码第 214 行
- 职责: 合并后工具清单翻成只读清单行：参数、可见类型、依赖、就绪状态都成形为文本。
- 位置: `ai_new/modules/agent_common/tools/private/_pure.py:214`
