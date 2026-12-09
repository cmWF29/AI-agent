# 03 · 需求层薄 vs 模块层厚：覆盖度、超级函数与职责越界评审

- 评审对象：权威工作副本 `/home/user/Doubao/chats/38452724256755714/repo`（只读，未改仓库、未做 git 操作、未跑全量测试/门禁；基线测试由他人并行运行）
- 评审方式：自写 Python AST/YAML 静态脚本（`artifacts/review/scripts/`）+ 人工读码复核；所有数字可复现
- 脚本与原始输出：
  - `scripts/analyze_demands.py` → `scripts/out/demands.json`、`scripts/out/demands_summary.txt`
  - `scripts/analyze_registry.py` → `scripts/out/registry.json`、`scripts/out/registry_summary.txt`
  - `scripts/analyze_functions.py` → `scripts/out/functions.json`、`scripts/out/functions_summary.txt`
  - `scripts/analyze_callgraph.py` → `scripts/out/callgraph.json`、`scripts/out/callgraph_summary.txt`
- 标记约定：**🔴实测** = 脚本/AST/文件内容直接测得；**📖代码评审** = 人工读码推断（附 file:line）

---

## 一、结论摘要（≤10 条）

1. **"需求太少"在"路由覆盖"口径上不成立，在"编排深度"口径上成立。** 🔴实测：204 个需求文件、174 条编排/事件需求（另 30 条 `view-*` 是纯视图规格、0 步骤）；静态提取注册路由 391 条（对外 380 + internal 11），对外路由门禁口径（需求 do 树 ∪ 平台清单 ∪ 能力聚合展开）**100% 闭合**，与 `test_registered_routes_are_demand_bound_or_platform` 的设计一致。
2. **但需求层确实薄**：🔴实测 648 个 call/send 步骤，平均 **3.18 步/条**、中位 **2 步**、p90=8、最大 53（`session-run`）；59 条需求只有 1 步，30 条 0 步。需求 do 树直接调用唯一路由 253 条；对外业务路由（剔除平台 72 条）308 条中仅 **230 条（74.7%）被需求直接调用**，其余 78 条靠 `capability-routes.yaml` 聚合展开或平台清单间接归属。
3. **存在第二个"隐藏编排层"**：🔴实测产品代码内 `ctx.api.call/notify` 静态边 **511 条、涉及 134 条路由**，其中 **97 条路由需求零直调**（68 条在产品内有字面量调用点，10 条仅动态路由/测试直调待核）。典型如 `react/_route_run` 一个函数内 27 次 api 调用/17 条路由，而绑定它的 `react-run` 需求共 7 步、其中 `react.*` 仅 3 步（`react.run/summarize/result`），其余为 config/store/memory 胶水。
4. **超级函数确实存在，但要分两类**：🔴实测产品代码最大函数 `agent_common/react/__init__.py:426 _route_run`（426 行跨度/420 自有行、43 分支、315 调用、2 返回点）；纯计算大函数（如 `agent/library/private/_pure.py:829 stage_transitionp` 289 行/44 支/170 调、`agent/sessions/private/_run_pure.py:426 finish` 144 行/30 支）**零 `ctx.api.call`、无 IO**，属"可接受但应拆分"；真正的副作用超级函数是 `cloud/_route_sync_run`、`tickets/_route_close`、`projects/_route_remove`、`sessions/_spawn` 等 handler。
5. **最该先动的一处越界：`agent/tickets/__init__.py:549 _route_close`（93 行/16 支/85 调）**。它在一个 handler 内完成子单守卫、verdict 校验、`tickets.closefin` 状态迁移、`ctx.runtime.stop` 停会话、`tickets.archive_transcript` 归档、`logs.purge` 删日志、并追加 `kind: demand` 效果触发父单通知（`:636-639`）；而绑定它的 `ticket-close.yaml` 只有 `tickets.close` + `runtime.apply` 两步透传。**"要不要停会话/删日志/通知父单"这些政策决策留在模块里，需求层只负责把 `out.effects` 丢给 `runtime.apply`**，是"业务在数据里"原则最集中的破口。
6. **`cloud/_route_sync_run`（`agent/cloud/__init__.py:547`，196 行/26 支/126 调）是第二类典型**：授权校验 + `while attempts` 重试 + `backoff_jittered` 退避 + `clock.sleep` 等待 + 远端上传/删除 + 断点续传状态机 + 落盘 effects + 审计，六职责混杂；重试/等待/续传策略全部在 Python，`cloud-sync-run` 需求仅 2 步（`cloud.sync_run` + `runtime.apply` 透传）。
7. **DSL 表达力不足是结构性根因，但前提已部分过时**：📖代码评审 + 🔴实测 `agent_common/demand_engine/private/_lang.py:1-10,136-160` 显示需求语言**已支持 `when`/`foreach`**（`_run_list` 实现），但 `eval_expr` 仍拒绝任何运算符，且**没有 retry/catch/parallel/lock/wait/补偿**语义；全库仅 2 条需求用 `when`、3 条用 `foreach`。`ARCHITECTURE.md:138-140` 仍写"禁止分支/循环/等待"，与代码漂移。
8. **"需求太少"缺的不是条数，是四类政策表达**：①校验/守卫需求（asr 校验、建单守卫沉在 handler）；②异常/补偿/重试需求（cloud 重试、结单 effects 无补偿）；③并发协调需求（sessions 闸门、secretary 活跃集合、nodes 租约）；④恢复/巡检需求（timer 后台扫描、store.sweep、sessions.scan_stuck、cloud 续传均为平台/internal）。详见第三节 YAML 片段。
9. **架构门禁只闭合"注册归属"，不闭合"职责混合"**：🔴实测 `test_core.py:293 test_registered_routes_are_demand_bound_or_platform` 只校验路由名 ∈ 需求∪平台；`test_write_routes_are_governed`（`test_core.py:330`）只校验写路由名。**没有任何静态闸检查"一个 handler 同时做校验+迁移+落盘+通知+重试"**，所以超级 handler 能全绿。
10. **测试侧另有"超级测试"问题但不算产品越界**：🔴实测 `agent_test/private/test_core.py` 4790 行/224 个函数，最大 `test_stage_state_machine`（`test_core.py:2749`，348 行/221 调用）；`test_react_routes.py` 946 行/80 函数（最大仅 38 行，拆分尚可）。测试组织问题单列，不计入产品函数越界。

---

## 二、需求覆盖度量化与模块矩阵

### 2.1 口径与可复现方法

- **需求侧**：递归遍历每个 `demands/*.yaml` 的 `do` 树（进入 `when.do`/`foreach.do`），统计 `call`/`send` 语句为"步骤"；路由集合 = `call`/`send` 字符串 + `fn:{lit}` 锁内回调（与 `agent_test/private/test_core.py:51-80 _demand_bound_routes` 对齐）。
- **注册侧**：AST 扫描 `agent/`、`agent_common/` 产品代码（排除 `data/`、`__pycache__`），提取 `ctx.api.register(...)` 首参：字面量直接取；`for name, fn in <列表/字典>.items()` 回溯同文件字面量赋值展开；识别 `internal=True`/`stream=True`。共 159 个产品 py 文件、391 次注册调用、391 个唯一路由（无重复注册）。
- **门禁口径**：`对外注册路由 ⊆ 需求直绑 ∪ platform-routes.yaml ∪ capability-routes.yaml 聚合内部 calls`。`capability-routes.yaml` 中仅当聚合能力本身被需求直调时，其 `calls` 才计入绑定（与 `_demand_bound_routes` 一致）。
- 运行时 `ctx.api.routes()`（`agent_common/api/private/_registry.py:118-126`）会过滤 `internal=True`，故"对外 380"对应门禁实际可见面；11 条 internal 单独列示。

