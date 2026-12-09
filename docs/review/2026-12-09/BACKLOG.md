# 全量审视缺陷台账（2026-12-09 · 完整版）

> 上一版是只读了 `05-bugs.md` 的**局部台账**（27 条），本版按五份报告全文重建：**共 63 条**，编号分七族。
> 证据分级沿用报告口径：**🔴实测**＝脚本/命令跑出来的数字或复现；**📖代码评审**＝读码推断。
> 关闭条件：**用例名 + 命令原文 + 退出码**，缺一不算 closed。
> 项目规则（本轮起生效）：所有需求需覆盖 **并发 / 异常注入 / 服务中断与恢复 / 弹性部署 / 云化多节点**，并配对应用例。

---

## A. 哲学自洽性与落地度（8 条）

| 编号 | 问题 | 证据 | 判定 |
| --- | --- | --- | --- |
| A-01 | 「业务在数据里」只在**编排接线层**成立；策略谓词、状态迁移、阈值、并发控制都在模块 Python（tickets/sessions/timer/cloud/react 的 handler） | 🔴 需求递归步数均值 3.19 / 中位 2 / 最大 53；`01 §3.1` | 🟡 |
| A-02 | 纲领与实现直接相反：引擎已实现 `when`/`foreach`/`append`（`_lang.py:19-20,115-134`），`ARCHITECTURE.md:136-140` 仍写"无分支/循环、when 判失败" | 🔴 204 条中 when 2 / foreach 3 / append 2；📖 `test_demands.py:308-325` 已放行 | 🔴 |
| A-03 | 「模块不决定要不要做」被后台自治突破：`timer.start()` 常驻循环到期自触发 `secretary.push`/`tickets.create`；全仓 405 处隐式 `ctx.api.call` | 🔴 `04_internal_calls.py`；📖 `timer/__init__.py:42-48` | 🟡 |
| A-04 | 「结构性的事都能静态读出来」在 internal/动态/后台路径有盲区：扫描器只跟顶层 `_file.fn`，嵌套 def/class/λ、`setattr`、动态路由名不可见 | 📖 `_graph.py:16-18,32,383-390` | 🟡 |
| A-05 | **写盘闸结构空转**：`test_write_routes_are_governed` 用 `routes()`（过滤 internal）求交，写集合 7 条 `store.*` 全 internal、另 3 个路由名不存在 → 交集恒空，对名义管辖对象无法失败 | 📖 `test_core.py:330-347`、`_registry.py:121-123` | 🔴 |
| A-06 | 「注册表只许三分类」与现实的第四类冲突：`internal=True` 注册路由（`sessions.archive_search`、`store.*`、`runtime.apply`、`tickets.send`）无成文登记方式 | 📖 `ARCHITECTURE.md:51-69`、`sessions/__init__.py:290` | 🟡 |
| A-07 | 调用方身份可自报：显式 `caller=` 直接入参，`demand_engine`/`platform:*` 无条件放行，未与通道来源绑定 | 📖 `_registry.py:253-254,268` | 🟡 |
| A-08 | 直调台账漂移：静态发现 8 处未登记 `caller=None` 调用（artifacts→scope×3、artifacts→tickets.record_path×2、artifacts→projects.workspace、secretary→timer.list、timer→sessions.read） | 🔴 `04_internal_calls.py` §4.3 | 🟡 |

---

## B. 文档漂移（10 条，可脚本校验）

