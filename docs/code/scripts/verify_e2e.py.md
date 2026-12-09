---
source: scripts/verify_e2e.py
hash: 165bbee8462ecf609e275916af0b44b08900511631f59f040631e6530713378f
symbols:
- new_page
- open_projects
- card_exists
- wait_card
- click_card_action
- create_project
- rename_project
- archive_project
- delete_project_ui
- open_project
- create_ticket
- send_and_wait
- assert_pm_surface
- submit_clarify_card
- close_ticket
- cleanup
- scenario_project
- scenario_ticket
- scenario_ticket_multi
- scenario_roles_dom
- scenario_archive_guard
- scenario_ticket_rounds
- scenario_timer_ui
- scenario_views
- scenario_business
- open_view
- run_demand
- project_record
- assert_default_root_visible
- click_head_action
- wait_modal
- fill_modal_and_submit
- wait_banner
- skill_item
- skill_button
- wait_skill_status
- send_role_chat
- scenario_business_extra
- _iso_in
- main
generated: gen_docs.py v1
updated_at: '2026-11-24T12:48:33'
---

# verify_e2e.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

浏览器业务 E2E：真页面 → 真后端 → 真浏览器。

## 符号

### `new_page`（function）— 源码第 22 行
- 职责: （无 docstring）
- 位置: `scripts/verify_e2e.py:22`

### `open_projects`（function）— 源码第 31 行
- 职责: （无 docstring）
- 位置: `scripts/verify_e2e.py:31`

### `card_exists`（function）— 源码第 37 行
- 职责: （无 docstring）
- 位置: `scripts/verify_e2e.py:37`

### `wait_card`（function）— 源码第 43 行
- 职责: （无 docstring）
- 位置: `scripts/verify_e2e.py:43`

### `click_card_action`（function）— 源码第 52 行
- 职责: （无 docstring）
- 位置: `scripts/verify_e2e.py:52`

### `create_project`（function）— 源码第 62 行
- 职责: （无 docstring）
- 位置: `scripts/verify_e2e.py:62`

### `rename_project`（function）— 源码第 86 行
- 职责: （无 docstring）
- 位置: `scripts/verify_e2e.py:86`

### `archive_project`（function）— 源码第 110 行
- 职责: （无 docstring）
- 位置: `scripts/verify_e2e.py:110`

### `delete_project_ui`（function）— 源码第 125 行
- 职责: （无 docstring）
- 位置: `scripts/verify_e2e.py:125`

### `open_project`（function）— 源码第 139 行
- 职责: （无 docstring）
- 位置: `scripts/verify_e2e.py:139`

### `create_ticket`（function）— 源码第 156 行
- 职责: （无 docstring）
- 位置: `scripts/verify_e2e.py:156`

### `send_and_wait`（function）— 源码第 191 行
- 职责: （无 docstring）
- 位置: `scripts/verify_e2e.py:191`

### `assert_pm_surface`（function）— 源码第 289 行
- 职责: 工单群聊必须让人一眼看懂 PM 在哪个阶段、下一步做什么，且气泡里没有协议报文。
- 位置: `scripts/verify_e2e.py:289`

### `submit_clarify_card`（function）— 源码第 324 行
- 职责: 注入一张真实结构的问题卡，点选项+填自由文本+点提交，验证答案作为 human 消息落盘。
- 位置: `scripts/verify_e2e.py:324`

### `close_ticket`（function）— 源码第 367 行
- 职责: （无 docstring）
- 位置: `scripts/verify_e2e.py:367`

### `cleanup`（function）— 源码第 439 行
- 职责: （无 docstring）
- 位置: `scripts/verify_e2e.py:439`

### `scenario_project`（function）— 源码第 453 行
- 职责: （无 docstring）
- 位置: `scripts/verify_e2e.py:453`

### `scenario_ticket`（function）— 源码第 470 行
- 职责: （无 docstring）
- 位置: `scripts/verify_e2e.py:470`

### `scenario_ticket_multi`（function）— 源码第 492 行
- 职责: 同一工单连续两轮追问：每轮都要重新回到 idle 并产生新回复。
- 位置: `scripts/verify_e2e.py:492`