### 2.2 总体数字（🔴实测）

| 指标 | 数值 |
|---|---|
| 需求文件数 | 204（171 callable / 33 非 callable；0 禁用） |
| 编排/事件需求（剔除 30 条 `view-*` 零步规格） | 174 |
| 需求步骤总数（call 646 + send 2） | 648 |
| 平均/中位/p90/最大步数 | 3.18 / 2 / 8 / 53 |
| 步数直方图 | 0:30, 1:59, 2:43, 3:11, 4:20, 5:7, 6:7, 7:3, 8:10, 9:6, 10:2, 11:1, 12:1, 15:1, 20:1, 27:1, 53:1 |
| 需求 do 树直接调用的唯一路由 | 253 |
| 显式 `when` / `foreach` / `fn-lit` 需求 | 2 / 3 / 1 |
| 声明 `effects` 白名单的需求 | 47（`agent/logs` 15、`agent/tickets` 9、`agent/projects` 6、`agent/cloud` 5、`agent/secretary` 5、`agent/timer` 5 等） |
| 静态注册路由总数 / 对外 / internal | 391 / 380 / 11 |
| `platform-routes.yaml` 清单 | 75（72 对外 + 3 internal） |
| `capability-routes.yaml` 聚合能力 / 被需求驱动展开的内部路由 | 59 个能力 / 125 条内部 calls（并集） |
| 对外路由需求直绑率 | 248/380 = **65.3%** |
| 业务对外路由（剔除平台 72 条）需求直绑率 | 230/308 = **74.7%** |
| 对外路由门禁口径覆盖率（需求∪平台∪能力展开） | **100.0%**（0 条 stray） |
| 对外、需求未直调、非平台的路由 | 78（全部由能力清单间接绑定；68 条产品内有字面量调用边，10 条无字面量调用点，疑动态路由/测试直调） |
| internal 路由未被平台/能力/需求覆盖 | 1：`sessions.archive_search`（`agent/sessions/__init__.py:290`，`internal=True`，仅 `:70` 模块内 `ctx.api.call` 与测试直调；门禁 `routes()` 过滤故不红，但未登记进 platform/capability 清单，属台账不一致） |

**最长需求 Top10**：`session-run` 53 步、`session-finished` 27、`session-spawn` 20、`role-session-open` 15、`timer-tick` 12、`ticket-thread` 11、`artifacts-read` 10、`ops-overview` 10、`knowledge-read` 9、`library-design` 9。

**需求调用频次 Top10 路由**：`store.read` 96、`runtime.apply` 54、`config.get` 44、`demand_engine.run` 38、`clock.now` 17、`sessions.record_path` 16、`store.id` 14、`store.write` 14、`library.get` 13、`store.walk` 10。前 5 个通用原语占 648 步中的 249 步（38.4%），说明需求树大量篇幅在做"取配置/读存储/调引擎/取时间"的胶水，业务动词密度不高。

### 2.3 模块覆盖矩阵（🔴实测；按注册总数降序）

列含义：注册=静态注册总数；对外/internal；平台=platform 清单中该前缀；直调=需求 do 树直接调用的该前缀路由数；cap=能力聚合展开的内部路由数；直绑=对外路由被需求直接绑定数；缺口=对外、需求未直调且非平台（全部 cap 间接解释）；需求数=至少调用该前缀一次的需求条数。

| 模块 | 注册 | 对外 | internal | 平台 | 需求直调 | cap展开 | 对外直绑 | 缺口 | 需求数 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| sessions | 41 | 38 | 3 | 2 | 32 | 9 | 30 | 6 | 19 |
| tickets | 38 | 37 | 1 | 0 | 25 | 15 | 24 | 13 | 19 |
| library | 34 | 34 | 0 | 6 | 28 | 1 | 28 | 0 | 25 |
| store | 27 | 27 | 0 | 11 | 14 | 16 | 14 | 3 | 68 |
| nodes | 20 | 20 | 0 | 10 | 13 | 0 | 13 | 0 | 17 |
| projects | 20 | 20 | 0 | 0 | 11 | 10 | 11 | 9 | 15 |
| knowledge | 15 | 15 | 0 | 2 | 12 | 4 | 12 | 1 | 9 |
| react | 15 | 15 | 0 | 0 | 3 | 14 | 3 | 12 | 1 |
| timer | 15 | 15 | 0 | 2 | 10 | 3 | 10 | 3 | 7 |
| cloud | 13 | 13 | 0 | 0 | 13 | 0 | 13 | 0 | 14 |
| demand_engine | 12 | 12 | 0 | 4 | 10 | 1 | 10 | 0 | 30 |
| artifacts | 10 | 10 | 0 | 1 | 8 | 4 | 8 | 1 | 5 |
| channel | 10 | 10 | 0 | 1 | 5 | 6 | 5 | 4 | 5 |
| codec | 10 | 10 | 0 | 1 | 3 | 10 | 3 | 6 | 3 |
| decompose | 10 | 10 | 0 | 0 | 6 | 4 | 6 | 4 | 5 |
| archive | 9 | 8 | 1 | 6 | 6 | 2 | 6 | 0 | 3 |
| auth | 9 | 9 | 0 | 2 | 4 | 4 | 4 | 4 | 4 |
| ops | 8 | 8 | 0 | 0 | 8 | 1 | 8 | 0 | 4 |
| host | 7 | 7 | 0 | 2 | 1 | 4 | 1 | 4 | 1 |
| secretary | 7 | 7 | 0 | 1 | 6 | 0 | 6 | 0 | 6 |
| trace | 7 | 7 | 0 | 6 | 4 | 0 | 4 | 0 | 4 |
| tools | 6 | 5 | 1 | 0 | 5 | 2 | 5 | 0 | 6 |
| runtime | 5 | 4 | 1 | 3 | 3 | 0 | 2 | 0 | 49 |
| web | 5 | 5 | 0 | 1 | 4 | 0 | 4 | 0 | 1 |
| llm | 4 | 4 | 0 | 0 | 2 | 3 | 2 | 2 | 2 |
| sandbox | 4 | 4 | 0 | 2 | 2 | 0 | 2 | 0 | 2 |
| scope | 4 | 4 | 0 | 4 | 1 | 0 | 1 | 0 | 1 |
| asr | 3 | 3 | 0 | 0 | 1 | 2 | 1 | 2 | 1 |
| clock | 3 | 3 | 0 | 2 | 1 | 3 | 1 | 1 | 16 |
| config | 3 | 1 | 2 | 0 | 2 | 2 | 1 | 0 | 25 |
| logs | 3 | 3 | 0 | 0 | 2 | 2 | 2 | 1 | 2 |
| api | 2 | 1 | 1 | 1 | 1 | 0 | 1 | 0 | 2 |
| health | 2 | 2 | 0 | 2 | 2 | 0 | 2 | 0 | 2 |
| hooks | 2 | 2 | 0 | 1 | 1 | 0 | 1 | 0 | 1 |
| memory | 2 | 2 | 0 | 0 | 2 | 0 | 2 | 0 | 2 |
| net | 2 | 2 | 0 | 0 | 0 | 2 | 0 | 2 | 0 |
| todos | 2 | 2 | 0 | 0 | 2 | 0 | 2 | 0 | 3 |
| exec | 1 | 0 | 1 | 1 | 0 | 1 | 0 | 0 | 0 |
| plat | 1 | 1 | 0 | 1 | 0 | 0 | 0 | 0 | 0 |

