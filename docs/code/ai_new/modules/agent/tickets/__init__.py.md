---
source: ai_new/modules/agent/tickets/__init__.py
hash: 1fe78a7cd3f09233e71e8dc2a016ceb2b343714761c9cf52228579fa08485882
symbols:
- setup
- _register_tools
- _msg_tpl
- _cfg_paths
- _cfg_logs
- _as_handler
- _lookup_project
- _ticket_path
- _route_record_path
- _project_state
- _err
- _route_send
- _route_note_write
- _ticket_sessions
- _route_freeze
- _route_unfreeze
- _mark_ghost
- _route_create
- _reuse_created
- _create
- _session_snapshot
- _route_close
- _route_append_child
- _route_split
- _route_stall_scan
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:20'
---

# __init__.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：docs/design/agent-tickets.md

## 概览

工单模块：工单记录的纯计算。生命周期编排在 ticket-* 需求里。

## 符号

### `setup`（function）— 源码第 7 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/tickets/__init__.py:7`

### `_register_tools`（function）— 源码第 57 行
- 职责: 编排工具就是需求桥接：PM 握分单/派角色/结单，角色只读文档与记备注。
- 位置: `ai_new/modules/agent/tickets/__init__.py:57`

### `_msg_tpl`（function）— 源码第 97 行
- 职责: 消息模板表：工单模块自己的 data，读不到就退化成空。
- 位置: `ai_new/modules/agent/tickets/__init__.py:97`

### `_cfg_paths`（function）— 源码第 104 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/tickets/__init__.py:104`

### `_cfg_logs`（function）— 源码第 109 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/tickets/__init__.py:109`

### `_as_handler`（function）— 源码第 114 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/tickets/__init__.py:114`

### `_lookup_project`（function）— 源码第 126 行
- 职责: 按目录反查工单归属：唯一命中才算，多个项目下同时存在就拒绝猜。
- 位置: `ai_new/modules/agent/tickets/__init__.py:126`

### `_ticket_path`（function）— 源码第 143 行
- 职责: 工单文件路径：项目目录下的 tickets/<id>/ticket.yaml。
- 位置: `ai_new/modules/agent/tickets/__init__.py:143`

### `_route_record_path`（function）— 源码第 158 行
- 职责: 需求层取路径：给了项目就用，没给就按目录反查（反查不到的路径必然读不到东西）。
- 位置: `ai_new/modules/agent/tickets/__init__.py:158`

### `_project_state`（function）— 源码第 171 行
- 职责: 项目档案里的两件事实：是否归档、哪些岗位被项目禁用。
- 位置: `ai_new/modules/agent/tickets/__init__.py:171`

### `_err`（function）— 源码第 191 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/tickets/__init__.py:191`

### `_route_send`（function）— 源码第 196 行
- 职责: 发消息闭环：工单守卫（结单只读）→ 项目守卫（归档只读）→ 解析目标 → 追加 → 派发。
- 位置: `ai_new/modules/agent/tickets/__init__.py:196`

### `_route_note_write`（function）— 源码第 234 行
- 职责: 追加备注：同一套守卫，追加后立即落盘并回视图。
- 位置: `ai_new/modules/agent/tickets/__init__.py:234`

### `_ticket_sessions`（function）— 源码第 272 行
- 职责: 冻结/解冻要动的会话：工单登记的 PM/角色会话 ∪ 挂在本工单上的记录，带文件路径。
- 位置: `ai_new/modules/agent/tickets/__init__.py:272`

### `_route_freeze`（function）— 源码第 289 行
- 职责: 冻结工单：守卫 → frozen 位 + 会话 manual_freeze 锁 → 停在途 → 落盘清单。
- 位置: `ai_new/modules/agent/tickets/__init__.py:289`

### `_route_unfreeze`（function）— 源码第 329 行
- 职责: 解冻工单：清 frozen 位 + 清 manual_freeze 锁 → 放行会话立即自动续跑。
- 位置: `ai_new/modules/agent/tickets/__init__.py:329`

### `_mark_ghost`（function）— 源码第 366 行
- 职责: 台账 done 但实体不在：标 broken + 落一条运维告警，让下次 claim 重新占用。
- 位置: `ai_new/modules/agent/tickets/__init__.py:366`

### `_route_create`（function）— 源码第 383 行
- 职责: 建单：幂等键 = 项目 + 标题 + 目标。重放直接回原单，不建第二张。
- 位置: `ai_new/modules/agent/tickets/__init__.py:383`

### `_reuse_created`（function）— 源码第 429 行
- 职责: 重放：按票据 id 读回原单并出视图，不再落盘、不再派发。
- 位置: `ai_new/modules/agent/tickets/__init__.py:429`

### `_create`（function）— 源码第 448 行
- 职责: 建单造档：项目守卫、查档、造记录，给出 PM spawn 规格与落盘 effects。
- 位置: `ai_new/modules/agent/tickets/__init__.py:448`

### `_session_snapshot`（function）— 源码第 533 行
- 职责: 读会话留档快照；会话已不在则返 None。消息原文交纯函数裁剪。
- 位置: `ai_new/modules/agent/tickets/__init__.py:533`

### `_route_close`（function）— 源码第 547 行
- 职责: 结单闭环：守子单 → 关闭落盘 → 对话固化进工单 → 回收 PM/角色会话 → 通知父单。
- 位置: `ai_new/modules/agent/tickets/__init__.py:547`

### `_route_append_child`（function）— 源码第 642 行
- 职责: 挂子单：给原子更新 effect，不拿旧快照回写整档。
- 位置: `ai_new/modules/agent/tickets/__init__.py:642`

### `_route_split`（function）— 源码第 660 行
- 职责: 拆单规划：只做上限守卫与子单清单，建单/挂链由 ticket-split 需求显式遍历。
- 位置: `ai_new/modules/agent/tickets/__init__.py:660`

### `_route_stall_scan`（function）— 源码第 696 行
- 职责: 停滞扫描闭环：开关/阈值/上限/是否开单由需求层从配置传入；遍历判定归本能力。
- 位置: `ai_new/modules/agent/tickets/__init__.py:696`
