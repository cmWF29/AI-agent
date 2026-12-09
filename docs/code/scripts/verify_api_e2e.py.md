---
source: scripts/verify_api_e2e.py
hash: 9d26332a4ea9bcaddd0f86260b253087dad43354443cd59a1338263890878d3b
symbols:
- req
- must
- error_code
- workspace
- _fail_text
- outcome
- must_fail
- project
- delete_project
- create_ticket
- close_ticket
- wait_reply
- session_get
- scenario_project_rename
- scenario_knowledge
- scenario_timer
- scenario_nodes
- scenario_parallel
- scenario_ticket_note
- scenario_knowledge_search
- scenario_role_session
- scenario_cloud_profile
- scenario_boundary
- scenario_project_create_list
- config_value
- scenario_ticket_split_guard
- scenario_ticket_close_cascade
- scenario_knowledge_version_guard
- scenario_auth_reject
- scenario_knowledge_append_scope
- scenario_project_conflict
- scenario_timer_guards
- scenario_session_guards
- scenario_ticket_send_guards
- _page_auth
- _assistant_msgs
- _session_text
- _wait_idle_session
- scenario_roles_chain
- scenario_timer_fire
- _http_conn
- scenario_http_boundary
- scenario_artifact_flow
- scenario_project_permissions
- scenario_library_read
- _split_base
- _ticket_row
- _ticket_msgs
- _wait_ticket_ready
- _send_round
- scenario_agent_bench
- main
generated: gen_docs.py v1
updated_at: '2026-11-25T12:16:01'
---

# verify_api_e2e.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

HTTP 黑盒业务 E2E：真服务、真 RPC、真并发，不走进程内装配。

## 符号

### `req`（function）— 源码第 49 行
- 职责: （无 docstring）
- 位置: `scripts/verify_api_e2e.py:49`

### `must`（function）— 源码第 68 行
- 职责: （无 docstring）
- 位置: `scripts/verify_api_e2e.py:68`

### `error_code`（function）— 源码第 73 行
- 职责: 业务失败可能嵌两层 result：顶层失败 → 内层 result 才带 code。
- 位置: `scripts/verify_api_e2e.py:73`

### `workspace`（function）— 源码第 83 行
- 职责: 返回 (result, code)：预期失败也拿得到 code，供负向断言。
- 位置: `scripts/verify_api_e2e.py:83`

### `_fail_text`（function）— 源码第 102 行
- 职责: 业务失败可能落在 failed / result / error 任一层；递归取最内层人话。
- 位置: `scripts/verify_api_e2e.py:102`

### `outcome`（function）— 源码第 117 行
- 职责: 返回 (值, 错误文本)：业务失败可能落在 failed 节点，code 未必存在。
- 位置: `scripts/verify_api_e2e.py:117`

### `must_fail`（function）— 源码第 135 行
- 职责: （无 docstring）
- 位置: `scripts/verify_api_e2e.py:135`

### `project`（function）— 源码第 146 行
- 职责: （无 docstring）
- 位置: `scripts/verify_api_e2e.py:146`

### `delete_project`（function）— 源码第 150 行
- 职责: （无 docstring）
- 位置: `scripts/verify_api_e2e.py:150`

### `create_ticket`（function）— 源码第 157 行
- 职责: （无 docstring）
- 位置: `scripts/verify_api_e2e.py:157`

### `close_ticket`（function）— 源码第 162 行
- 职责: （无 docstring）
- 位置: `scripts/verify_api_e2e.py:162`

### `wait_reply`（function）— 源码第 167 行
- 职责: （无 docstring）
- 位置: `scripts/verify_api_e2e.py:167`

### `session_get`（function）— 源码第 181 行
- 职责: 会话读取带身份：not_found/bad_yaml 时能一眼看出是哪一路会话。
- 位置: `scripts/verify_api_e2e.py:181`