> 完整逐路由清单见 `scripts/out/registry.json` 的 `matrix[].registered_routes / no_demand_excluding_platform / cap_explained`。

### 2.4 点名模块的定性判断（📖代码评审 + 🔴实测）

任务提示的"能力很多但需求很少"候选，按实测分三类：

- **覆盖充分、属合理薄编排（需求 1 步调聚合能力，逻辑在模块内但有能力清单/effects 治理）**：
  - `cloud`：13 注册 / 13 需求直调 / 14 条需求，**无缺口**；但单条需求多为 1 步 CRUD（`cloud-profile-list` 等），重逻辑在 `_route_sync_run`（见第五节）。
  - `nodes`：20 注册 / 17 需求，10 条平台只读视图（`nodes.overview/backups/migrations/status` 等，`platform-routes.yaml` 登记 caller=http-ops），写操作 `register/acquire/release/renew/reassign/heartbeat` 均有需求绑定。**合理**。
  - `secretary`：7 注册 / 6 需求，仅 `secretary.status` 为 view 平台入口；`push/flush/finish/list/discard/timers` 全有需求。**合理**。
  - `timer`：15 注册 / 7 需求；`timer.tick` 是后台扫描平台入口（`platform-routes.yaml` caller=internal），`timer.pause/resume/mergeitems` 经 `timer-tick`/`timer-update` 能力展开。基本合理，但 `timer-tick` 需求共 12 步（含 `timer.plan/record/budget/report`、`secretary.push`、4 次 `runtime.apply`、`demand_engine.run`），与后台 `timer.tick` 路由是两套入口，需注意语义重叠。
  - `todos`：2 注册 / 3 需求（`todo-write`、`todo-context`、`session-run` 内调 `todos.context`），小模块，**合理**。
  - `web`：5 注册 / 1 条 `web-page` 需求调 4 个纯路由（`web.rel/console_path/mime/info`），`web.gate` 为 http-gate 平台入口，静态资源经 `http`→`web.asset` 供给。**合理**（控制台是规格驱动渲染器，本就不该有业务需求）。
  - `sandbox`：4 注册 / 2 需求（`sandbox-capability`、`sandbox-plan`）；`sandbox.pick_tier/guard_path` 是 internal 纯计算原语（平台清单 caller=internal）。**合理**（执行隔离原语）。
- **能力厚、需求薄，但属"标准库/引擎能力"的结构性下沉（可接受，但要承认需求层不表达其内部编排）**：
  - `react`：15 注册 / **仅 1 条需求** `react-run`（共 7 步，其中 `react.run/summarize/result` 3 步），14 条路由（`react.args/assistant/checkpoint/classify_tool/context_view/extract_json/parse_final/schemas/strip_fence/toolmsg/toolnames/attach_protocol` 等）全部只在 `react/_route_run` 内部调用（🔴实测 callgraph：27 次 api 边/17 路由）。ReAct 循环 DSL 无法表达，**结构性必然**；但其中 12 条是"注册成对外路由却只被自己进程内调用"的纯函数，与 `ARCHITECTURE.md:64`"只被模块内部进程内直接调用的纯函数不是 API，不得注册"的字面铁律存在张力（见第五节）。
  - `net`：2 注册 / **0 需求直调**，`net.request/request_stream` 仅由 `llm.chat/llm.chat_stream` 聚合能力内部调用（`capability-routes.yaml` 登记）。标准库出站能力，**合理**。
  - `exec`：1 注册（`exec.run`，internal，平台 caller=internal）/ 0 需求；进程能力只在进程内，**合理**。
  - `host`：7 注册 / 1 需求（`health-self`→`host.info`），`host.env/executable/importable/which` 为探针纯计算，经 `host.info` 内部展开。**合理**。
  - `asr`：3 注册 / 1 需求；`asr.validate/present` 由 `asr.transcribe` handler 内部 `ctx.api.call`（`agent/asr/__init__.py:32,38`），需求树只看到 `asr.transcribe`。**轻度不合理**：校验步骤被藏进 handler（见第三节 A 类）。
  - `decompose`：10 注册 / 5 需求；`decompose.parse/promptize/install_parts/parse_skill_doc` 由 `decompose.run/install/register` 内部展开。流水线编排藏在 handler（见第五节）。
- **业务决策藏在模块里、需求只做透传（不合理，重点）**：
  - `tickets`：38 注册 / 19 需求，13 条路由需求零直调（`closefin/bindchild/build/err/freezemark/fre ezep/newid/stale/unfreezemark/unfreezep/validate_project/archive_transcript/collect_session_ids`），其中 `closefin/archive_transcript/collect_session_ids/validate_project` 是结单/建单 handler 内的业务步骤（见第五节 `_route_close`/`_create`）。
  - `projects`：20 注册 / 15 需求，9 条零直调（`archive/build/conflict/deleted/missing/renamed/rooted/toggle_override/view`），级联删除/改名在 `_route_remove`（`projects/__init__.py:355`）、`_route_rename`（`:409`）内部完成。
  - `store`：27 注册 / 68 需求（需求调用最密），但 `claim/renew/settle/update/cas/sweep` 等租约原语是平台能力（`platform-routes.yaml` caller=capability），`exists/next_seq/write_bytes` 经业务 handler 内部调用；**大部分合理**（平台原语），但 `store.write_bytes` 等 10 条无字面量调用点需核。

---

## 三、"需求太少"的缺口分类与示例（YAML 片段，仅示意，不写入仓库）

> 总判断：**缺的不是需求条数，而是需求语言的表达维度**。当前 DSL 只有 `get/lit` 表达式 + `call/send` 语句 + 实测已有的 `when/foreach`（`_lang.py`），没有重试、补偿、并发、锁、等待、异常分支、跨需求事务。于是四类政策决策下沉到 Python handler。以下每类给 2–3 个 grounded 示例（路由名均来自实测注册表/需求）。

### A. 缺"校验/守卫"需求：校验沉在 handler，需求树看不到前置门禁

**现状证据**：
- `asr-transcribe.yaml` 只调 `codec.base64_decode_bytes` + `asr.transcribe`；`asr.validate` 在 `agent/asr/__init__.py:32` 由 `_route_transcribe` 内部调用，失败直接 return。
- 建单守卫 `tickets.validate_project`（`agent/tickets/__init__.py:454`）、`_pure.guard_create`（`:470`）在 `_create` 内部；`ticket-create.yaml` 只调 `tickets.create`。
- 云同步授权 `_pure.authorize`（`agent/cloud/__init__.py:551`）、端点复检 `_revalidate_endpoint`（`:567`）、体积守卫 `_guard.check_body_size`（`:618`）均在 `_route_sync_run` 内。

**示例 A1（asr 校验显式化，DSL 现状即可表达）**：
```yaml
id: asr-transcribe
on: []
callable: true
do:
  - call: codec.base64_decode_bytes
    with: {text: {get: input.audio_b64}}
    as: decoded
  - call: asr.validate
    with: {audio: {get: decoded.data}, tpl: {get: input.tpl}}
    as: check
    required: true
  - when: {get: check.ok}
    do:
      - call: asr.transcribe
        with: {audio: {get: decoded.data}, mime: {get: input.mime}}
        as: out
expect:
  given: {input: {audio_b64: "", mime: audio/wav}}
  calls: [codec.base64_decode_bytes, asr.validate, asr.transcribe]
  promise: 校验失败即停，不进入模型识别；门禁顺序在需求里可读
```