| 编号 | 声明 vs 实际 | 位置 |
| --- | --- | --- |
| B-01 | 「agent_common 21 个模块」→ 实测 23（漏 `memory`、`scope`）；ARCHITECTURE §六模块表只列 common 14 / agent 9，实为 23 / 19 | `docs/repo-overview.md:9`、`ARCHITECTURE.md` §六 |
| B-02 | §八验收清单写 6 组 + agent-bench → `checks.yaml` 实有 22 个启用组 | `ARCHITECTURE.md:285-305` |
| B-03 | 「启动模块是 http、tickets」→ 实际 7 个（api/http/runtime/tools/health/sessions/timer），tickets 无 `start` | `ARCHITECTURE.md:87` |
| B-04 | 「根目录只有两个脚本」→ 实际 `scripts/`(70+)、`docs/`、`.github/`，门禁自身白名单已放行 | `ARCHITECTURE.md:25-26`、`test_architecture.py:470-481` |
| B-05 | 工单路径写 `tickets/data/tickets/<id>/`→ 实际 `tickets/data/projects/<p>/tickets/<id>/` | `ARCHITECTURE.md:249` |
| B-06 | 能力豁免「5 能力 + 3 装配例外」→ 实际 `stdlib_io` 8 模块、`clock_codec` 14 模块 | `ARCHITECTURE.md:181-190`、`capability-routes.yaml` |
| B-07 | `api/data/` 下 `capability-routes.yaml`、`implicit-defaults.yaml`、`node-levels.yaml` 未进数据布局 | `ARCHITECTURE.md:244` |
| B-08 | 覆盖率阈值文档写 90%（8 处）与 80/67/65 旧值，实际 `coverage.json` 卡 100%；L1 写"41 个模块"实为 39/105/116；超时写 120 实际 900 | `README.md:255`、`testing-layers.md:84,98,12,35`、`technical-details.md:225` 等 |
| B-09 | Windows 强隔离写 `supported=false`，但执行层/store 层已有 winjob 分支——"代码路径存在"与"真机 verified"未区分写法 | `isolation-status.md:20,162-163`、`exec/_runner.py:213-238` |
| B-10 | `docs/technical-principles.md:15`（编排层决定状态迁移）与 `ARCHITECTURE.md:139`（迁移在模块）口径互斥 | 两份纲领 |

---

## C. 门禁与 CI 真实性（10 条）

| 编号 | 问题 | 证据 |
| --- | --- | --- |
| C-01 | `gate_docsync.py` 与 `gen_docs.py --check` 近乎重复且前者是后者严格子集（不查 `facts_stale`）；🔴 墙钟 276s，为静态门禁最大头 | `gate_docsync.py:31,75` vs `gen_docs.py:406-436` |
| C-02 | 前端六件套（controls/frontend/inventory/screens/views/card_size）+ copy 各自 glob+safe_load 同一批 31 个 `view-*.yaml`：断言不该删，应合并为"一次加载、多规则产出" | `04 §一-3` |
| C-03 | `gate_inventory` 近伪门禁：`ui-inventory.json` 由真浏览器生成，但生成器不在任何 CI workflow；未登记控件用通用默认状态机填充，细粒度 ctl id 不校验 | `ui_inventory.py:93-105,80,180`、`gate_inventory.py:55-59` |
| C-04 | 覆盖率三闸在 100% 口径下高度重叠：总闸 100% 时"关键模块 100%"不可能新增失败（`_critical` 第一段还是死代码），diff 闸独立价值只剩 PR 注解 | `gate_coverage.py:75-104,148-160`、`gate_diff_coverage.py` |
| C-05 | `gate_skips` 只扫 6 个模块 → `test_web_headless.py:37` 的 `skipUnless` 看不见；同时覆盖率 `OMIT=*/agent_test/*` 把测试整体排除，其余 110 个文件的 skip 既不被扫也不影响覆盖 | `gate_skips.py:27-30`、`gate_coverage.py:30` |
| C-06 | CI / L0 / gates 三处清单分叉：L0 只有 15 条（缺 `audit_flow_contract`、`gate_architecture`）；`test_http_server` 在 CI 跑两遍（分片 + architecture job）；`precheck` 覆盖率合并不含 architecture 上传的 `coverage-arch` | `l0_static.py:24-54`、`ci.yml:96`、`precheck.py:99-127` |
| C-07 | 四条 `--self-test`（copy/wiring/demand_lifecycle/levels）存在但**未接进 CI/precheck/gates**，"自检存在但不被看护" | `04 §一-1` |
| C-08 | `precheck.py` 覆盖率合并参数错误（`coverage combine -d` 不存在），全量覆盖率阶段跑不通——本轮全量日志丢失即由此 | `precheck.py:117-121`、`ci.yml:150-167` |
| C-09 | 缺「需求 × 场景」矩阵门禁，`gate_scenario_matrix.py` 已有可落地设计（数据/规则/伪代码/豁免表）但未实现 | `04 §五` |
| C-10 | 静态 IO 闸按行 `startswith` 判 `import os`，`from os import path` 可绕；豁免清单与文档不对应 | `test_architecture.py:212-241` |