### `scenario_project_rename`（function）— 源码第 190 行
- 职责: （无 docstring）
- 位置: `scripts/verify_api_e2e.py:190`

### `scenario_knowledge`（function）— 源码第 226 行
- 职责: （无 docstring）
- 位置: `scripts/verify_api_e2e.py:226`

### `scenario_timer`（function）— 源码第 262 行
- 职责: （无 docstring）
- 位置: `scripts/verify_api_e2e.py:262`

### `scenario_nodes`（function）— 源码第 303 行
- 职责: （无 docstring）
- 位置: `scripts/verify_api_e2e.py:303`

### `scenario_parallel`（function）— 源码第 339 行
- 职责: （无 docstring）
- 位置: `scripts/verify_api_e2e.py:339`

### `scenario_ticket_note`（function）— 源码第 378 行
- 职责: （无 docstring）
- 位置: `scripts/verify_api_e2e.py:378`

### `scenario_knowledge_search`（function）— 源码第 401 行
- 职责: （无 docstring）
- 位置: `scripts/verify_api_e2e.py:401`

### `scenario_role_session`（function）— 源码第 423 行
- 职责: （无 docstring）
- 位置: `scripts/verify_api_e2e.py:423`

### `scenario_cloud_profile`（function）— 源码第 453 行
- 职责: （无 docstring）
- 位置: `scripts/verify_api_e2e.py:453`

### `scenario_boundary`（function）— 源码第 504 行
- 职责: 真实 HTTP 边界：未知需求、超长 id、坏 payload 不得 500。
- 位置: `scripts/verify_api_e2e.py:504`

### `scenario_project_create_list`（function）— 源码第 524 行
- 职责: （无 docstring）
- 位置: `scripts/verify_api_e2e.py:524`

### `config_value`（function）— 源码第 543 行
- 职责: （无 docstring）
- 位置: `scripts/verify_api_e2e.py:543`

### `scenario_ticket_split_guard`（function）— 源码第 551 行
- 职责: 上限从运行时配置读，不写死 8：配置被调大后用例仍要覆盖真实边界。
- 位置: `scripts/verify_api_e2e.py:551`

### `scenario_ticket_close_cascade`（function）— 源码第 608 行
- 职责: （无 docstring）
- 位置: `scripts/verify_api_e2e.py:608`

### `scenario_knowledge_version_guard`（function）— 源码第 632 行
- 职责: （无 docstring）
- 位置: `scripts/verify_api_e2e.py:632`

### `scenario_auth_reject`（function）— 源码第 663 行
- 职责: （无 docstring）
- 位置: `scripts/verify_api_e2e.py:663`

### `scenario_knowledge_append_scope`（function）— 源码第 676 行
- 职责: append 模式保留旧正文；public 与 project 层同名字互不串档。
- 位置: `scripts/verify_api_e2e.py:676`

### `scenario_project_conflict`（function）— 源码第 708 行
- 职责: 同名建项目/改名撞名都必须拒绝；换新名后成功。
- 位置: `scripts/verify_api_e2e.py:708`

### `scenario_timer_guards`（function）— 源码第 729 行
- 职责: 坏 cron / 未知定时器都必须结构化拒绝，不落脏记录。
- 位置: `scripts/verify_api_e2e.py:729`

### `scenario_session_guards`（function）— 源码第 743 行
- 职责: 未知角色/空正文/未知会话都必须拒绝；销毁后再次销毁是幂等终态。
- 位置: `scripts/verify_api_e2e.py:743`

### `scenario_ticket_send_guards`（function）— 源码第 769 行
- 职责: 缺单/空正文先被守卫拦住；真实单据空正文 400，结单后只读。
- 位置: `scripts/verify_api_e2e.py:769`

### `_page_auth`（function）— 源码第 790 行
- 职责: 页面请求的鉴权头：静态页走 web.gate + auth.verify，必须像浏览器一样带令牌。
- 位置: `scripts/verify_api_e2e.py:790`