**示例 A2（建单项目/归档守卫前置）**：
```yaml
id: ticket-create
do:
  - call: tickets.validate_project
    with: {project: {get: input.project}, tpl: {get: input.tpl}}
    as: vproj
    required: true
  - when: {get: vproj.ok}
    do:
      - call: tickets.create
        with: {title: {get: input.title}, goal: {get: input.goal}, project: {get: input.project}}
        as: out
  - call: runtime.apply
    with: {effect: {get: out.effects}, echo: {get: out}}
```
> 注：`tickets.validate_project` 目前是注册路由（🔴实测 registry），可直接被需求调用；把它从 handler 内部挪到需求树后，`_create` 内的重复校验可删。

### B. 缺"异常/补偿/重试"需求：失败策略与断点恢复藏在 Python

**现状证据**：
- `cloud/_route_sync_run`（`agent/cloud/__init__.py:611-641`）`while attempts < max_attempts` + `_pure.backoff_jittered` + `clock.sleep`（`:636-639`），断点续传状态 `resume`（`:587-607,630`）；`cloud-sync-run` 需求仅 2 步（`cloud.sync_run` + `runtime.apply`）。
- `ticket-close.yaml` 两步（close + runtime.apply），但 `_route_close` 产出的 effects 是"写工单 + 删会话日志 + logs.purge + 触发 ticket-message"（`agent/tickets/__init__.py:624-639`），**effects 顺序执行但无补偿/回滚需求**；中途失败靠 `store.claim/settle` 幂等台账（平台件），业务级补偿缺失。
- `sessions` 失败账本 `err_ledger/err_streak` 在 `_run_pure.py:finish`（`:466-469`）纯函数内累积，失败轮收尾策略在代码里。

**示例 B1（云同步重试/续传编排；需要 DSL 增加 retry/on-error 或新增补偿路由）**：
```yaml
id: cloud-sync-run
on: []
callable: true
do:
  - call: cloud.sync_plan
    with: {id: {get: input.id}}
    as: plan
  - call: cloud.sync_run
    with: {id: {get: input.id}, prune: {get: input.prune}}
    as: run
    required: true
    # 期望 DSL 扩展：retry: {max: 3, backoff: jittered, on: [provider_error]}
    # 或显式补偿步：
  - when: {get: run.failed}
    do:
      - call: cloud.sync_resume        # 需新增/暴露断点续传路由
        with: {id: {get: input.id}, resume: {get: run.resume}}
expect:
  calls: [cloud.sync_plan, cloud.sync_run, cloud.sync_resume]
  promise: 重试次数、退避、续传入口由需求声明，模块只提供单次能力
```

**示例 B2（结单 effects 失败补偿需求）**：
```yaml
id: ticket-close-compensate
on: [ticket.close_failed]
do:
  - call: tickets.closefin
    with: {rec: {get: event.rec}, verdict: {get: event.verdict}}
    as: closed
  - call: store.write
    with: {module: agent/tickets, path: {get: closed.path}, value: {get: closed.rec}}
  - call: tickets.reopen            # 需新增：结单失败回滚状态
    with: {id: {get: event.id}, reason: {get: event.error}}
expect:
  given: {on: ticket.close_failed, event: {id: T-1, error: "write_failed"}}
  calls: [tickets.closefin, store.write, tickets.reopen]
  promise: 写盘失败时工单回到 open，不留下"已结单但未落盘"的中间态
```

### C. 缺"并发协调"需求：锁/闸门/租约/并发上限沉在模块

**现状证据**：
- 会话并发闸门：`sessions/_spawn`（`agent/sessions/__init__.py:541`，11 支/65 调）、`_reuse`（`:619`）、`_route_ensure`（`:367`），`sessions.active_same_role/blockmark/resume_plan/reuse_target/stuck_plan` 为内部路由。
- 秘书队列活跃集合：`secretary/_route_flush` 中 `_FLUSH_ACTIVE.add/discard`（`agent/secretary/__init__.py:270,303`）进程内并发控制。
- 频道发号并发：`channel/_route_post` 用 `store.next_seq` AtomicAdd（`agent/channel/__init__.py:71-74`）替代"行数+1"。
- 节点租约：`nodes` 模块 + `store.cas/claim/renew`（`platform-routes.yaml` caller=capability）。

**示例 C1（会话派发并发闸门显式化；DSL 无 lock/parallel，需平台锁原语或需求编排）**：
```yaml
id: session-spawn
on: []
callable: true
do:
  - call: store.claim
    with: {module: agent/sessions, bucket: spawn, key: {get: input.ticket}, lease_seconds: 600}
    as: lease
    required: true
  - when: {get: lease.claimed}
    do:
      - call: sessions.spawn
        with: {ticket: {get: input.ticket}, role: {get: input.role}, task: {get: input.task}}
        as: spawn
      - call: store.settle
        with: {module: agent/sessions, bucket: spawn, key: {get: input.ticket}, status: done}
  - when: {get: lease.claimed}
    do:
      - call: sessions.reuse_target      # 已在途则复用，不重复拉起
        with: {ticket: {get: input.ticket}}
expect:
  calls: [store.claim, sessions.spawn, store.settle, sessions.reuse_target]
  promise: 同一工单同角色并发派发由需求的租约+分支决定，模块不内置"要不要拦"
```

### D. 缺"恢复/巡检"需求：后台扫描与自愈是平台入口，无需求编排

**现状证据**：
- `timer.tick` 后台扫描循环由 `timer.start` 拉起（`platform-routes.yaml` caller=internal，`agent_common/api/data/platform-routes.yaml`）；`timer-tick.yaml` 是另一条 12 步需求（含 `timer.plan/record/budget/report` 5 个 timer 路由 + `secretary.push` + 4 次 `runtime.apply` + `demand_engine.run`），二者语义需对齐。
- `store.sweep` 租约过期回收（平台 caller=capability）、`sessions.scan_stuck`（`agent/sessions/__init__.py:293` 注册）、`cloud` 断点续传、`archive` 压缩均为内部/平台驱动。
- `nodes` 心跳/迁移/备份台账（`nodes.heartbeat/reassign/migrations/backup_record`）多为 http-ops/internal。

**示例 D1（僵死会话恢复需求，`foreach` 现状可表达）**：
```yaml
id: session-stuck-recover
on: [timer.tick]
do:
  - call: sessions.scan_stuck
    with: {threshold_s: {lit: 300}}
    as: stuck
  - foreach: {get: stuck.items}
    as: s
    do:
      - call: sessions.resume
        with: {id: {get: s.id}, reason: {lit: stuck_timeout}}
      - call: ops.record
        with: {hook: {get: event.hook}, data: {get: s}}
expect:
  given: {on: timer.tick, event: {hook: timer.tick}}
  calls: [sessions.scan_stuck, sessions.resume, ops.record]
  promise: 巡检阈值、恢复动作、审计落点由需求声明；扫描器只返回候选
```

