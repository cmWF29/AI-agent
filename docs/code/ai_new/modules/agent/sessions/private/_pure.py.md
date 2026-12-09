---
source: ai_new/modules/agent/sessions/private/_pure.py
hash: 2b575309fefc63028f8814e95e78109ad61d0cfff8346cd2d48cfc2adbf30247
symbols:
- _seed
- refresh_constraint_message
- refresh_stage_message
- inject_assigned_message
- build
- _machine_brief
- view
- present
- screen
- gone
- machine_applyp
- missing
- members
- record_path
- wire_at
- role_name
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:20'
---

# _pure.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：docs/design/agent-sessions.md

## 概览

会话纯函数：造记录、拼系统消息、露出字段、裁剪上下文。不读盘、不取时间。

## 符号

### `_seed`（function）— 源码第 5 行
- 职责: 会话开局消息：system 人设在前；流程约束独立成结构化消息；原始需求作为首条 user 在后。
- 位置: `ai_new/modules/agent/sessions/private/_pure.py:5`

### `refresh_constraint_message`（function）— 源码第 22 行
- 职责: 用最新流程约束块替换独立的 flow-context 消息；人设 system 与其余消息保留不动。
- 位置: `ai_new/modules/agent/sessions/private/_pure.py:22`

### `refresh_stage_message`（function）— 源码第 39 行
- 职责: 用最新阶段段替换首条 system 里的旧阶段段；其余人设/红线原文保留。
- 位置: `ai_new/modules/agent/sessions/private/_pure.py:39`

### `inject_assigned_message`（function）— 源码第 61 行
- 职责: 把工单已分派角色清单并入首条 system；已有同标题段先剥离再重写，避免重复注入。
- 位置: `ai_new/modules/agent/sessions/private/_pure.py:61`

### `build`（function）— 源码第 90 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/sessions/private/_pure.py:90`

### `_machine_brief`（function）— 源码第 115 行
- 职责: 流程状态机快照：阶段链与活跃集合，形状与 tickets 的 machine 一致，不带重字段。
- 位置: `ai_new/modules/agent/sessions/private/_pure.py:115`

### `view`（function）— 源码第 133 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/sessions/private/_pure.py:133`

### `present`（function）— 源码第 148 行
- 职责: 读档后定型：缺记录返 not_found，否则返视图。分支在模块内部。
- 位置: `ai_new/modules/agent/sessions/private/_pure.py:148`

### `screen`（function）— 源码第 156 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/sessions/private/_pure.py:156`

### `gone`（function）— 源码第 168 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/sessions/private/_pure.py:168`

### `machine_applyp`（function）— 源码第 175 行
- 职责: 把并入后的状态机契约写回会话快照；活跃态不在新契约内则回收，空则回退初始。纯数据成形。
- 位置: `ai_new/modules/agent/sessions/private/_pure.py:175`

### `missing`（function）— 源码第 191 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/sessions/private/_pure.py:191`

### `members`（function）— 源码第 198 行
- 职责: 群聊成员：真人 + 本会话岗位；称呼来自词表与本岗位 cn。
- 位置: `ai_new/modules/agent/sessions/private/_pure.py:198`

### `record_path`（function）— 源码第 208 行
- 职责: 会话记录落盘相对路径：模板由需求层配置表给出，纯函数只填参。
- 位置: `ai_new/modules/agent/sessions/private/_pure.py:208`

### `wire_at`（function）— 源码第 216 行
- 职责: 按会话与消息序位取那一条的真实网络报文原文（请求体/响应原文）。
- 位置: `ai_new/modules/agent/sessions/private/_pure.py:216`

### `role_name`（function）— 源码第 241 行
- 职责: 角色会话名：岗位标识 - 工单 id，纯拼装。
- 位置: `ai_new/modules/agent/sessions/private/_pure.py:241`
