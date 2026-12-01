# AI_NEW 项目总览（面向接手者·修订版）

事实源：`/opt/ai_new`，基线 commit `56c86be276fa2a7fda222c5b8f7fa832e4183059`（实测命令 `git log -1 --format=%H`，输出即该 40 位哈希；同命令换 `--format=%h %s` 得 `56c86be276 test(store): 绝对路径按真实盘符构造，消除跨盘 CI 误判`）。本文所有结论均回到仓库文件复核，未直接抄写知识库。

## 3 分钟上手

按这个顺序读：① 先跑 `python3 test_start.py --only structure` 看结构契约、`python3 scripts/gates.py --only L0` 看静态门禁（入口见 §四）；② 再读 `agent_start.py` 前 8 行，原文「进程入口只做一件事 —— 把装配交给组合根，然后等它返回退出码」（`agent_start.py:3`）；③ 接着读 `ARCHITECTURE.md:5-7` 三条根规则，原文「1. **能力在模块里，业务在数据里。**」；④ 最后挑一条需求读，如 `ticket-create.yaml` 的 `do` 树（§2.1），对照 §1.1 目录总貌。四条串起来就是「业务在数据里、装配在组合根」的全貌。

---

## 一、仓库结构与模块职责

### 1.1 目录总貌（证据：`ARCHITECTURE.md` 第 9-18 行；`ls /opt/ai_new` 实测输出）

`ARCHITECTURE.md:9` 是标题行 `## 一、目录：两个入口、三个组`，紧跟第 11-18 行是代码块，逐行列出了两个入口与三个组；`ARCHITECTURE.md:25-26` 原文「- 根目录**只有两个脚本**，没有第三个特殊目录：没有 kernel、没有 `tools/`、没有 `data/`、没有 `web/`、没有垃圾桶。」

```
agent_start.py          跑系统
test_start.py           跑验收（静态检查 + 可选 --smoke 真的执行 agent_start.py）
ai_new/modules/
  agent_common/         公共能力：配置、存储、通信、日志、需求引擎
  agent/                业务能力：知识、交付件、岗位库、会话、工单…
  agent_test/           评审者：验什么、怎么验（和系统同构的模块）
scripts/                门禁、生成、测试 runner（如 gates.py、run_tests.py、gen_docs.py）
docs/                   架构说明、测试分层、交接与报告
```

实测 `ls /opt/ai_new` 输出为：`agent_start.py`、`ai_new`、`ARCHITECTURE.md`、`AUDIT-2026-11-21.md`、`certs`、`docs`、`IDEMPOTENCY.md`、`install_skill.md`、`README.md`、`ROADMAP.md`、`scripts`、`test_start.py`。与 `ARCHITECTURE.md:25-26` 一致：源码仓库根没有 `tests/`、`tools/`、根级 `web/`、根级 `data/`。

### 1.2 三个组各自能放什么

- **`ai_new/modules/agent_common/`（公共能力）**：只放与业务无关的基础设施能力。实测目录（`ls ai_new/modules/agent_common`）含 `api archive boot clock codec config demand_engine exec graph hooks host http llm net ops plat react runtime scope store tools trace`。判断口径原文见 `ARCHITECTURE.md:15`「  agent_common/         公共能力：配置、存储、通信、日志、需求引擎」——需求引擎在 `agent_common/demand_engine`，装配组合根在 `agent_common/boot`（证据：`agent_start.py:4` 原文「真正的装配、顺序推导、启动都在 ai_new/modules/agent_common/boot/private/_boot.py」）。
- **`ai_new/modules/agent/`（业务能力）**：放具体业务，实测模块含 `artifacts auth channel cloud decompose health knowledge library logs nodes projects sandbox secretary sessions tickets timer todos web asr`（证据：`ls ai_new/modules/agent`）。业务语义归拥有它的模块，各自带 `data/`（`ARCHITECTURE.md:20-22` 原文「每个模块**自带 `data/`**」）：岗位库在 `agent/library/data/seed.yaml`，工单在 `agent/tickets/data/`，PM 提示词在 `agent/sessions/data/prompts/pm.md`。
- **`ai_new/modules/agent_test/`（评审者）**：只放“验什么、怎么验”。实测结构为 `data/`、`__init__.py`、`private/`（证据：`ls ai_new/modules/agent_test`）；验收清单在 `agent_test/data/checks.yaml`（如第 207 行 `id: idempotent-ticket-create`、`demands: - ticket-create`），私有实现在 `agent_test/private/`（`scripts/run_tests.py:30` 定义 `TESTDIR = ROOT / "ai_new" / "modules" / "agent_test" / "private"`）。边界原文 `ARCHITECTURE.md:29-30`「`agent_test` 是模块，不是"外部测试目录"：它有自己的清单（`data/checks.yaml`）、自己的私有实现，和别的模块同构」。