**示例 D2（租约回收后的人工处置需求）**：
```yaml
id: store-lease-sweep
on: [timer.tick]
do:
  - call: store.sweep
    with: {bucket: {lit: all}, stale_s: {lit: 600}}
    as: swept
  - foreach: {get: swept.orphans}
    as: o
    do:
      - call: ops.record
        with: {hook: {lit: lease_orphan}, data: {get: o}}
      - call: secretary.push
        with: {target: {lit: pm}, text: {get: o.summary}}
expect:
  calls: [store.sweep, ops.record, secretary.push]
  promise: 回收后"通知谁、是否人工介入"由需求决定，平台 sweep 不自行通知
```

### E. 缺"跨模块级联编排"需求：业务级联藏在 handler（最该补）

**现状证据**：
- 结单级联：`tickets/_route_close`（`agent/tickets/__init__.py:549-641`）内部串联 子单守卫→closefin→glob 会话→`runtime.stop`→快照→`archive_transcript`→写工单 effect→删日志 effect→`logs.purge`→`demand:ticket-message` 通知父单。
- 项目删除级联：`projects/_route_remove`（`agent/projects/__init__.py:355`）调 `_purge_tickets`（`:228`，glob+remove_dir）、`_purge_sessions`（`:256`，stop 线程+remove），并经平台清单登记的 `knowledge.purge`/`artifacts.purge` 进程内调用。
- 拆解流水线：`decompose/_route_run`/`_route_register`（`agent/decompose/__init__.py:309`）内部 `parse→promptize→install_parts→register`。

**示例 E1（结单级联显式化，把 handler 内步骤拆成需求）**：
```yaml
id: ticket-close
on: []
callable: true
do:
  - call: tickets.close
    with: {id: {get: input.id}, summary: {get: input.summary}, verdict: {get: input.verdict}}
    as: closed
    required: true
  - call: sessions.stop_by_ticket        # 需暴露/新增：按工单停会话
    with: {ticket: {get: closed.id}}
  - call: tickets.archive_transcript
    with: {rec: {get: closed.rec}, pm: {get: closed.pm_snap}, roles: {get: closed.role_snaps}}
  - call: logs.purge
    with: {paths: {get: closed.session_paths}}
  - call: runtime.apply
    with: {effect: {get: closed.effects}, echo: {get: closed}}
  - call: demand_engine.run
    with: {id: ticket-message, input: {id: {get: closed.parent}, text: {get: closed.child_closed_text}, target: pm}}
expect:
  calls: [tickets.close, sessions.stop_by_ticket, tickets.archive_transcript,
          logs.purge, runtime.apply, demand_engine.run]
  promise: 停会话、归档、删日志、通知父单的顺序与条件在需求树可读；模块只提供单步能力
```
> 现状 `ticket-close.yaml` 只有前两步（`tickets.close` + `runtime.apply`），后四步全部由 `_route_close` 内部决定并以 effects 透传——这是"需求薄、模块厚"最直接的对照。

---

## 四、超级函数 Top 25（产品代码，按函数跨度行数；🔴实测 AST）

> 口径：跨度行 = `end_lineno-lineno+1`（含嵌套函数）；自有行 = 扣除嵌套函数定义跨度；分支 = if/for/while/except/match；调用 = 函数体内 `ast.Call`（不进入嵌套函数）；副作用列来自高置信分类器（`ctx.api.call` 写/通知/状态/锁/外部路由 + 真实 IO），保守口径，动态路由/effects 经第五节人工补证。

| # | 文件:行 | 函数 | 跨度/自有行 | 参数 | 分支 | 调用 | 返回点 | 副作用 | 高置信类别 |
|---:|---|---|---:|---:|---:|---:|---:|:---:|---|
| 1 | agent_common/react/__init__.py:426 | `_route_run` | 426/420 | 2 | 43 | 315 | 2 | 是 | 并发锁（另含 27 次 api 调用/17 路由，见五） |
| 2 | agent_common/http/private/_server.py:78 | `_make_handler` | 408/27 | 1 | 0 | 0 | 1 | 否 | 工厂闭包，自有体仅 27 行（嵌套 handler 另计） |
| 3 | agent/library/private/_pure.py:829 | `stage_transitionp` | 289/215 | 1 | 44 | 170 | 13 | 否 | 纯计算（0 api 调用） |
| 4 | agent/cloud/__init__.py:547 | `_route_sync_run` | 196/196 | 2 | 26 | 126 | 5 | 是 | 重试（另含授权/网络/落盘/审计，见五） |
| 5 | agent_common/demand_engine/private/_engine.py:324 | `screens` | 175/141 | 1 | 30 | 128 | 1 | 否 | 纯计算（视图规格推导） |
| 6 | agent_common/exec/private/_runner.py:182 | `_arun` | 148/121 | 2 | 23 | 63 | 10 | 是 | 并发锁、落盘（子进程执行器，平台件） |
| 7 | agent/sessions/private/_run_pure.py:426 | `finish` | 144/144 | 1 | 30 | 119 | 1 | 否 | 纯计算（0 api 调用，dict→dict 状态变换） |
| 8 | agent/sessions/private/_run_pure.py:847 | `flow_plan` | 125/123 | 1 | 12 | 81 | 4 | 否 | 纯计算 |
| 9 | agent_common/http/private/_server.py:173 | `_api` | 114/114 | 4 | 23 | 73 | 8 | 是 | 外部网络、状态迁移、落盘（HTTP 闸，平台件） |
| 10 | agent_common/boot/private/_graph.py:35 | `plan` | 113/113 | 2 | 20 | 57 | 1 | 否 | 纯计算（装配图推导） |
| 11 | agent/tickets/private/_pure.py:350 | `threadp` | 102/79 | 1 | 7 | 52 | 1 | 否 | 纯计算（消息线程成形） |
| 12 | agent_common/boot/private/_graph.py:150 | `_hook_graph` | 102/102 | 3 | 32 | 69 | 1 | 否 | 纯计算（hook 闭合扫描） |
| 13 | agent/library/private/_pure.py:1327 | `flow_contextp` | 96/96 | 1 | 26 | 107 | 1 | 否 | 纯计算 |
| 14 | agent/tickets/__init__.py:549 | `_route_close` | 93/93 | 2 | 16 | 85 | 5 | 是 | 状态迁移、落盘（另含停会话/归档/通知，见五） |
| 15 | agent/artifacts/__init__.py:139 | `_route_save` | 92/92 | 2 | 9 | 67 | 6 | 是 | 落盘（effects） |
| 16 | agent/decompose/__init__.py:309 | `_route_register` | 92/92 | 2 | 7 | 65 | 8 | 否* | 精分类保守；人工见五（guard+install effects） |
| 17 | agent_common/demand_engine/__init__.py:155 | `_route_resolve` | 92/85 | 2 | 17 | 58 | 2 | 是 | 并发锁（视图依赖解析，引擎内部） |
| 18 | agent/library/private/_pure.py:1235 | `stage_blockp` | 90/90 | 1 | 26 | 107 | 2 | 否 | 纯计算 |
| 19 | agent/knowledge/private/_pure.py:121 | `index` | 85/82 | 1 | 13 | 53 | 1 | 否 | 纯计算 |
| 20 | agent/tickets/__init__.py:450 | `_create` | 83/83 | 2 | 5 | 91 | 5 | 否* | 精分类保守；13 次 api 调用/11 路由，见五 |
| 21 | agent_common/net/private/_client.py:201 | `arequest_stream` | 82/82 | 8 | 16 | 39 | 6 | 是 | 重试（HTTP 客户端，平台能力） |
| 22 | agent/knowledge/__init__.py:63 | `_route_save` | 81/81 | 2 | 4 | 56 | 4 | 是 | 落盘（effects） |
| 23 | agent_common/exec/private/_runner.py:99 | `_bwrap_command` | 81/81 | 2 | 23 | 44 | 15 | 是 | 落盘（命令构造，平台件） |
| 24 | agent/auth/__init__.py:117 | `setup` | 80/30 | 1 | 3 | 14 | 1 | 否 | 装配注册（自有 30 行，其余为嵌套 handler） |
| 25 | agent/decompose/__init__.py:166 | `_route_inspect` | 78/78 | 2 | 6 | 48 | 4 | 否 | 只读检视 |

