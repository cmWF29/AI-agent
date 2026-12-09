---
source: ai_new/modules/agent_common/ops/private/_pure.py
hash: c8891167b2a9ffe6df67d6044b4a023a88d679d4b6a19aac3d02911e81cf9f74
symbols:
- _source_result
- _brief_items
- _project_overview
- _config_overview
- assemble
- record
- line
- events
- spans_events
- merge_events
- tail
- export_path
- log_line
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:22'
---

# _pure.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_common-ops.md 尚未写，按 docs/design/README.md 模板补）

## 概览

运维纯函数：总览拼装、记录成形、日志行解析成事件。取数不在这里。

## 符号

### `_source_result`（function）— 源码第 17 行
- 职责: 需求回包信封 {ok, demand, result, calls}：概览只取 result 层。
- 位置: `ai_new/modules/agent_common/ops/private/_pure.py:17`

### `_brief_items`（function）— 源码第 25 行
- 职责: 列表项白名单投影：只留概览需要的标量字段，原文/消息/角色细节不下发首屏。
- 位置: `ai_new/modules/agent_common/ops/private/_pure.py:25`

### `_project_overview`（function）— 源码第 34 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/ops/private/_pure.py:34`

### `_config_overview`（function）— 源码第 41 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/ops/private/_pure.py:41`

### `assemble`（function）— 源码第 52 行
- 职责: 首屏总览：按白名单投影各源；完整数据留在各自按需清单接口，不靠删数据瘦身。
- 位置: `ai_new/modules/agent_common/ops/private/_pure.py:52`

### `record`（function）— 源码第 82 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/ops/private/_pure.py:82`

### `line`（function）— 源码第 93 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/ops/private/_pure.py:93`

### `events`（function）— 源码第 97 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/ops/private/_pure.py:97`

### `spans_events`（function）— 源码第 108 行
- 职责: trace span 流 → 运行记录行：时间/级别/事件/详情。name 去掉 demand: 前缀再展示。
- 位置: `ai_new/modules/agent_common/ops/private/_pure.py:108`

### `merge_events`（function）— 源码第 127 行
- 职责: 两路运行记录并一路：span 流水（新→旧）在前，系统日志文件（旧→新倒成新→旧）随后。
- 位置: `ai_new/modules/agent_common/ops/private/_pure.py:127`

### `tail`（function）— 源码第 133 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/ops/private/_pure.py:133`

### `export_path`（function）— 源码第 139 行
- 职责: 导出归档相对路径：exports/<name>，命名归属运维模块。
- 位置: `ai_new/modules/agent_common/ops/private/_pure.py:139`

### `log_line`（function）— 源码第 144 行
- 职责: 日志行：末尾补换行，文本拼装下沉模块，需求层不拼字符串。
- 位置: `ai_new/modules/agent_common/ops/private/_pure.py:144`