### 1.3 谁不能 import 谁

- **模块之间不 import**：运行时唯一通道是 `ctx.api.call("module.fn", payload, caller=...)`。证据：`ARCHITECTURE.md:40` 原文「- **模块之间不 import**：运行时唯一通道是 `ctx.api.call("module.fn", payload, caller=...)`。」；紧接 `ARCHITECTURE.md:41-43` 说明调用方身份由注册表判定，「未登记的跨模块直调在 `api.internal_call_mode=enforce` 下直接拒」。
- **单向可见：`agent_test` 可以 import 运行时模块，运行时模块不能反向 import**。证据：`ARCHITECTURE.md:46-47` 原文「- **单向可见**：审计者可以看被审计对象，反过来不行。所以 `agent_test` 可以 import 运行时模块，」+「运行时模块却连自己的兄弟都不许 import。」`agent_start.py:20` 在桩模式下 `from ai_new.modules.agent_test.private import stub_llm`，而生产 `agent` 模块并不 import 审计者——`agent_start.py:8` 原文「桩实现归测试侧（agent_test），组合根与生产模块不感知桩的存在」。
- **组不是层级特权，只是装配单位**。证据：`ARCHITECTURE.md:27-28` 原文「- **组不是层级特权**：组只是"装配单位"，同一个扫描器、同一套规则；`data/profiles.yaml` 决定哪个入口装哪些组（`agent` 只装 common + agent，`agent_test` 只在验收时跑）。」数据落地在 `ai_new/modules/agent_common/boot/data/profiles.yaml`（全文 10 行）。`agent_test` 不在生产装配里，不是因为它“低一等”，而是 profile 没写它。
- **存量例外要登记**：业务模块间仍存在的直调必须在台账登记（证据：`ai_new/modules/agent_common/api/data/internal-calls.yaml:1` 注释「业务模块跨模块直调台账（技术债）」，下方逐条登记 `caller: artifacts → clock/codec/config/store`）。

---

## 二、核心数据流：demand → role → session → ticket

### 2.1 demand（需求即契约）

- **落盘位置**：`ai_new/modules/agent_common/demand_engine/data/demands/*.yaml`，实测 203 个需求文件（证据：`ls .../demands | wc -l` 输出 203）。
- **谁编排谁**：需求引擎 `agent_common/demand_engine` 读取需求 YAML，按 `do` 语句树逐句执行 `call`。需求文件自带 `do`（执行树）、`expect`（given/calls/payload/promise，供验收断言）与 `effects`（声明会写哪个模块）。
- **样例证据（8 步 do 树）**：`ai_new/modules/agent_common/demand_engine/data/demands/ticket-create.yaml`，实测 `grep -n 'call:\|do:\|when:'` 命中行号 17(`do:`)、18(`call: tickets.create`)、40(`call: runtime.apply`)、48(`when:` 判 `out.spawn`)、50(`do:`)、51(`call: demand_engine.run`)、59(`call: clock.now`)、61(`call: tickets.bindpm`)、73(`call: runtime.apply`)、86(`call: tickets.view`)、91(`call: runtime.apply`，内含 95 `lit: dispatch` / 97 `lit: session-run`)。即 `do` 树依次为：**① tickets.create → ② runtime.apply(写单) → ③ demand_engine.run(session-spawn) → ④ clock.now → ⑤ tickets.bindpm → ⑥ runtime.apply(落盘) → ⑦ tickets.view → ⑧ runtime.apply(dispatch session-run)**；第 114-120 行 `expect.calls` 按同一顺序重复一遍（`runtime.apply / demand_engine.run / tickets.bindpm / runtime.apply / tickets.view / runtime.apply`），可交叉核对。`effects` 在第 9-12 行：`agent/tickets: [write]`、`agent/logs: [write]`、`demands: [session-spawn, session-run]`。

### 2.2 role（岗位/角色）