\* 精分类器只认字面量 `ctx.api.call("路由")` 与真实 IO；`_route_register`/`_create` 的部分调用走动态路由或经 `_write_effect`/helper，故标"否"，人工证据见第五节。

**全量含 agent_test 的 Top 5（🔴实测，测试代码单列）**：`react/_route_run` 426 行；`http/_server.py:_make_handler` 408 行（工厂）；`agent_test/private/test_core.py:2749 test_stage_state_machine` 348 行/221 调用；`library/_pure.py:stage_transitionp` 289 行；`agent_test/private/load_test.py:217 main` 271 行。

**指定大文件核实（🔴实测函数构成）**：

| 文件 | 总行数 | 函数数 | 最大函数 | 判定 |
|---|---:|---:|---|---|
| agent_test/private/test_core.py | 4790 | 224 | `test_stage_state_machine` L2749-3096，348 行/221 调 | **超级测试**（测试组织问题，非产品越界）；多数用例 0 分支、靠大量调用断言 |
| agent/library/private/_pure.py | 1814 | 72 | `stage_transitionp` 289 跨度/215 自有/44 支/170 调/13 返回 | **纯函数大而全**（0 api 调用），可接受但应按状态机/上下文/阻断拆分 |
| agent/sessions/private/_run_pure.py | 971 | 38 | `finish` 144 行/30 支/119 调 | **纯函数**（0 api 调用，dict 变换），可接受但应拆合并/账本/阶段裁决 |
| agent_test/private/test_react_routes.py | 946 | 80 | `call` L55 38 行；最大测试 31 行 | 测试拆分尚可，非超级函数 |
| agent_common/store/private/_panel.py | 926 | 64 | `revision` L338 48 行；`_route_write` 33 行 | 面板方法+路由 handler，单函数不大；文件大是函数多（64 个） |
| agent/tickets/private/_pure.py | 906 | 55 | `threadp` 102 跨度/79 自有 | **纯函数**（消息成形），可接受 |
| agent_common/react/__init__.py | 851 | 25 | `_route_run` 426 行 | **副作用超级函数**（见五） |
| agent/cloud/__init__.py | 828 | 42 | `_route_sync_run` 196 行 | **副作用超级函数**（见五） |
| agent/sessions/__init__.py | 743 | 30 | `_spawn` 76 行 | 副作用 handler（见五） |
| agent/tickets/__init__.py | 740 | 26 | `_route_close` 93 行 / `_create` 83 行 | 副作用 handler（见五） |

---

## 五、职责越界点名（含副作用证据与调用图）

### 5.1 判定边界（先立标准）

- **纯计算大函数（可接受，但应拆分）**：位于 `private/`、入参/返回为数据结构、**无 `ctx.api.call`、无 `open/os/shutil/subprocess/socket` 等 IO**。架构允许"策略下沉模块纯函数"（`ARCHITECTURE.md:138-139`），但单函数 200+ 行、40+ 分支、10+ 返回点会显著提高误改风险，属于**可维护性债务**而非架构违规。
- **有副作用的超级函数（架构违规风险）**：一个函数同时承担 **校验/守卫 + 状态迁移 + 落盘 + 通知 + 重试/等待 + 并发/锁 + 外部进程网络** 中 ≥3 类，或在 handler 内决定"要不要做/存哪/通知谁/重试几次"。架构根规则 2（`ARCHITECTURE.md:6`）："模块不做有政策含义的事：不写日志、不发通知、不直接订阅回调"；二·补二（`:71-81`）："业务写盘一律走 store.* 写路由，由需求 do 树显式编排"。
- **缓解事实（必须公平记录）**：现有 handler 普遍采用"纯函数 helper + `store.claim/settle` 幂等台账 + 返回 `effects` 描述符 + 需求 `runtime.apply` 执行"的模式，写盘并非 handler 直接 `open()`，且 47 条需求声明了 `effects.modules` 白名单。**这是部分治理**；但 handler 仍决定 effects 的内容/顺序/跨模块级联与 `demand` 效果，需求层只透传，故"业务决策在数据里"只实现了一半。

### 5.2 副作用超级函数点名（🔴实测 AST + 📖代码评审）