### `_assistant_msgs`（function）— 源码第 795 行
- 职责: 该会话里的 assistant 轮次：并发/故障演练都用「有没有真的回一轮」当推进证据。
- 位置: `scripts/verify_api_e2e.py:795`

### `_session_text`（function）— 源码第 801 行
- 职责: 会话侧的全文：消息正文 + 摘要 + 待办，压缩后旧轮次会进摘要，不能只看 messages。
- 位置: `scripts/verify_api_e2e.py:801`

### `_wait_idle_session`（function）— 源码第 810 行
- 职责: 等会话就绪并空闲；dispatch 是异步的，刚返回 id 时会话文件可能还没落盘。
- 位置: `scripts/verify_api_e2e.py:810`

### `scenario_roles_chain`（function）— 源码第 828 行
- 职责: 多岗位长链路：PM 首轮 → 拉 developer 会话 → 并行追问 → 双路各自收口不串扰 → 返工 → 结单回收。
- 位置: `scripts/verify_api_e2e.py:828`

### `scenario_timer_fire`（function）— 源码第 928 行
- 职责: 定时器到点真触发：后台扫描循环按 next_at 建单，并保证同一槽位只触发一次。
- 位置: `scripts/verify_api_e2e.py:928`

### `_http_conn`（function）— 源码第 1001 行
- 职责: 按 BASE 的 scheme 选 HTTP/HTTPS；自签场景信任显式提供的 CA。
- 位置: `scripts/verify_api_e2e.py:1001`

### `scenario_http_boundary`（function）— 源码第 1011 行
- 职责: HTTP 壳层：方法/路径/坏正文/静态 304 都必须按协议回，不落 500。
- 位置: `scripts/verify_api_e2e.py:1011`

### `scenario_artifact_flow`（function）— 源码第 1044 行
- 职责: 交付件真实写读：工单层文本写入→读回→覆盖→列表→统计→越界拒绝。
- 位置: `scripts/verify_api_e2e.py:1044`

### `scenario_project_permissions`（function）— 源码第 1080 行
- 职责: 项目级岗位禁用覆盖：禁用后列表仍展示但打标，重新启用即移出覆盖层。
- 位置: `scripts/verify_api_e2e.py:1080`

### `scenario_library_read`（function）— 源码第 1110 行
- 职责: 岗位库只读面：列表/详情/摘要一致，内置岗位提示词不可改。
- 位置: `scripts/verify_api_e2e.py:1110`

### `_split_base`（function）— 源码第 1130 行
- 职责: 从 BASE 拆出 host/port：壳层探针必须打同一台服务，不能写死 8787。
- 位置: `scripts/verify_api_e2e.py:1130`

### `_ticket_row`（function）— 源码第 1137 行
- 职责: 项目树里找这张工单：最终状态按落盘列表核对，不拿建单返回值当结论。
- 位置: `scripts/verify_api_e2e.py:1137`

### `_ticket_msgs`（function）— 源码第 1150 行
- 职责: （无 docstring）
- 位置: `scripts/verify_api_e2e.py:1150`

### `_wait_ticket_ready`（function）— 源码第 1156 行
- 职责: 等这张单的首个 PM 轮次真的落盘并回 idle；创建返回只代表已排队。
- 位置: `scripts/verify_api_e2e.py:1156`

### `_send_round`（function）— 源码第 1181 行
- 职责: 一轮真实对话：先等首轮 PM 就绪，再发本轮；本轮 human 原文与 assistant 新轮都落盘后收口。
- 位置: `scripts/verify_api_e2e.py:1181`

### `scenario_agent_bench`（function）— 源码第 1204 行
- 职责: 对标业界 Agent 评测口径的真实业务 E2E（HTTP 黑盒，final-state 断言）。
- 位置: `scripts/verify_api_e2e.py:1204`

### `main`（function）— 源码第 1438 行
- 职责: （无 docstring）
- 位置: `scripts/verify_api_e2e.py:1438`