- **落盘位置**：岗位唯一事实源 `ai_new/modules/agent/library/data/seed.yaml`；`roles.yaml`、`flows.yaml` 是脚本派生的镜像（证据：`ls ai_new/modules/agent/library/data` 同时存在 `seed.yaml`、`roles.yaml`、`flows.yaml`、`skills.yaml`；派生脚本 `scripts/sync_library_mirror.py`）。岗位提示词正文在 `ai_new/modules/agent/library/data/prompts/roles/*.md`（实测含 `architect.md developer.md reviewer.md ops.md tester-api.md` 等）。
- **谁编排谁**：需求通过 `ticket-role-spawn` / `ticket-role-task`（证据：`.../demands/ticket-role-spawn.yaml`、`ticket-role-task.yaml` 存在）拉起角色会话；角色库模块 `agent/library` 提供“岗位是什么、必须做什么、禁止什么”的数据定义，不由代码写死。

### 2.3 session（会话）

- **落盘位置**：会话数据目录 `ai_new/modules/agent/sessions/data/`，含 `sessions/`、`prompts/`、`session-tools.yaml`、`api.yaml`、`messages.yaml`（证据：`ls ai_new/modules/agent/sessions/data`）。PM 提示词是数据文件 `agent/sessions/data/prompts/pm.md`。
- **谁编排谁**：会话由需求显式拉起与驱动——`session-spawn`（证据：`.../demands/session-spawn.yaml:1` `id: session-spawn`）负责创建，`session-run` 负责推进；`ticket-create.yaml:51` 用 `demand_engine.run` 拿回 `pm.result.id`，再用 `:91-97` 的 `runtime.apply({kind: dispatch, id: session-run, key: pm.result.id})` 异步派发首轮。会话模块本身不决定“要不要开”，只提供能力。

### 2.4 ticket（工单）

- **落盘位置**：工单模块数据在 `ai_new/modules/agent/tickets/data/`（实测 `ls` 输出 `api.yaml idem messages.yaml projects tickets`），单档路径 `projects/<project>/tickets/<ticket-id>/ticket.yaml`（证据：`ls ai_new/modules/agent/tickets/data/projects/ai-agent/tickets` 实测有 `T-20261127-0001`、`T-20261128-0001`、`T-20261128-0002`、`T-20261128-0003`、`T-20261129-0001`、`T-20261201-0001`、`T-20261201-0002`；单目录内为 `ticket.yaml` 与 `ticket.yaml.cas.lock`）。消息模板在 `tickets/data/messages.yaml`，幂等键目录在 `tickets/data/idem`。
- **谁编排谁**：`tickets.create` 只负责造档并返回 `rec`、`path`、`effects`、`spawn` 规格；落盘由需求里的 `runtime.apply({kind: write, module: agent/tickets, path: out.path})` 执行；挂接 PM 由 `tickets.bindpm` 完成。`ticket-create.yaml:3` 描述原文「建单能力只造档并给出 spawn 规格；会话由 session-spawn 需求显式拉起，挂接与派发都是需求步骤」。
- **交付件与工单分离**：交付件走 `artifacts.*` 需求（证据：`.../demands/artifacts-write.yaml`、`artifacts-read.yaml`、`artifacts-index.yaml`），源码不在 artifact 层。

### 2.5 一条端到端串联证据（与 §2.1 的 8 步 do 树逐步对齐）

`HTTP 建单 → demand ticket-create`，8 步与 §2.1 同序同名：

| 步 | do 树节点（`ticket-create.yaml` 实测行号） | 端到端动作 |
|---|---|---|
| ① | 18 `tickets.create` | 造档 + 产 `effects`/`spawn` 规格，自身不写盘 |
| ② | 40 `runtime.apply`（`effect: out.effects`） | 写 `projects/<p>/tickets/<id>/ticket.yaml` |
| ③ | 51 `demand_engine.run(session-spawn)` | 建 PM 会话，回填 `pm.result.id` |
| ④ | 59 `clock.now` | 取绑定时间戳 |
| ⑤ | 61 `tickets.bindpm` | 把 PM 会话挂到工单 |
| ⑥ | 73 `runtime.apply` | 落盘绑定结果（同单第二次写） |
| ⑦ | 86 `tickets.view` | 组装返回视图 |
| ⑧ | 91 `runtime.apply`（95 `dispatch` / 97 `session-run`） | 异步派发会话首轮 |