| file:line | 函数（行数/分支/调用） | 职责清单 | 关键副作用证据（file:line / 调用图） | 判定 |
|---|---|---|---|---|
| `agent/tickets/__init__.py:549` | `_route_close`（93/16/85） | 校验守卫 + 状态迁移 + 会话生命周期 + 归档 + 落盘 + 删除 + 通知 | 子单守卫 `:565-574`；verdict 校验 `:576-579`；`tickets.closefin` 状态迁移 `:581`；`ctx.runtime.stop(sid)` `:600`；`tickets.archive_transcript` `:621`；写工单 effect `:624-626`；删日志 effect `:629-630`；`logs.purge` `:631`；追加 `kind:demand` 触发 `ticket-message` 通知父单 `:636-639`。绑定需求 `ticket-close.yaml` 仅 `tickets.close`+`runtime.apply` 两步 | **最典型越界**：级联顺序、删日志、通知父单均在代码决定 |
| `agent/cloud/__init__.py:547` | `_route_sync_run`（196/26/126） | 授权 + 校验 + 重试/等待 + 网络 + 断点状态机 + 落盘 + 审计 | `_pure.authorize` `:551`；`_revalidate_endpoint` `:567`；`while attempts<max_attempts` 重试 `:616`；`backoff_jittered`+`clock.sleep` `:636-639`；`provider.put/delete` `:619,654`；resume 状态读写 `:587-607,630`；`_resume_write_effect` `:630`；审计 effects `:564,569,577`。`cloud-sync-run` 需求 1 步 | **越界（政策型）**：重试/退避/续传/删除策略在模块，DSL 无 retry/wait |
| `agent_common/react/__init__.py:426` | `_route_run`（426/43/315） | 循环控制 + LLM 编排 + 工具派发 + 业务状态迁移 + 检查点 + 归档 + 账本 | `while not(cap or done or looped)` `:523`；`runtime.acall("llm-chat")` `:537`；27 次 `ctx.api.call`/17 路由（callgraph 实测），含 `library.stage_transition`（业务状态）、`store.read_text`、`react.*` 14 个内部路由；`asyncio.gather` `:716`；wire 归档 `_archive_wire@585`；session.update `:731` | **结构性超级函数**：DSL 无循环，ReAct 闭环必须在模块；但应拆为 loop/tool-dispatch/checkpoint/finalize，且业务状态迁移不应由引擎直接调 |
| `agent/projects/__init__.py:355` | `_route_remove`（约 54 行；内部边 9） | 项目守卫 + 工单清扫 + 会话回收 + 知识/交付件 purge + 落盘 | `_purge_tickets` `:228-253`（glob+`remove_dir` effects）；`_purge_sessions` `:256-279`（stop 线程+remove）；`knowledge.purge`/`artifacts.purge` 经平台清单 caller=projects-capability 进程内调用（`platform-routes.yaml`）；`_route_remove` 内组装 effects | **越界（破坏性级联）**：删除范围与顺序在 handler，需求 `projects-remove` 仅透传 |
| `agent/projects/__init__.py:409` | `_route_rename`（内部边 9） | 查重 + 迁档 + 工单引用改挂 + 落盘 | callgraph 实测 9 次 api 边；`projects.renamed/rooted/conflict/missing` 内部路由；effects 改挂工单引用 | 中度越界：引用改挂策略在模块 |
| `agent/sessions/__init__.py:541` | `_spawn`（76/11/65） | 角色守卫 + 幂等租约 + 会话构造 + 落盘 + 派发 | `_role_guard` `:549`；`store.claim`/`settle`（callgraph）；`records.append` `:562`；`ctx.api.call` `:581`；`_reuse` `:619` 复用判定 | 中度：并发/复用政策在模块；claim/settle 是平台原语（部分治理） |
| `agent/tickets/__init__.py:450` | `_create`（83/5/91）+ `_route_create:385`（44/6/40） | 校验 + 项目守卫 + 发号 + 造档 + 冲突检查 + PM spawn 规格 + 幂等 | `tickets.validate_project` `:454`；`_pure.guard_create` `:470`；`store.next_seq` `:485`；`tickets.newid/build` `:487-496`；`store.exists` 冲突 `:497`；PM spawn 规格 `:512-519`；write effect `:530-531`；外层 `_route_create` claim/settle/ghost 重建 `:397-427` | 中度：已拆 `_route_create`（幂等）/`_create`（造档），但 `_create` 仍 13 次 api 调用/11 路由，校验与造档可进一步拆纯函数+需求步 |
| `agent/decompose/__init__.py:309` | `_route_register`（92/7/65） | 守卫 + 阶段契约 + 安装 effects + 落盘 | `_pure.register_guard` `:342`；`library.stage_contract` `:368`；`decompose.install_parts` `:376`；`append` effects `:396`；`clock.now` | 中度：安装流水线在 handler；`decompose-run/install` 需求仅 1-2 步 |
| `agent/secretary/__init__.py:249` | `_route_flush`（63/6/36） | 项目守卫 + 批量认领 + 状态迁移 + 落盘 | `_guard_project` `:252`；`store.claim` `:261`；`_pure.claim_batch` `:266`；`_FLUSH_ACTIVE` 内存集合 `:270,303`；`_write_effect` `:311` | 中度：并发活跃集合与批次策略在模块 |
| `agent/channel/__init__.py:54` | `_route_post`（46/5/49） | 幂等 + 发号 + 成形 + 落盘 effect + 事件 emit + 结算 | `store.claim` `:57`；`store.next_seq` `:71`；`channel.make` `:75`；append_text effect `:82-84`；`logs.record` `:85`；`ctx.hooks.emit("channel.posted")` `:92`；`store.settle` `:95` | 轻度：多为平台原语组合，emit 是架构允许的 hook 点派发；但 `logs.record` 与 effect 内容仍在 handler |
| `agent/auth/__init__.py:206` | `_route_login`（48/—/7 api） | 限流 + 摘要比对 + 会话签发 + 落盘 | `_guard_check` `:209`；`config.get` `:213`；`codec.digest` `:215`；`auth.credentials_ok` `:218`；`_throttle_mutate` CAS `:224,233`；`auth.build_session` `:245`；write effect `:251-252` | 轻度：安全闭环紧凑、fail-closed，属平台鉴权能力；限流政策在模块但合理 |
| `agent_common/exec/private/_runner.py:182` | `_arun`（148/23/63） | 子进程 + 锁 + 状态 + 落盘 | `asyncio.create_subprocess_exec` `:226`；`asyncio.gather` `:290`；`asyncio.wait_for` `:305`；`job.close/assign`；`mkdir`/`proc.stdin.write` `:203,247` | 平台执行器（exec 模块，internal），职责集中但属基础设施，可接受但应拆进程生命周期 |
| `agent_common/http/private/_server.py:173` | `_api`（114/23/73） | HTTP 闸 + 路由分发 + runtime.apply | `runtime.apply` 调用（callgraph）；`urllib.parse`；SSE/静态分发 | 平台入口，合理 |

**调用图佐证（🔴实测 `analyze_callgraph.py`，产品内 511 条静态 api 边）**：

- 产品内 api 调用边 Top 函数：`react/_route_run` 27、`tickets/_create` 13、`artifacts/_route_save` 10、`projects/_route_toggle` 10、`sessions/_spawn` 10、`tickets/_route_close` 10、`knowledge/_route_save` 9、`projects/_route_remove` 9、`projects/_route_rename` 9、`channel/_route_post` 8、`auth/_route_login` 7、`decompose/_route_run` 7。
- 内部编排密度最高的路由：`store.read` 产品内 83 处（需求 96 次）、`clock.now` 55（17）、`config.get` 43（44）、`codec.digest` 25（**需求 0 次**）、`store.id` 21、`codec.json_decode` 14（需求 0）、`store.settle` 9（需求 0）、`codec.nonce` 8（需求 0）、`clock.sleep` 8（需求 0）、`store.next_seq` 6（需求 0）、`net.request` 6（需求 0）、`host.env` 6（需求 0）。这些"需求零直调、产品内高频"的路由正是下沉的能力原语/内部编排。
- 纯计算反证：`sessions/private/_run_pure.py:426 finish` 与 `library/private/_pure.py:829 stage_transitionp` 的产品内 `ctx.api.call` 边数为 **0**（callgraph 实测），证明 `private/_pure.py` 层确实是纯函数，副作用集中在 `__init__.py` handler。

### 5.3 注册台账的灰色地带（📖代码评审 + 🔴实测）

- **12 条 `react.*` 纯函数注册为对外路由但仅模块内调用**（`react.args/assistant/attach_protocol/checkpoint/classify_tool/context_view/extract_json/parse_final/schemas/strip_fence/toolmsg/toolnames`，见 `registry.json` matrix react 缺口）。`ARCHITECTURE.md:64` 铁律："只被模块内部进程内直接调用的纯函数不是 API，不得注册到注册表；保留为模块私有函数即可。" 现状靠 `capability-routes.yaml` 把它们并入 `react.run` 的内部 calls 而通过门禁，但**注册形态与铁律字面冲突**（它们是 external 路由，`ctx.api.routes()` 可见）。同类还有 `codec.*` 6 条、`decompose.*` 4 条、`host.*` 4 条、`auth.*` 4 条、`channel.*` 4 条等：共 78 条对外路由需求零直调且非平台，其中 68 条在产品内有字面量调用边，另 10 条无字面量调用点（疑动态路由或仅测试直调，需人工核）。建议：纯内部 helper 改为模块私有函数/面板方法，只保留真正跨模块/HTTP 的路由注册；若确需经注册表进程内调用，应统一标 `internal=True` 并登记平台清单（参照 `sessions.archive_read` 与 `store.claim` 的做法）。
- **`sessions.archive_search`（`agent/sessions/__init__.py:290`，internal=True）未登记 platform/capability 清单**：门禁因 `routes()` 过滤 internal 而不红，但与 `ARCHITECTURE.md:66-69`"任何对外暴露的已注册 API 都必须对应需求或平台清单"的台账精神不一致，建议补登记或改私有。
- **文档漂移**：`ARCHITECTURE.md:138-140` 称需求语言"没有 let/fail/运算符/分支/循环"，但 `_lang.py:1-10` 与 `_run_list` 已实现 `when`/`foreach`（🔴实测，全库 2/3 条需求使用）；`eval_expr` 仍拒绝运算符（`_lang.py` 内 `raise ValueError("需求层不支持运算符")`）。文档需更新为"显式 when/foreach 已支持，运算符/重试/并发仍禁止"。

