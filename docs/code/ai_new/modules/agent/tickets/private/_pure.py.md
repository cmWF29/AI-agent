---
source: ai_new/modules/agent/tickets/private/_pure.py
hash: 7fb625536fc0009750b0e19f5901d89705a7b58388b3235f5f3b1aca08e20a5d
symbols:
- ghost_alert_line
- _glob_one
- _glob
- _glob_path
- newid
- next_n
- build
- guard_open
- guard_create
- _bad
- _tpl_text
- _opt_text
- validate_create
- validate_split
- validate_text
- validate_project
- _slim_msg
- _slim_thread
- archive_transcript
- _state_brief
- _todo_brief
- _wire_brief
- _stamp
- threadp
- thread
- view
- present
- screen
- roles
- touch
- note
- bindrole
- bindpm
- bindchild
- collect_session_ids
- closefin
- freezemark
- freezep
- unfreezemark
- unfreezep
- review_mark
- branch
- pick
- task_receipt
- resolve_target
- _rel_to_ticket
- files_filter
- paths
- err
- msg
- stale
- record_path
- usage_mark
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:20'
---

# _pure.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：docs/design/agent-tickets.md

## 概览

工单纯函数：记录成形、状态迁移、角色/子单挂接、消息模板填充。不读盘、不取时间。

## 符号

### `ghost_alert_line`（function）— 源码第 4 行
- 职责: 幂等台账自愈的审计行：不借 json 模块（tickets 不持有序列化实现），字段固定有序。
- 位置: `ai_new/modules/agent/tickets/private/_pure.py:4`

### `_glob_one`（function）— 源码第 12 行
- 职责: `*` `?` 通配，纯字符比较，不借标准库。
- 位置: `ai_new/modules/agent/tickets/private/_pure.py:12`

### `_glob`（function）— 源码第 29 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/tickets/private/_pure.py:29`

### `_glob_path`（function）— 源码第 35 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/tickets/private/_pure.py:35`

### `newid`（function）— 源码第 49 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/tickets/private/_pure.py:49`

### `next_n`（function）— 源码第 53 行
- 职责: 当日已有序号最大值 + 1。工单号全局唯一，不能按项目各自计数。
- 位置: `ai_new/modules/agent/tickets/private/_pure.py:53`

### `build`（function）— 源码第 70 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/tickets/private/_pure.py:70`

### `guard_open`（function）— 源码第 88 行
- 职责: 工单是活体才允许写：已结单只读。
- 位置: `ai_new/modules/agent/tickets/private/_pure.py:88`

### `guard_create`（function）— 源码第 101 行
- 职责: 建单前置：归档项目不收新单；PM 被禁用就不能建单（工单默认要拉起 PM）。
- 位置: `ai_new/modules/agent/tickets/private/_pure.py:101`

### `_bad`（function）— 源码第 113 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/tickets/private/_pure.py:113`

### `_tpl_text`（function）— 源码第 117 行
- 职责: 错误文案从 messages.yaml 取；纯层不内置中文，避免业务文案漏进私有层。
- 位置: `ai_new/modules/agent/tickets/private/_pure.py:117`

### `_opt_text`（function）— 源码第 129 行
- 职责: 可选文本字段：缺省/None 合法；存在就必须是字符串且不超长。
- 位置: `ai_new/modules/agent/tickets/private/_pure.py:129`

### `validate_create`（function）— 源码第 143 行
- 职责: 建单入参类型/长度守卫：HTTP/YAML 里列表、对象、超长正文不能进工单档案。
- 位置: `ai_new/modules/agent/tickets/private/_pure.py:143`

### `validate_split`（function）— 源码第 171 行
- 职责: 拆单入参：children 必须是对象列表；上限必须是整数，字符串比较会 TypeError。
- 位置: `ai_new/modules/agent/tickets/private/_pure.py:171`

### `validate_text`（function）— 源码第 193 行
- 职责: 消息/备注正文：必须是字符串；空串由调用方按业务语义拒绝。
- 位置: `ai_new/modules/agent/tickets/private/_pure.py:193`

### `validate_project`（function）— 源码第 203 行
- 职责: 工单必须绑定项目：纯空值守卫，项目是否存在由需求层读盘判断。
- 位置: `ai_new/modules/agent/tickets/private/_pure.py:203`

### `_slim_msg`（function）— 源码第 219 行
- 职责: 留档消息：去掉 system 人设大段，只保留往来对话与工具调用痕迹。
- 位置: `ai_new/modules/agent/tickets/private/_pure.py:219`

### `_slim_thread`（function）— 源码第 231 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/tickets/private/_pure.py:231`

### `archive_transcript`（function）— 源码第 240 行
- 职责: 结单留档：把 PM/角色会话往来对话固化进工单记录，随后会话文件可被回收。
- 位置: `ai_new/modules/agent/tickets/private/_pure.py:240`

### `_state_brief`（function）— 源码第 259 行
- 职责: 会话状态机快照：只带可视化要的字段（阶段链与活跃集合），不带工具清单等重字段。
- 位置: `ai_new/modules/agent/tickets/private/_pure.py:259`

### `_todo_brief`（function）— 源码第 285 行
- 职责: 会话待办摘要：模型自排计划的条数与进行项，视图一行看得到，不摊整表。
- 位置: `ai_new/modules/agent/tickets/private/_pure.py:285`

### `_wire_brief`（function）— 源码第 294 行
- 职责: 网络报文只留"这一轮真发过什么"的壳：请求体与响应原文是几 KB 的重字段，
- 位置: `ai_new/modules/agent/tickets/private/_pure.py:294`

### `_stamp`（function）— 源码第 310 行
- 职责: 给合并进群聊的消息打发言者与时间：缺 at 的历史消息贴着相邻真实时间补齐。
- 位置: `ai_new/modules/agent/tickets/private/_pure.py:310`