随后验收在 `agent_test/data/checks.yaml` 用 `idempotent-ticket-create` 断言“同项目同标题同目标重投复用原单”。

证据链：需求 `ai_new/modules/agent_common/demand_engine/data/demands/ticket-create.yaml`（`do` 第 17-97 行、`expect.calls` 第 114-120 行）→ 用例 `ai_new/modules/agent_test/data/checks.yaml:207-210` 的 `idempotent-ticket-create` 与 `reject-without-orphan`（均 `demands: - ticket-create`）→ 数据落点 `ai_new/modules/agent/tickets/data/projects/ai-agent/tickets/T-20261127-0001/ticket.yaml`。

---

## 三、架构哲学与项目风格

**行号口径（B3/B4 可复现）**：本节所有 `ARCHITECTURE.md:X` 均出自命令 `sed -n '1,70p' ARCHITECTURE.md | cat -n`（`cat -n` 从 1 起编号，故输出左列即文件真实行号）；核验者可任取一条用 `sed -n 'Xp' ARCHITECTURE.md` 单独复跑。本节只引用 1-70 行内已实测的行。

1. **中央集权 / 单一组合根**：进程入口不做业务，只把装配交给组合根。证据：`agent_start.py:3` 原文「进程入口只做一件事 —— 把装配交给组合根，然后等它返回退出码」；`agent_start.py:4` 指向 `agent_common/boot/private/_boot.py`；装哪些组由 `ai_new/modules/agent_common/boot/data/profiles.yaml` 集中决定，`ARCHITECTURE.md:27-28` 原文「组只是"装配单位"，同一个扫描器、同一套规则；`data/profiles.yaml` 决定哪个入口装哪些组」。
2. **模块与业务分离（能力在模块里，业务在数据里）**：代码里不放提示词、角色种子、业务文案。证据：根规则原文 `ARCHITECTURE.md:5`「1. **能力在模块里，业务在数据里。**」；`ARCHITECTURE.md:20-22` 说明每个模块自带 `data/`；落地物为角色提示词 `agent/library/data/prompts/roles/*.md`、PM 提示词 `agent/sessions/data/prompts/pm.md`、工单消息模板 `agent/tickets/data/messages.yaml`；业务分支用顺序 `call` 表达（`ticket-create.yaml` 全程只有第 48 行一处 `when`）。
3. **纯函数优先**：输入数据、输出形状，不读盘、不取时间、不调服务；取数与写盘在需求或模块边界完成。证据分两段：`ARCHITECTURE.md:60` 分类表行原文「| **模块私有，不注册** | 只在模块内部进程内直调的纯函数/面板方法 | 留在 `private/` 或模块面板，**不进注册表** |」；`ARCHITECTURE.md:64` 铁律行原文「- **只被模块内部进程内直接调用的纯函数不是 API**，不得注册到注册表；保留为模块私有函数即可。」（62 行是「铁律：」标题，63 行空行；**原稿写“58-62 行附近”不成立**：58 行是「需求编排的业务能力」、59 行是「平台入口」，正文命中在 60 与 64 行）。运行时副作用收口到 `store.*` / `runtime.apply`：`ticket-create.yaml:59` 由 `clock.now` 取时间，`:40/:73/:91` 由 `runtime.apply` 写盘，`tickets.create` 自己不写文件。
4. **需求显性化（demand 即契约）**：每条需求自带 `do` 与 `expect`，并被 `agent_test/data/checks.yaml` 点名；注册路由必须落在需求 `do` 树或平台清单内。铁律原文 `ARCHITECTURE.md:65-67`「- **任何对外暴露的已注册 API 都必须对应至少一条需求编排**；……注册路由 ∈ 需求 do 树 ∪ 平台清单，多出一条即红。」证据：`ticket-create.yaml:114-120` 的 `expect.calls` 完整列出 8 次 `calls`；`checks.yaml:207-214` 把 `ticket-create` 钉在 E2E 用例上。
5. **平台差异收口适配层**：平台/环境差异集中在 `agent_common/plat`、`agent_common/host`、`agent_common/net`、`agent_common/http`，业务与需求层不直接碰 OS 差异（证据：`ls ai_new/modules/agent_common` 中的 `plat`、`host`、`net`、`http` 目录）；演示/自测的桩差异只收口在外壳 `agent_start.py` 的 `_maybe_start_stub()`（第 18-30 行，docstring 原文「桩策略是演示装配参数，集中在外壳这里声明。」，配合 `agent_start.py:8`「组合根与生产模块不感知桩的存在」）。
6. **结构性事情可静态审计**：装配顺序、业务接线、点击状态机都能从数据文件读出。证据：`ARCHITECTURE.md:7` 根规则三原文「3. **结构性的事情都能静态读出来**：装配顺序、业务接线、通信通道，不靠约定和记忆。」；点击状态机在 `demand_engine/data/console.yaml` 与 `view-*.yaml`（实测 `demands` 目录下有 `console-chrome.yaml`、`console-shell.yaml`、`view-tickets.yaml`、`view-ticket-thread.yaml`）。