---

## 六、建议（拆函数 / 补需求 / 改 DSL 三方向，含优先级）

### 方向一：拆函数（低成本、高收益，先做）——优先级 P0/P1

1. **P0 拆 `tickets/_route_close`（`agent/tickets/__init__.py:549`）**：按"守卫校验 / 状态迁移（closefin）/ 会话回收（runtime.stop+快照）/  transcript 归档 / 日志清理 / 父单通知"切成 6 个单职责函数；handler 只做顺序组装与 effects 汇总。拆完后每段可独立 UT，也为方向二的需求化铺路。
2. **P0 拆 `cloud/_route_sync_run`（`agent/cloud/__init__.py:547`）**：把"重试退避循环"（`:616-641,652-666`）、"断点续传状态机"（`:587-607`）、"远端上传/删除"、"审计 effects"分离；重试策略参数（max_attempts/backoff）改为显式入参/配置，避免策略硬编码在函数体。
3. **P1 拆 `react/_route_run`（`agent_common/react/__init__.py:426`）**：拆为 `run_loop`（while 轮次/取消/空转裁决）、`dispatch_tool`（工具执行与回填）、`checkpoint`（`:397` 已有雏形）、`finalize`（wire 归档/账本/阶段）；426 行/43 支/315 调是产品代码最大复杂度源。
4. **P1 拆纯计算大函数**（不改变架构归属，仅降复杂度）：`library/stage_transitionp`（289 行/44 支/13 返回）、`sessions/finish`（144 行/30 支）、`demand_engine/screens`（175 行/30 支）、`sessions/flow_plan`（125 行）、`boot/_hook_graph`（102 行/32 支）。这些零 IO，拆分风险低，建议按"状态机迁移 / 上下文装配 / 校验"切分并补分支覆盖。
5. **P2 测试组织**：`test_core.py` 4790 行/224 函数按域拆分（阶段状态机、react 上下文、decompose E2E、鉴权等），最大用例 348 行拆成 setup/断言 helper；不影响产品门禁。

### 方向二：补需求（把藏在 handler 的政策决策上移到 do 树）——优先级 P1/P2

1. **P1 先补"结单级联"需求**（第三节 E1）：把 `_route_close` 内的停会话、归档、删日志、父单通知拆成需求步骤，`ticket-close.yaml` 从 2 步扩为显式编排；handler 退化为单步能力。同步在 `effects` 白名单里保留模块级授权（现状已有 `agent/logs:[write,remove]`、`agent/tickets:[write]`、`demands:[ticket-message]`）。
2. **P1 补校验需求**（第三节 A）：`asr.validate`、`tickets.validate_project`/`guard_create`、`cloud.authorize` 从 handler 内部调用上移为需求前置步（DSL 现状 `when` 即可表达，无需改引擎）。
3. **P2 补恢复/巡检需求**（第三节 D）：`session-stuck-recover`（`foreach` 已可用）、`store-lease-sweep`、`cloud-sync-resume` 把后台扫描/自愈的"阈值、动作、通知"写成需求；平台 `timer.tick`/`store.sweep` 只做触发与原语。
4. **P2 补并发协调需求**（第三节 C）：会话派发租约、秘书批次、节点租约的"抢锁/复用/结算"用 `store.claim/settle` + `when` 显式编排；模块只提供原子原语，不内置"要不要拦"。
5. **P2 补异常补偿需求**（第三节 B）：结单/建单/云同步的失败补偿（reopen、resume、orphan 通知）以 `on: <point>.failed` 挂点需求表达；先在 `ticket-close`/`cloud-sync-run` 两个高风险流程试点。
6. **配套台账清理**：把 68 条"对外但仅内部调用"的纯函数路由改为 `internal=True` 或私有函数；补登 `sessions.archive_search` 到平台/能力清单；消除 `react.*` 等注册形态与 `ARCHITECTURE.md:64` 的冲突。

### 方向三：改 DSL（补表达力，支撑方向二）——优先级 P2（谨慎，先量化收益）

1. **P2 评估新增 `retry`/`on-error` 语句**：当前重试/退避/等待只能下沉 Python（cloud、net、exec 均有 while+sleep/backoff）。若方向二的补偿需求大量出现，可在 `_lang.py` 增加受限 `retry:{max,backoff}` 与 `catch` 块（仍禁止通用运算符/任意循环），并由引擎统一执行与记账，避免每个 handler 各写一套重试。
2. **P2 评估 `parallel`/`lock` 原语**：并发协调（会话派发、秘书 flush、节点租约）目前靠模块内锁与 `store.cas/claim`；若需求层要显式编排，需要引擎提供 `parallel`（受限扇出）与 `lock`（基于 `store.claim` 的需求级租约）语句，否则方向二的 C 类只能停留在示意。
3. **P3 文档对齐**：更新 `ARCHITECTURE.md:136-140`，如实记录 `when/foreach` 已支持、运算符仍禁止；明确"effects 描述符 + runtime.apply"与二·补二"store.* 显式编排"的关系（建议在架构文档中把 effects 模式正式列为第二种受治理写盘通道，并说明白名单与 runtime.apply 的授权边界）。
4. **P3 门禁增强**：在 `test_core.py` 增加"职责混合"静态闸（AST 级：handler 同时出现写路由/通知路由/重试循环/状态迁移调用即告警或要求登记），把本次人工评审的口径固化为可复现检查，避免超级 handler 再次全绿。

### 优先级总览

| 方向 | 先做 | 后做 |
|---|---|---|
| 拆函数 | P0：`tickets/_route_close`、`cloud/_route_sync_run` | P1：`react/_route_run`、纯计算大函数；P2：测试拆分 |
| 补需求 | P1：结单级联、校验前置 | P2：恢复巡检、并发、补偿；台账清理 |
| 改 DSL | P2：retry/catch、parallel/lock 评估（先试点再扩） | P3：文档对齐、职责混合门禁 |

---

## 附：复现方式

```bash
cd /home/user/Doubao/chats/38457916648857602/artifacts/review/scripts
python3 analyze_demands.py     # 需求树步数/路由/前缀统计 → out/demands.json
python3 analyze_registry.py    # 注册路由 AST 提取 + 平台/能力比对 → out/registry.json
python3 analyze_functions.py   # 函数 AST 指标 + 副作用分类 → out/functions.json
python3 analyze_callgraph.py    # 产品内 ctx.api.call 边 → out/callgraph.json
```

- 全程只读仓库；未运行 `test_start.py`/全量门禁/测试（基线由他人并行运行）。
- 静态提取的已知局限：① 动态路由首参（变量/helper 返回）不展开，计入 `unresolved`（本次为 0 个真实未解析，仅 `api/__init__.py` 转发包装函数 1 个，已归类 forwarder）；② 副作用分类器为高置信保守口径，动态路由与 effects 经人工读码补证（第五节）；③ 调用图为简单名近似，同名方法/跨模块调用会合并，仅作佐证。