---

## D. 需求层与超级函数（9 条）

| 编号 | 问题 | 证据 |
| --- | --- | --- |
| D-01 | 需求层确实薄：648 步骤 / 平均 3.18 / 中位 2 / 53 最长；59 条只有 1 步、30 条 0 步；对外路由需求直绑率 65.3%（业务路由 74.7%） | 🔴 `03 §2.2` |
| D-02 | **存在第二个隐藏编排层**：产品代码内 `ctx.api.call/notify` 静态边 511 条、涉 134 路由，其中 97 条路由需求零直调 | 🔴 `03 §一-3` |
| D-03 | `react._route_run` 426 行 / 43 分支 / 315 调用（`react/__init__.py:426`）；绑定它的 `react-run` 仅 7 步 | 🔴 |
| D-04 | `tickets._route_close` 93 行混杂六职责：子单守卫、verdict 校验、状态迁移、停会话、归档、删日志、追加父单通知；`ticket-close` 只有 2 步透传 | 🔴 `tickets/__init__.py:549,636-639` |
| D-05 | `cloud._route_sync_run` 196 行 / 26 分支：授权 + 重试循环 + 退避 + 等待 + 上传/删除 + 断点续传状态机 + 落盘 + 审计 | 🔴 `cloud/__init__.py:547` |
| D-06 | `stage_transitionp` 289 行 / 44 分支（纯函数、无 IO，属"应拆但可接受"） | 🔴 `library/private/_pure.py:829` |
| D-07 | `sessions.finish` 144 行 / 30 分支；另有 `projects._route_remove`、`sessions._spawn` 属副作用超级 handler | 🔴 `sessions/private/_run_pure.py:426` |
| D-08 | `sessions.archive_search` 是 internal 路由且未登记平台/能力清单，公开面闸看不见 | 🔴 `03 §2.2` |
| D-09 | 缺五类政策需求：校验/守卫、异常补偿重试、并发协调、恢复巡检、跨模块级联——全部沉在 handler | 📖 `03 §三` A–E |

---

## E. 用例与场景（8 条）

| 编号 | 问题 | 证据 |
| --- | --- | --- |
| E-01 | 2045 个测试方法中：并发 152、故障/负向 406、恢复/幂等 118，纯正常 1427；**强故障注入仅 23、强恢复仅 35** | 🔴 AST |
| E-02 | 204 条需求里 **192 条在 checks 层没有任何 normal/并发/故障/恢复 场景标签**；仅 12 条显式登记 | 🔴 `checks.yaml` |
| E-03 | 四个业务域并发/恢复明显偏薄：项目（4 方法，0 并发 0 故障）、工单（59 方法，3/3/2）、交付件（143 方法，2 并发 1 恢复）、渠道（171 方法，11/25/7） | 🔴 `04 §4.2` |
| E-04 | L4 `resilience_drill.py`（SIGKILL/6 进程抢锁/租约 sweep/恢复不双跑）与 L6 上游 500/断连**不绑任何业务需求 id** | 📖 |
| E-05 | 业务级崩溃恢复缺真 E2E：工单冻结锁、会话 checkpoint、秘书队列、定时 fired 槽位只有纯函数/单测；L7 只在 nightly | 📖 `04 §4.3B` |
| E-06 | 超级测试文件：`test_core.py` 4790 行 / 175 方法 / 1156 断言，分片按模块无法跨片，失败定位只回传尾 20 行 | 🔴 |
| E-07 | 断言密度异常：`test_architecture.py` 33 方法仅 40 断言（1.21/方法），最低档 | 🔴 |
| E-08 | **云化多节点 / 弹性部署维度完全空白**：共享 store、跨节点幂等键、timer 单点、trace 本地落盘均无用例（项目新规） | 📖 |

**本轮基线实测失败 3 条**（审视方复核）：

| 编号 | 现象 |
| --- | --- |
| E-09 | `test_blackbox_l8` 超长 body 用例抛 `BrokenPipeError` |
| E-10 | `test_e2e_archive_readonly` 断言 1 条备注、实际 0 条 |
| E-11 | `test_cloud_seal` 单跑 >8 分钟，每用例建 ctx 不 shutdown，泄漏 26 个线程 |