---

## 四、常用入口与验证命令

| 入口 | 干什么 | 怎么跑 | 证据路径 |
| --- | --- | --- | --- |
| `agent_start.py` | 起系统：装配全交组合根，然后把它的退出码返回 | `python agent_start.py`；桩模式 `AI_NEW_STUB=1 python agent_start.py` | `agent_start.py:1` docstring、`:3-4` 装配说明、`:34-44` `main()` |
| `test_start.py` | 跑验收：静态检查 + 可选 `--smoke` 真的执行 `agent_start.py` | `python test_start.py`；`python test_start.py --only structure`；`python test_start.py --only structure\|assembly\|language\|transport\|behaviour --smoke` | `test_start.py:1` docstring 的 `--only` 取值集合、`:8-10` `--smoke` 行为；清单文件名见下方“未找到项” |
| `scripts/run_tests.py` | 本地全量巡检：按测试模块分发到多进程，每片独立 `AI_NEW_DATA` 隔离 | `python scripts/run_tests.py --jobs 4`；`python scripts/run_tests.py --jobs 8 --modules test_core,test_api`；`python scripts/run_tests.py --jobs 4 --json-out run.json` | `scripts/run_tests.py:9-13` 用法块；`:30` `TESTDIR` 指向 `agent_test/private` |
| `scripts/gates.py` | 分层防护统一入口（L0 静态/L1 单元/L2 契约/L3 E2E/L4 韧性/L6 黑盒/L7 运维） | `python3 scripts/gates.py --only L0,L1,L2`；`--json` 出机读；`--timeout N` 设超时 | `scripts/gates.py:2` 用法、`:5-14` 分层口径、`:37-45` `LAYERS` 列表 |
| CI（GitHub Actions） | 代码-文档同步、控件/文案/视图/接线/生命周期/死代码等门禁 + 全量用例 + 覆盖率 + UI 回归 | workflow `ci` 触发；关键步骤 `python3 scripts/gate_docsync.py`、`python3 scripts/run_tests.py --jobs 2 --coverage`、`python3 scripts/gate_coverage.py --data-file /tmp/hivecov/.coverage`、`python3 scripts/verify_ui.py`、`python3 scripts/gates.py --only L2,L4,L7 --timeout 900` | `.github/workflows/ci.yml:1` `name: ci`、`:37-61` 逐门禁步骤、`:65` 全量用例、`:74/:80` 覆盖率、`:99` 运维门禁、`:120` UI 回归 |

补充口径（证据同表）：

- `test_start.py` 与 `scripts/gates.py` 并行存在，“既有 `python test_start.py` 与本入口并行存在，互不吞掉”（`scripts/gates.py:15`）。
- 改渲染/页面后加跑 `python3 scripts/verify_ui.py`；改 `render.js` 或页面规格需跑 `python3 scripts/ui_inventory.py`；改任何源码后跑 `python3 scripts/gen_docs.py` 两次（第一次刷新、第二次校验），CI 用 `--check`（证据：`.github/workflows/ci.yml:37` `gate_docsync.py`、`:47` `gate_inventory.py`，以及 `scripts/gen_docs.py`、`scripts/ui_inventory.py` 文件存在）。
- **未找到项（实测，不靠推断）**：
  1. `sed -n '1,12p' test_start.py` 前 12 行原文摘句（3 行）：「`"""AI_NEW 验收入口：python test_start.py [--only structure|assembly|language|transport|behaviour] [--smoke]`」/「- 清单在 `data/checks.json`（验哪些、静态还是运行时）；这里只做转调。」/「- `--smoke` 会**真的执行 agent_start.py**：起一个临时数据目录、挑一个空闲端口、」。
  2. `ls ai_new/modules/agent_test/data` 实际输出三行：`checks.yaml` / `demand-tests.md` / `llm-real-conversation`。
  3. 对照结论：`test_start.py:6` 写的 `data/checks.json` 在仓库中**不存在**，真实清单是 `ai_new/modules/agent_test/data/checks.yaml`，属 docstring 文案漂移；接手者以 `checks.yaml` 为准。
  4. 仓库根测试配置/入口实况（D6）：执行 `ls -d pytest.ini tox.ini setup.cfg pyproject.toml conftest.py tests`，逐项输出 `No such file or directory`（6 项全不存在）——本仓库**不用 pytest，也不设 tox**；全量入口只有根目录 `test_start.py` 与 `scripts/run_tests.py`，`scripts/` 下 `gate_*.py` 是分层门禁、`test_render_lane.py` 是单点脚本，均非全量入口。

