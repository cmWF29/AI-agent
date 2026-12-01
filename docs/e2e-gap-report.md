# E2E 缺口报告（T-20261201-0002）

来源：线上真实 API 工单 T-20261201-0002（项目 `ai-agent`），由 PM + developer 角色在 `/opt/ai_new` 实跑产出；本文件由操作员复核后落回仓库。基线 commit `56c86be2`。

## 1. 已覆盖的真实用户路径（复核后）

证据来源：`ai_new/modules/agent_test/private/test_*.py`（路由级闭环，只替换 I/O 出口，守卫与纯函数用生产实现）；L6 黑盒场景在 `scripts/verify_api_e2e.py` 的 SCENARIOS（含 `ticket-send-guards`、`ticket-close`、`roles-chain`、`parallel`、`timer-fire`）。

| 编号 | 路径 | 证据（文件 : 用例名） | 覆盖度 |
| --- | --- | --- | --- |
| P1 | 工单建单 | `test_tickets_routes.py` : 建单用例（`_route_create`） | 有 |
| P2 | 结单守卫（子单未结/项目归档/不存在） | `test_tickets_routes.py:333` : `test_close_guards_child_and_success` | 有 |
| P3 | 结单（无子单无父单） | `test_tickets_routes.py:372` : `test_close_simple_no_children_no_parent` | 有 |
| P4 | 归档压缩幂等 | `test_archive.py:184` : `test_compress_is_idempotent` | 有 |
| P5 | 会话重启扫描续跑 | `test_sess_proj_routes.py:169` : `test_resume_scan` | 部分（只扫会话，不验证追加任务后历史不丢） |
| P6 | HTTP 层发送守卫 / 结单 | L6 `verify_api_e2e.py` : `ticket-send-guards`、`ticket-close` | 有 |

## 2. 缺口判定（为何不重复既有用例）

| 候选 | 既有用例 | 判定 | 为何不重复 |
| --- | --- | --- | --- |
| A 工单创建→结单完整闭环 | P1/P2/P3、L6 `ticket-close` | 部分缺口 | 既有断言分开覆盖“建单”和“结单守卫”，没有把 建单→派单→子单结清→父单结单→终态不可写 串成一条链路并断言副作用（停会话、通知父单） |
| B 会话追加任务不丢 | P5 `test_resume_scan` | 缺口 | 既有只验证扫描出会话，没验证“追加任务后滚动摘要与全量存档同时保留历史，且缺 `at` 的消息不会被插到最前” |
| C 归档后只读 | P4 `test_compress_is_idempotent` | 缺口 | 既有只验证压缩幂等，没验证归档项目的四个写入口（send/note/close/create）全部 409，且守卫先于“工单还开着”的判断 |
| D HTTP 黑盒幂等 | L6 `parallel` | 缺口 | 既有并发场景不含“同一幂等键重复提交只落一条” |

## 3. 新增用例（实跑通过）

| 缺口 | 文件 : 用例名 | 断言要点 |
| --- | --- | --- |
| A | `ai_new/modules/agent_test/private/test_e2e_ticket_lifecycle.py` : `test_create_to_close_full_loop` | 建单→子单→结子单→结父单；父单收到子单已结通知；结单后 `send` 被 closed 守卫拒绝；会话被 stop |
| B | `ai_new/modules/agent_test/private/test_e2e_session_append.py` : `test_append_keeps_history_after_resume`、`test_append_without_at_keeps_order` | 追加任务后历史与滚动摘要共存；缺 `at` 的消息按序位补齐，不插到最前 |
| C | `ai_new/modules/agent_test/private/test_e2e_archive_readonly.py` : `test_archived_project_rejects_writes`、`test_archived_rejects_even_when_ticket_still_open`、`test_writes_succeed_before_archive` | 归档前四入口可写；归档后四入口 409 `project_archived`；工单仍 open 也拦 |

## 4. 反证（断言真的会红）

在 `ai_new/modules/agent/tickets/__init__.py` 的备注写入口把归档守卫临时改成恒假（`if False and ...`）后：

```
FAIL: test_archived_project_rejects_writes
AssertionError: ApiError not raised
Ran 3 tests — FAILED (failures=1)
```

还原后：

```
Ran 3 tests in 0.002s — OK
```

`grep -nE 'time\.sleep|sys\.platform|os\.name'` 在新用例中只命中一条注释，无固定延时、无平台分支。

## 5. 环境限制

线上 VPS 与本机都没有安装可选依赖 `playwright`，L3（真前端 E2E）无法实跑：

```
File "/opt/ai_new/scripts/verify_e2e.py", line 16, in <module>
ModuleNotFoundError: No module named 'playwright'
```

替代验证：新增用例为路由级系统 E2E（生产守卫 + 真落盘接口），可在无浏览器环境双端运行；L6 真 HTTP 黑盒场景未新增，缺口 D 仍未覆盖，需在有 playwright/浏览器的执行节点补。