### `scenario_roles_dom`（function）— 源码第 515 行
- 职责: 多岗位协作在真实 DOM 里：PM 发一轮 → 派发 developer → 群聊两路各自署名，不串名。
- 位置: `scripts/verify_e2e.py:515`

### `scenario_archive_guard`（function）— 源码第 626 行
- 职责: 归档后的项目：新建工单入口必须不可用，不能靠前端灰按钮后仍能点开弹窗。
- 位置: `scripts/verify_e2e.py:626`

### `scenario_ticket_rounds`（function）— 源码第 657 行
- 职责: 同一工单在真实 DOM 里连发两轮：每轮都要收口、composer 回可用、消息单调增长。
- 位置: `scripts/verify_e2e.py:657`

### `scenario_timer_ui`（function）— 源码第 702 行
- 职责: 定时器页面走真实按钮：改表达式弹窗 → 暂停 → 恢复 → 删除，状态与禁用门槛都要对。
- 位置: `scripts/verify_e2e.py:702`

### `scenario_views`（function）— 源码第 833 行
- 职责: 二十个页面级 E2E：每个视图都要真开、标题与关键区块真渲染、无错误横幅。
- 位置: `scripts/verify_e2e.py:833`

### `scenario_business`（function）— 源码第 963 行
- 职责: 二十个真业务操作：点真实按钮/表单，改后端状态，再按落盘结果断言。
- 位置: `scripts/verify_e2e.py:963`

### `open_view`（function）— 源码第 1322 行
- 职责: 打开一个控制台视图，并等视图头渲染完。
- 位置: `scripts/verify_e2e.py:1322`

### `run_demand`（function）— 源码第 1329 行
- 职责: （无 docstring）
- 位置: `scripts/verify_e2e.py:1329`

### `project_record`（function）— 源码第 1334 行
- 职责: （无 docstring）
- 位置: `scripts/verify_e2e.py:1334`

### `assert_default_root_visible`（function）— 源码第 1343 行
- 职责: 默认根必须在不展开折叠区时就可见；别再靠“点开才看得到”糊过去。
- 位置: `scripts/verify_e2e.py:1343`

### `click_head_action`（function）— 源码第 1362 行
- 职责: 点视图头按钮；按钮可能因上一动作重绘，等到 idle 再精确找。
- 位置: `scripts/verify_e2e.py:1362`

### `wait_modal`（function）— 源码第 1398 行
- 职责: （无 docstring）
- 位置: `scripts/verify_e2e.py:1398`

### `fill_modal_and_submit`（function）— 源码第 1408 行
- 职责: 表单值写进真实控件并触发事件，再点提交；不依赖 Playwright actionability。
- 位置: `scripts/verify_e2e.py:1408`

### `wait_banner`（function）— 源码第 1426 行
- 职责: （无 docstring）
- 位置: `scripts/verify_e2e.py:1426`

### `skill_item`（function）— 源码第 1436 行
- 职责: （无 docstring）
- 位置: `scripts/verify_e2e.py:1436`

### `skill_button`（function）— 源码第 1444 行
- 职责: （无 docstring）
- 位置: `scripts/verify_e2e.py:1444`

### `wait_skill_status`（function）— 源码第 1457 行
- 职责: （无 docstring）
- 位置: `scripts/verify_e2e.py:1457`

### `send_role_chat`（function）— 源码第 1470 行
- 职责: 在全局岗位会话里发一条消息，按后端 messages 断言 human 落流且岗位有回复。
- 位置: `scripts/verify_e2e.py:1470`

### `scenario_business_extra`（function）— 源码第 1515 行
- 职责: 第二批真实业务操作：项目根、技能生命周期、运维导出、云端/节点会话。
- 位置: `scripts/verify_e2e.py:1515`

### `_iso_in`（function）— 源码第 1664 行
- 职责: 相对当前 UTC 的 ISO 时刻：浏览器侧定时器表达式要显式给未来时间。
- 位置: `scripts/verify_e2e.py:1664`

### `main`（function）— 源码第 1671 行
- 职责: （无 docstring）
- 位置: `scripts/verify_e2e.py:1671`