---

## 五、当前明显缺口与下一轮迭代建议

1. **文档字符串与实际数据文件漂移**：`test_start.py:6` 原文「清单在 `data/checks.json`（验哪些、静态还是运行时）」，实际是 `ai_new/modules/agent_test/data/checks.yaml`（证据：`ls ai_new/modules/agent_test/data` 只输出 `checks.yaml`、`demand-tests.md`、`llm-real-conversation`）。建议：下一轮把 docstring 改成 `checks.yaml`，并跑 `python3 scripts/gates.py --only L0` + `python3 scripts/gen_docs.py` 两次确认文档同步。
2. **跨模块直调仍是成批技术债**：`ai_new/modules/agent_common/api/data/internal-calls.yaml` 每条写“存量直调：待迁移为「能力产 effect，需求 apply」”，如 `artifacts → clock/codec/config/store`。建议：按台账逐条迁到需求 `runtime.apply`，迁一条删一条登记，并跑 `python3 scripts/gates.py --only L0,L2` 验证注册路由仍落在需求 do 树或平台清单内。
3. **结构性缺一件：没有专门的角色/工单状态机文档页**：`docs/` 下只有 `repo-overview.md`、`technical-principles.md`、`testing-layers.md` 等（证据：`ls docs`），没有单页把“demand → role → session → ticket”四环串起来，接手者只能靠读 YAML 自行串联（本文 §2.5 的 8 步表就是补位示例）。建议：在 `docs/` 增一篇数据流页，纳入 `scripts/gates.py --only L0` 的文档同步门禁，避免再次漂移。
4. **`AI_NEW_STUB` 桩路径把 `agent_test` 反向拉进生产入口**：`agent_start.py:20` 在生产入口文件里 import 审计者模块；虽有环境变量门控（`agent_start.py:22` `if os.environ.get("AI_NEW_STUB") != "1":`），但入口文件本身成了两侧耦合点。建议：把桩启动下沉到 `agent_common/boot` 的可选插件位，或由外部脚本注入 `AI_NEW_LLM_BASE_URL`，让 `agent_start.py` 只做装配移交；改后跑 `python3 test_start.py --only structure --smoke` 与 `python3 scripts/gates.py --only L0,L2`。
5. **运维/覆盖门禁只在 CI 跑，本地缺默认聚合口径**：`gates.py` 只提供分层开关，覆盖率门禁（`gate_coverage.py`、`gate_diff_coverage.py`）与运维层（L2/L4/L7）仅 CI 固定调用（证据：`.github/workflows/ci.yml:74、:80、:99`）。建议：在 `scripts/gates.py` 增加本地聚合预设（如 `--only L0,L1 --coverage`），并在 `docs/testing-layers.md` 同步口径，跑 `python3 scripts/gates.py --only L0,L2` 验证开关未破坏既有层。

---

## 附：本次只读取证说明

**(a) 本工单涉及路径实测为空**：命令 `git status --porcelain -- docs ai_new/modules/agent_common/demand_engine ai_new/modules/agent/library ai_new/modules/agent/tickets ai_new/modules/agent/sessions ai_new/modules/agent_test` 输出为**空**（零行）。另：本工单唯一落盘面是 ticket 层 `projects/ai-agent/tickets/T-20261201-0001/docs/repo-summary.md`，不在仓库源码树内，故不会出现在 `git status` 中。

