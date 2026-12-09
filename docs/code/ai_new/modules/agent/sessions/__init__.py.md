---
source: ai_new/modules/agent/sessions/__init__.py
hash: f8564293f91f931ed2ec0634b46f53bfa3396aa4bca97a5a5d00fcd3cd75c7bc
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
> 职责/入参出参/副作用/依赖/不变量/关联需求由人工在下方补充；生成器只提取 docstring 与符号。

## 概览

会话模块：会话记录的纯计算与拼装。

## 符号

### `_route_wire_load`（function）
- 职责: 按指针回读报文原文；没有指针（旧内联报文）原样返回。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_tool_session_recall`（function）
- 职责: 回溯当前会话原始消息：压缩只压缩推理视图，原始流水必须可被模型按关键词检索。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_session_rel`（function）
- 职责: 会话记录相对路径：显式 path 优先，否则按 id 用配置模板拼。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_archive_segments`（function）
- 职责: 冷存档段清单：路径与条数都在记录 meta 里，读取方不做目录猜测。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_route_read`（function）
- 职责: 读会话记录：内联报文正文先换成指针再返回。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_route_archive`（function）
- 职责: 收尾切分：最近消息留活跃段，更早的整段交出去写冷存档。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_route_archive_read`（function）
- 职责: 冷存档单段回读：按 seq 取一段，最多回 limit 条（默认 200、上限 500）。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_route_archive_search`（function）
- 职责: 冷存档检索：从最近一段往前找关键词片段，命中够数即停。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `start`（function）
- 职责: 上线入口：拉起周期自动恢复巡检（stuck 扫描 + 未完成会话续跑）。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `setup`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_route_resume`（function）
- 职责: 启动续跑闭环：遍历残留 running 会话 → 纯函数分类 → 成形落盘/派发效果清单。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_route_scan_stuck`（function）
- 职责: 自愈扫描闭环：对照运行表活跃任务与停滞阈值，僵死/超阈值的 running 会话复位 idle。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_route_ensure`（function）
- 职责: 全局岗位会话幂等入口：同 role + meta.purpose 已有记录就复用，否则走统一 spawn。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_route_talk`（function）
- 职责: 配置者对话：人给的文本追加为 human，落盘后立即派发统一会话驱动。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_route_by_ticket`（function）
- 职责: 按工单归集会话视图：有工单档案就只读已知的 PM/角色会话，不再扫全库日志。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_route_emit_finished`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_seq_of`（function）
- 职责: 同一 kind 的会话序号：拿已有最大值 + 1，绝不复用已有会话 id。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_role_guard`（function）
- 职责: 项目覆盖层禁用岗位就不许再拉这条线：岗位启停必须与派单联动，否则禁用只是展示。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_route_spawn`（function）
- 职责: 造会话：幂等键只做互斥闸（同工单同岗同类型在并发时只放一个进去），
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_spawn`（function）
- 职责: 造会话：人设两路来源（岗位提示词 / 内置提示词文件）在这里选，知识注入由需求给。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_reuse`（function）
- 职责: 复用已有会话并派任务：等价 role_task 语义（不新建、不另起记录）。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_as_handler`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_flow_plan_handler`（function）
- 职责: flow_plan 注册壳：末条正文指纹经 codec.digest 注入后进纯函数。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_msg_tpl`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_cfg_logs`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_cfg_prompt`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_record_path`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_route_wire_stats`（function）
- 职责: 只读诊断：按 session_id 汇总报文健康度（T-20261202-0017 AC1/AC2/AC5）。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充