### `threadp`（function）— 源码第 358 行
- 职责: 工单群聊线程视图：工单档案 + PM/角色会话合并消息流 + 成员与角色实例清单。
- 位置: `ai_new/modules/agent/tickets/private/_pure.py:358`

### `thread`（function）— 源码第 462 行
- 职责: 线程定型：工单档案缺失返 not_found，否则交 threadp 拼视图。分支在模块内部。
- 位置: `ai_new/modules/agent/tickets/private/_pure.py:462`

### `view`（function）— 源码第 473 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/tickets/private/_pure.py:473`

### `present`（function）— 源码第 483 行
- 职责: 读档后定型：缺档案返 not_found，否则返视图。分支在模块内部。
- 位置: `ai_new/modules/agent/tickets/private/_pure.py:483`

### `screen`（function）— 源码第 494 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/tickets/private/_pure.py:494`

### `roles`（function）— 源码第 511 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/tickets/private/_pure.py:511`

### `touch`（function）— 源码第 515 行
- 职责: 会话活动后刷新工单 updated：不改状态、不记 history，只更新最后活动时间。
- 位置: `ai_new/modules/agent/tickets/private/_pure.py:515`

### `note`（function）— 源码第 522 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/tickets/private/_pure.py:522`

### `bindrole`（function）— 源码第 533 行
- 职责: 挂角色线：同一会话只留一条记录，重复派活只更新任务书，不并出第二条同岗线。
- 位置: `ai_new/modules/agent/tickets/private/_pure.py:533`

### `bindpm`（function）— 源码第 574 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/tickets/private/_pure.py:574`

### `bindchild`（function）— 源码第 587 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/tickets/private/_pure.py:587`

### `collect_session_ids`（function）— 源码第 599 行
- 职责: 结单回收名单：工单登记的 PM/角色会话 ∪ 会话目录里挂在本工单上的全部记录。
- 位置: `ai_new/modules/agent/tickets/private/_pure.py:599`

### `closefin`（function）— 源码第 624 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/tickets/private/_pure.py:624`

### `freezemark`（function）— 源码第 645 行
- 职责: 只算工单档的冻结位：锁内重算用，不碰会话。
- 位置: `ai_new/modules/agent/tickets/private/_pure.py:645`

### `freezep`（function）— 源码第 662 行
- 职责: 冻结：工单打 frozen 位 + 未完成会话打 manual_freeze 锁，全部停自动驱动。
- 位置: `ai_new/modules/agent/tickets/private/_pure.py:662`

### `unfreezemark`（function）— 源码第 685 行
- 职责: 只算工单档的解冻位：清 frozen 位并写一条历程，锁内重算用。
- 位置: `ai_new/modules/agent/tickets/private/_pure.py:685`

### `unfreezep`（function）— 源码第 697 行
- 职责: 解冻：清 frozen 位 + 清 manual_freeze 锁并放行，解冻即自动续跑。
- 位置: `ai_new/modules/agent/tickets/private/_pure.py:697`

### `review_mark`（function）— 源码第 716 行
- 职责: 收尾评审落历程：repush 回催缺口 / pass 达标 / exhausted 卡点；waiting 不落事件。
- 位置: `ai_new/modules/agent/tickets/private/_pure.py:716`

### `branch`（function）— 源码第 755 行
- 职责: 子单是否都结了：给需求当守卫。
- 位置: `ai_new/modules/agent/tickets/private/_pure.py:755`

### `pick`（function）— 源码第 761 行
- 职责: 按角色名/显示名/会话 id 找目标会话。
- 位置: `ai_new/modules/agent/tickets/private/_pure.py:761`

### `task_receipt`（function）— 源码第 769 行
- 职责: 派活回执：只回结论形状，不背整档会话/工单（T-20261207-0002 遗留）。
- 位置: `ai_new/modules/agent/tickets/private/_pure.py:769`

### `resolve_target`（function）— 源码第 788 行
- 职责: 归一消息目标：pm 走工单主会话，其余交 pick 找角色会话。分支在模块内部。
- 位置: `ai_new/modules/agent/tickets/private/_pure.py:788`

### `_rel_to_ticket`（function）— 源码第 796 行
- 职责: 交付件清单基准归到工单目录：artifacts 落的是 projects/<p>/tickets/<t>/<rel>，
- 位置: `ai_new/modules/agent/tickets/private/_pure.py:796`

### `files_filter`（function）— 源码第 808 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/tickets/private/_pure.py:808`

### `paths`（function）— 源码第 821 行
- 职责: 交付件条目清单 → 路径清单 + 字节账本，交流程校验；大小取清单的客观值。
- 位置: `ai_new/modules/agent/tickets/private/_pure.py:821`

### `err`（function）— 源码第 834 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/tickets/private/_pure.py:834`

### `msg`（function）— 源码第 839 行
- 职责: 消息模板：模板文本与变量都由需求取来，这里只做填充。
- 位置: `ai_new/modules/agent/tickets/private/_pure.py:839`

### `stale`（function）— 源码第 848 行
- 职责: 超过阈值没动、且还开着 —— 判定是纯比较，时间由 clock 给。
- 位置: `ai_new/modules/agent/tickets/private/_pure.py:848`

### `record_path`（function）— 源码第 858 行
- 职责: 工单记录落盘相对路径：模板由需求层配置表给出，纯函数只填参。
- 位置: `ai_new/modules/agent/tickets/private/_pure.py:858`

### `usage_mark`（function）— 源码第 879 行
- 职责: 工单用量账本：按岗位会话归账，聚合总量、缓存命中率与成本估算。
- 位置: `ai_new/modules/agent/tickets/private/_pure.py:879`