**(b) 工作区另有既有改动，逐条证明非本工单触碰**：`git status --porcelain` 全量 6 行——

```
 M ai_new/modules/agent/library/data/prompts/roles/developer.md
 M ai_new/modules/agent/logs/data/hook-queue.yaml
 M ai_new/modules/agent/logs/data/index.yaml
 M ai_new/modules/agent_common/api/data/gen/bindings.yaml
?? ai_new/modules/agent_test/private/test_e2e_session_append.py
?? ai_new/modules/agent_test/private/test_e2e_ticket_lifecycle.py
```

配套 `git diff --stat` 实际输出：

```
 .../agent/library/data/prompts/roles/developer.md  |   7 +
 ai_new/modules/agent/logs/data/hook-queue.yaml     |   9 +-
 ai_new/modules/agent/logs/data/index.yaml          | 517 +++++++++++++++++++++
 .../agent_common/api/data/gen/bindings.yaml        |   4 +-
 4 files changed, 534 insertions(+), 3 deletions(-)
```

判定“非本工单触碰”的依据：① 本工单为只读整理，仅写 ticket 层文档，不产生上表任何路径写入；② `developer.md` 属角色库提示词（改它须走 prompt_patch 并带 reason，本文全程未调用任何写接口）；③ `logs/data/index.yaml`（+517 行）、`logs/data/hook-queue.yaml` 是运行态日志索引与 hook 队列，`api/data/gen/bindings.yaml` 是 generate 产物，三者均为运行/生成物；④ 两个 `test_e2e_*.py` 位于 `agent_test/private/`，是测试侧新增用例，与本工单无关。

**(c) 基线 commit（完整 40 位）**：`git log -1 --format=%H` → `56c86be276fa2a7fda222c5b8f7fa832e4183059`。

**(d) 取证手段**：仅用只读命令 `sed -n`、`cat -n`、`grep -n`、`ls`、`git status`、`git diff --stat`、`git log`；未执行 `git add/commit/push`，未写任何源码/配置/提示词，未做全仓 `rg`/`find` 扫描。

---

## 修订记录（对照 D1..D7，每行一条）

- **D1 行号三说 → 已统一**：`ARCHITECTURE.md` 行号全部以 `sed -n '1,70p' ARCHITECTURE.md | cat -n` 实测为准；目录块由「7-16」改 **9-18**（标题 9、代码块 11-18），“只有两个脚本”改 **25-26**，agent_common 条目改 **15**；同一事实全篇只用同一行号。
- **D2 / AC6 附录取证 → 拆成 (a)(b)(c)(d)**：(a) 指定路径 `git status --porcelain -- …` 输出为空；(b) 列全 6 个既有改动，附 `git status` 6 行与 `git diff --stat` 4 行实际输出及逐条“非本工单触碰”理由（原稿谎称“另有 2 个生成物”）；(c) 补 40 位完整 commit `56c86be276fa2a7fda222c5b8f7fa832e4183059`。
- **D3 §2.5 漏三步 → 已补齐**：原 5 环节改为 8 步表格，行号取 `grep -n` 实测值（18/40/51/59/61/73/86/91），与 §2.1 的 8 步同序同名同数。
- **D4 §三第 3 点 → 换实测行号与原文摘句**：“58-62 行附近”改为表行 `:60` + 铁律行 `:64` 两处原文摘句，并写明 58/59/62 各是什么、原稿为何不成立。
- **D5 §四未找到项 → 双证据**：给出 `test_start.py` 前 12 行原文摘句 + `ls ai_new/modules/agent_test/data` 三行实际输出，不再只用 `ls` 断言漂移。
- **D6 pytest/tox 歧义 → 已删含糊句**：改为实测 `ls -d pytest.ini tox.ini setup.cfg pyproject.toml conftest.py tests` 六项全 `No such file or directory`，结论“不用 pytest、不设 tox”。
- **D7 AC7 3 分钟上手 → 补原文摘句**：段内直接引用 `agent_start.py:3` 与 `ARCHITECTURE.md:5` 原文，并指向 §1.1/§四，全段 200 字内。
- **B3/B4 行号口径 → 可复现**：§三 开头写明采集命令 `sed -n '1,70p' ARCHITECTURE.md | cat -n` 与单行复跑 `sed -n 'Xp' ARCHITECTURE.md`，核验者可原地复跑，不再出现“附近”式模糊表述。
