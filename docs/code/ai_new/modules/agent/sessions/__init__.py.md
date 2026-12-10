---
source: ai_new/modules/agent/sessions/__init__.py
hash: 4f81072cf4ccc10a672a083eafe4a35c34fee4b021e7318ec2a182e21d324be6
symbols:
- _route_wire_load
- _tool_session_recall
- _session_rel
- _archive_segments
- _route_read
- _route_archive
- _route_archive_read
- _route_archive_search
- start
- setup
- _route_resume
- _route_scan_stuck
- _route_ensure
- _route_talk
- _route_by_ticket
- _route_emit_finished
- _seq_of
- _role_guard
- _route_spawn
- _spawn
- _reuse
- _guard_text
- _as_handler
- _flow_plan_handler
- _msg_tpl
- _cfg_logs
- _cfg_prompt
- _record_path
- _route_wire_stats
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:20'
---

# __init__.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：docs/design/agent-sessions.md

## 概览

会话模块：会话记录的纯计算与拼装。

## 符号

### `_route_wire_load`（function）— 源码第 13 行
- 职责: 按指针回读报文原文；没有指针（旧内联报文）原样返回。
- 位置: `ai_new/modules/agent/sessions/__init__.py:13`

### `_tool_session_recall`（function）— 源码第 34 行
- 职责: 回溯当前会话原始消息：压缩只压缩推理视图，原始流水必须可被模型按关键词检索。
- 位置: `ai_new/modules/agent/sessions/__init__.py:34`

### `_session_rel`（function）— 源码第 83 行
- 职责: 会话记录相对路径：显式 path 优先，否则按 id 用配置模板拼。
- 位置: `ai_new/modules/agent/sessions/__init__.py:83`

### `_archive_segments`（function）— 源码第 94 行
- 职责: 冷存档段清单：路径与条数都在记录 meta 里，读取方不做目录猜测。
- 位置: `ai_new/modules/agent/sessions/__init__.py:94`

### `_route_read`（function）— 源码第 99 行
- 职责: 读会话记录：内联报文正文先换成指针再返回。
- 位置: `ai_new/modules/agent/sessions/__init__.py:99`

### `_route_archive`（function）— 源码第 114 行
- 职责: 收尾切分：最近消息留活跃段，更早的整段交出去写冷存档。
- 位置: `ai_new/modules/agent/sessions/__init__.py:114`

### `_route_archive_read`（function）— 源码第 134 行
- 职责: 冷存档单段回读：按 seq 取一段，最多回 limit 条（默认 200、上限 500）。
- 位置: `ai_new/modules/agent/sessions/__init__.py:134`

### `_route_archive_search`（function）— 源码第 159 行
- 职责: 冷存档检索：从最近一段往前找关键词片段，命中够数即停。
- 位置: `ai_new/modules/agent/sessions/__init__.py:159`

### `start`（function）— 源码第 196 行
- 职责: 上线入口：拉起周期自动恢复巡检（stuck 扫描 + 未完成会话续跑）。
- 位置: `ai_new/modules/agent/sessions/__init__.py:196`

### `setup`（function）— 源码第 222 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/sessions/__init__.py:222`

### `_route_resume`（function）— 源码第 299 行
- 职责: 启动续跑闭环：遍历残留 running 会话 → 纯函数分类 → 成形落盘/派发效果清单。
- 位置: `ai_new/modules/agent/sessions/__init__.py:299`

### `_route_scan_stuck`（function）— 源码第 335 行
- 职责: 自愈扫描闭环：对照运行表活跃任务与停滞阈值，僵死/超阈值的 running 会话复位 idle。
- 位置: `ai_new/modules/agent/sessions/__init__.py:335`

### `_route_ensure`（function）— 源码第 367 行
- 职责: 全局岗位会话幂等入口：同 role + meta.purpose 已有记录就复用，否则走统一 spawn。
- 位置: `ai_new/modules/agent/sessions/__init__.py:367`

### `_route_talk`（function）— 源码第 393 行
- 职责: 配置者对话：人给的文本追加为 human，落盘后立即派发统一会话驱动。
- 位置: `ai_new/modules/agent/sessions/__init__.py:393`

### `_route_by_ticket`（function）— 源码第 419 行
- 职责: 按工单归集会话视图：有工单档案就只读已知的 PM/角色会话，不再扫全库日志。
- 位置: `ai_new/modules/agent/sessions/__init__.py:419`

### `_route_emit_finished`（function）— 源码第 457 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/sessions/__init__.py:457`

### `_seq_of`（function）— 源码第 471 行
- 职责: 同一 kind 的会话序号：拿已有最大值 + 1，绝不复用已有会话 id。
- 位置: `ai_new/modules/agent/sessions/__init__.py:471`

### `_role_guard`（function）— 源码第 484 行
- 职责: 项目覆盖层禁用岗位就不许再拉这条线：岗位启停必须与派单联动，否则禁用只是展示。
- 位置: `ai_new/modules/agent/sessions/__init__.py:484`

### `_route_spawn`（function）— 源码第 504 行
- 职责: 造会话：幂等键只做互斥闸（同工单同岗同类型在并发时只放一个进去），
- 位置: `ai_new/modules/agent/sessions/__init__.py:504`

### `_spawn`（function）— 源码第 541 行
- 职责: 造会话：人设两路来源（岗位提示词 / 内置提示词文件）在这里选，知识注入由需求给。
- 位置: `ai_new/modules/agent/sessions/__init__.py:541`

### `_reuse`（function）— 源码第 619 行
- 职责: 复用已有会话并派任务：等价 role_task 语义（不新建、不另起记录）。
- 位置: `ai_new/modules/agent/sessions/__init__.py:619`

### `_guard_text`（function）— 源码第 664 行
- 职责: 入参形状校验：字符串位塞了对象/列表，就地拒，不让 TypeError 逸出到调用方。
- 位置: `ai_new/modules/agent/sessions/__init__.py:664`

### `_as_handler`（function）— 源码第 685 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/sessions/__init__.py:685`

### `_flow_plan_handler`（function）— 源码第 697 行
- 职责: flow_plan 注册壳：末条正文指纹经 codec.digest 注入后进纯函数。
- 位置: `ai_new/modules/agent/sessions/__init__.py:697`

### `_msg_tpl`（function）— 源码第 710 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/sessions/__init__.py:710`

### `_cfg_logs`（function）— 源码第 716 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/sessions/__init__.py:716`

### `_cfg_prompt`（function）— 源码第 721 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/sessions/__init__.py:721`

### `_record_path`（function）— 源码第 726 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/sessions/__init__.py:726`

### `_route_wire_stats`（function）— 源码第 731 行
- 职责: 只读诊断：按 session_id 汇总报文健康度（T-20261202-0017 AC1/AC2/AC5）。
- 位置: `ai_new/modules/agent/sessions/__init__.py:731`
