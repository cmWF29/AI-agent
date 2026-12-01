---
source: scripts/verify_e2e.py
hash: 15a006342cd30c3922b450ff0aa44435d7a562acb0838adef7bf4ccd41594b91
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
> 职责/入参出参/副作用/依赖/不变量/关联需求由人工在下方补充；生成器只提取 docstring 与符号。

## 概览

浏览器业务 E2E：真页面 → 真后端 → 真浏览器。

## 符号

### `new_page`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `open_projects`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `card_exists`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `wait_card`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `click_card_action`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `create_project`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `rename_project`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `archive_project`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `delete_project_ui`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `open_project`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `create_ticket`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `send_and_wait`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `assert_pm_surface`（function）
- 职责: 工单群聊必须让人一眼看懂 PM 在哪个阶段、下一步做什么，且气泡里没有协议报文。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `submit_clarify_card`（function）
- 职责: 注入一张真实结构的问题卡，点选项+填自由文本+点提交，验证答案作为 human 消息落盘。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `close_ticket`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `cleanup`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `scenario_project`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `scenario_ticket`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `scenario_ticket_multi`（function）
- 职责: 同一工单连续两轮追问：每轮都要重新回到 idle 并产生新回复。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `scenario_roles_dom`（function）
- 职责: 多岗位协作在真实 DOM 里：PM 发一轮 → 派发 developer → 群聊两路各自署名，不串名。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `scenario_archive_guard`（function）
- 职责: 归档后的项目：新建工单入口必须不可用，不能靠前端灰按钮后仍能点开弹窗。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `scenario_ticket_rounds`（function）
- 职责: 同一工单在真实 DOM 里连发两轮：每轮都要收口、composer 回可用、消息单调增长。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `scenario_timer_ui`（function）
- 职责: 定时器页面走真实按钮：改表达式弹窗 → 暂停 → 恢复 → 删除，状态与禁用门槛都要对。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `scenario_views`（function）
- 职责: 二十个页面级 E2E：每个视图都要真开、标题与关键区块真渲染、无错误横幅。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `scenario_business`（function）
- 职责: 二十个真业务操作：点真实按钮/表单，改后端状态，再按落盘结果断言。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `open_view`（function）
- 职责: 打开一个控制台视图，并等视图头渲染完。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `run_demand`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `project_record`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `assert_default_root_visible`（function）
- 职责: 默认目录标识在「工作区路径」折叠区里；先展开再读，别拿收起态 DOM 判空。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `click_head_action`（function）
- 职责: 点视图头按钮；按钮可能因上一动作重绘，等到 idle 再精确找。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `wait_modal`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `fill_modal_and_submit`（function）
- 职责: 表单值写进真实控件并触发事件，再点提交；不依赖 Playwright actionability。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `wait_banner`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `skill_item`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `skill_button`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `wait_skill_status`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `send_role_chat`（function）
- 职责: 在全局岗位会话里发一条消息，按后端 messages 断言 human 落流且岗位有回复。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `scenario_business_extra`（function）
- 职责: 第二批真实业务操作：项目根、技能生命周期、运维导出、云端/节点会话。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_iso_in`（function）
- 职责: 相对当前 UTC 的 ISO 时刻：浏览器侧定时器表达式要显式给未来时间。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `main`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充