---

## F. 安全与数据正确性（13 条，详见 `05-bugs.md`）

R-01 HTTP 入站无 socket 超时、无并发上限（P1）｜R-02 cloud SSRF 被 userinfo 绕过（P1）｜R-03 `channel.post` 先 settle 后落盘，重放丢消息（P1）｜R-04 shm 信箱未 chmod（P2）｜R-05 客户端可预置 `caller=global`（P2）｜R-06 `channel.tail/since` 非数字参数抛 ValueError 变 500（P2）｜R-07 IPC 令牌非常量时间比较（P2）｜R-08 platform 路由表损坏时 fail-open（P2）｜R-09 rsync `-e` 字符串拼 shell（P2）｜R-10 `exec.run` stdin 写入在超时看护之前（P2）｜R-11 shm 单槽并发互相覆盖（P2）｜R-12 WebDAV Digest cnonce 确定性、nc=1（P2）｜R-13 `stream_events` 时间戳游标可漏推（P2）

**未确认 P0**，最接近的三条均因缓解条件降级，理由见报告第二节。

---

## G. 业界对照可补充项（14 条，按投入产出排序）

G-01 需求执行实例**步骤级恢复**（durable execution 最小版，复用 idem 台账 + hook 队列）｜G-02 文档与代码语义对齐（几乎零风险，应最先做）｜G-03 业务数据 **schema 版本 + 迁移 runner**（204 条需求无 version，业务 YAML 无 schema_version）｜G-04 可观测性标准化（OTel GenAI 可选导出、跨进程 traceparent、运行时指标聚合）｜G-05 强隔离补齐（seccomp、`--unshare-net`、cgroup；Windows winjob 真机 verified）｜G-06 跨主机协调后端或显式边界文档（LockBackend 抽象，nodes.renew 心跳接线）｜G-07 云端条件写（S3 `If-Match`/`If-None-Match`，消解计划到上传的竞态）｜G-08 跨进程/前后端消费者契约与报文版本协商（JSON Schema 快照 + 兼容矩阵，不引 Pact）｜G-09 属性测试（Hypothesis 优先打路径守卫、fencing 不变量、表达式求值、压缩合并）｜G-10 TLA+ 模型检验租约状态机与 hook 认领｜G-11 混沌演练常态化 + 稳态指标闭环（PR 跑轻量 L4、nightly 全量出趋势）｜G-12 LLM 评测集版本化与压缩成本回归（token 指标联动）｜G-13 依赖锁定与供应链扫描（pip-audit / 版本钉死）｜G-14 备份恢复 RPO/RTO 显式化 + 空机恢复演练

> 报告另列**应保留的独有做法 10 条**（需求即契约+双向闭合、注册表三分类静态闭合、零依赖 CAS+fencing 且诚实标边界、bwrap 按 workload + supported/verified 分离、L0–L7 分层 + 100% 覆盖、文本即真源 + 量化 DB 触发条件、规格驱动无构建前端、独立压缩者硬预算、四通道同一报文、代码-文档同步门禁），不在缺陷台账内，避免只挑毛病。

---

## 修复顺序

1. **止血**：R-01 / R-02 / R-03（安全与数据丢失），同时修 E-09～E-11 让基线回绿。
2. **立规**：C-08（覆盖率合并参数，让全量覆盖真跑）→ A-05（写盘闸改全量注册表 + 反例自测）→ C-07（四条 self-test 接进 CI）→ C-09（场景矩阵门禁落地，把六类场景变成红绿）。
3. **对齐文档**：B-01～B-10 + A-02 + A-06，全部做到 `gen_docs`/`gate_docsync` 可校验，禁止再手写数字。
4. **清债**：D-03～D-07 按"先外化决定为状态位、再拆步骤"处理；A-08 八处漂移逐条登记或迁移；D-02 的 97 条零直调路由逐条定性（该迁需求 / 该降 internal / 该删）。
5. **补方法论**：G-02 → G-01 → G-03 → G-09/G-11（低频高价值，随多节点与商用化推进）。

每条 closed 必须写：**用例名 + 命令原文 + 退出码**。
