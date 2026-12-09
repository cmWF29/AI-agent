# Hive AI 架构方案 × 业界主流方案对比评审（02-industry）

- 评审日期：2026-12-09（UTC+8）
- 权威工作副本：`/home/user/Doubao/chats/38452724256755714/repo`（只读，未跑全量测试/门禁，基线由他人并行运行）
- 方法：先读 `ARCHITECTURE.md`、`docs/technical-principles.md`、`docs/testing-layers.md`、`docs/repo-overview.md`，再用只读命令（`find/grep/wc/python yaml 解析`）核对代码与实测统计；业界说法全部来自官方文档并附 URL。
- 引用约定：仓库结论用 `相对路径:行号`（均为本次实测可读位置）；业界结论用官方文档 URL。**"文档声称"与"代码实现"分开标注**（见 1.1）。
- 实测规模（2026-12-09，只读统计）：43 个模块（`find ai_new/modules -maxdepth 3 -name __init__.py` = 43；agent_common 23 个目录、agent 19 个、agent_test 1 个）；204 个需求 YAML 文件、204 个顶层 `id:`；174 个需求含非空 `do`，共 657 条 do 语句；`ai_new/modules` 下 Python 共 71,981 行（其中产品代码排除 agent_test 为 30,987 行，agent_test 40,994 行），另有 `scripts/` 17,888 行、前端 JS 36,666 行、`docs/` 等 Markdown 70,966 行；`scripts/gate_*.py` 19 个。任务书"约 7.2 万行"对应含测试的 modules 总量，产品代码本身约 3.1 万行。

---

## 一、结论摘要（8 条）

1. **这套系统用约 3.1 万行产品 Python（含测试共 7.2 万行）、零重型外部依赖（`scripts/requirements.txt:1-3` 仅 pyyaml/cryptography/coverage）实现了业界通常要 Temporal/LangGraph/OTel/沙箱集群才能拼出的大部分骨架：中央编排 + 能力模块 + 纯函数下沉、四通道传输、文件 CAS 租约/fencing、bwrap 隔离、L0–L7 分层门禁与 100% 覆盖。** 它与业界的主要差距不在"有没有"，而在**持久化恢复的步骤粒度、可观测性的标准出口、强隔离的资源/系统调用面、以及业务数据的版本迁移**四处。

2. **编排表达力是"主动收缩"而非"缺失"，但收缩边界已被代码悄悄突破，文档未同步。** 文档声称需求语言"只有 `call/send`、无分支/循环、`when/each/until/wait` 被静态禁令判失败"（`ARCHITECTURE.md:136-140`）；代码实际已实现 `when/foreach/append`（`ai_new/modules/agent_common/demand_engine/private/_lang.py:19-20,115-134`），测试闸明确放行 `call/send/when/foreach`、只禁 `until/wait/retry/parallel/compensate/branch`（`ai_new/modules/agent_test/private/test_demands.py:309-313`）；实测 5 个需求文件的 do 树内有 9 处控制流语句（`secretary-flush.yaml`、`session-run.yaml`、`ticket-create.yaml`、`ticket-split.yaml`、`timer-tick.yaml`）。**"纯顺序外壳"在引擎层已不成立，只是 204 条需求里仅 9/657 条语句使用，数据层仍高度顺序化。**

3. **持久化与恢复是与 Temporal/LangGraph 差距最大的一维，但系统走的是"事件重放 + 幂等台账 + 租约 fencing"的等价替代路线，而非工作流步骤 checkpoint。** 需求执行是内存解释（`demand_engine/private/_engine.py:543 run_callable`、`:591 _run_callable`、`:658 _dispatch`，无步骤级状态落盘）；崩溃恢复依赖 hook 队列落盘回填（`runtime/private/_core.py:48,155-174`）、幂等台账 `claim/renew/settle/sweep`（`store/private/_idem.py:98,134,152,176`）与节点租约 epoch fencing（`agent/nodes/private/_pure.py:180-245`）。作者在 `IDEMPOTENCY.md:3` 明确"不引入 Temporal 这类外部引擎"，并在 `IDEMPOTENCY.md:175` 把 idem 表称为"Temporal visibility 表的极小版本"。**风险点是 do 树执行到一半、且某步无幂等键时的副作用重复，目前靠 L4/L7 真实演练兜底（`docs/testing-layers.md:15,17`），但没有步骤级恢复契约。**

4. **可观测性是"自研本地真源"与"业界标准出口"的差距：** 自研 trace 为后台批量追加的 JSONL span 树（`agent_common/trace/private/_trace.py:1-5,24-31`），全仓 grep 无 opentelemetry/prometheus 依赖；`gate_ops.py:1-7` 只静态闭合"指标取数源真实存在"，没有运行时指标聚合/告警；四通道报文只有 `{v,token,route,payload}`（`api/private/_wire.py:28`），无 traceparent 传播。业界 OpenAI Agents SDK 内置 task/turn/agent/generation/function/guardrail/handoff 七级 span（[Tracing](https://openai.github.io/openai-agents-python/tracing/)），OTel GenAI 语义约定已标准化 `create_agent/invoke_agent/execute_tool` span 与 token 指标（[OTel GenAI 迁移公告](https://opentelemetry.io/docs/specs/semconv/gen-ai/)，现位于 [semantic-conventions-genai](https://github.com/open-telemetry/semantic-conventions-genai)）。

5. **隔离安全姿态诚实但未达强档：** Linux 已实测 bwrap mount namespace（`docs/isolation-status.md:90-99`），执行命令为 `bwrap --unshare-all --share-net --die-with-parent`（`agent_common/exec/private/_runner.py:157`），**显式共享网络、未传 `--seccomp`、无 cgroup**（`docs/technical-principles.md:30`、`docs/isolation-status.md:157-161`）；bwrap 官方 README 明确支持 seccomp 与独立 net namespace（[bubblewrap](https://github.com/containers/bubblewrap)），更强参照为 gVisor 用户态内核（[gVisor](https://gvisor.dev/)）与 Firecracker KVM microVM（[Firecracker](https://firecracker-microvm.github.io/)）。Windows 侧代码已有 Job Object 分支（`exec/private/_runner.py:213-238`、`store/private/_isolate.py:215-217`、`plat/private/_winjob.py:85,148,174`），但 `docs/isolation-status.md:20,162-163` 仍记载 `supported=false/verified=false`——**这是"代码路径存在"与"真机 verified"的差别，不能据代码断言 Windows 强隔离已可用。**

6. **并发一致性在单机内是业界同构的 fencing 设计，跨主机与跨文件事务是明确自认的边界：** 单机文件锁 CAS（`store/private/_xlock.py:13` + `store/private/_idem.py:98`）、epoch 单调递增与旧 token 拒绝（`nodes/private/_pure.py:214-216,241,245`），与分布式锁的 fencing token 思路一致；但 `docs/technical-principles.md:38` 明确"不把本地文件锁伪装成跨主机锁"，云端同步"计划到上传之间仍有竞态"（`docs/technical-principles.md:50`），`cloud/private/_s3.py` 有 ETag/校验和/分片续传（`:7-11,546-558`）但无 `If-Match` 条件写（grep 为空）。

7. **演进与版本化是当前最系统的短板：** 结构演进靠静态闸与生成产物（`ARCHITECTURE.md:85-91,108-111`），入参契约有运行时 enforce（`api/private/_registry.py:169-178` + `config/data/config.default.yaml:36`），但 **204 条需求 YAML 无一携带顶层 `version` 字段（实测 0/204），工单/知识等业务 YAML 也无 schema_version**；数据结构迁移只有一次性脚本（`scripts/migrate_tickets_into_projects.py`、`scripts/migrate_taxonomy.py`），没有版本化迁移 runner。对照 LangGraph"增删节点边不破坏旧 thread 恢复"（[Graph API](https://docs.langchain.com/oss/python/langgraph/graph-api)）与 Temporal Event History 版本/reset（[Durable Execution](https://docs.temporal.io/encyclopedia/durable-execution)）。

8. **评测门禁是本系统相对业界最"独有"的长板：** L0–L7 分层（`docs/testing-layers.md:9-18`）、行/分支/关键模块/改动行 100% 阈值（`scripts/coverage.json:2-9`、`docs/testing-layers.md:73-99`）、真浏览器 L3、真 SIGKILL/6 进程 L4、26 场景 L6、真停服/换根 L7（`docs/testing-layers.md:13-17`），且需求↔用例双向绑定（`ARCHITECTURE.md:156-175`）。业界单点工具（Pact/Hypothesis/TLA+/混沌）在本仓分别对应"进程内契约闸、手写 UT、真实进程演练"，**缺的是属性测试、模型检验、消费者驱动契约与混沌常态化的"方法论补全"，而非门禁数量。**

### 1.1 文档声称 vs 代码实现（本次只读实测，避免把文档当现状）

| # | 文档声称 | 代码/实测现状 | 证据 |
|---|---|---|---|
| D1 | 需求语言只有 `call/send`，无分支/循环，`when/each/until/wait` 被静态禁令判失败（`ARCHITECTURE.md:136-140`） | 引擎实现 `when/foreach/append`，测试闸放行前三者、仅禁 `until/wait/retry/parallel/compensate/branch`；5 个需求文件 9 处使用 | `demand_engine/private/_lang.py:19-20,115-134`；`agent_test/private/test_demands.py:309-313`；实测 YAML 解析 |
| D2 | "未登记跨模块直调在 `internal_call_mode=enforce` 下直接拒"（`ARCHITECTURE.md:43`） | 默认配置确为 `enforce`（`config.default.yaml:37`），但代码兜底默认是 `warn`（`_registry.py:281`）；`internal-calls.yaml` 登记 16 条存量跨模块直调，注释自认"技术债：待迁移" | `config/data/config.default.yaml:36-37`；`api/private/_registry.py:281`；`api/data/internal-calls.yaml:1-3` |
| D3 | `docs/repo-overview.md:9` 称 agent_common 21 个模块 | 实测 23 个目录（新增 `memory`、`scope` 未写入该清单） | `find ai_new/modules/agent_common -maxdepth 1 -type d` |
| D4 | Windows 强隔离"未落地/`supported=false`"（`docs/isolation-status.md:20,162-163`） | 执行层与 store 层已有 winjob 分支与 `Job` 类，但无 Windows 真机 verified 记录；属"代码路径存在、验证状态未达" | `exec/private/_runner.py:213-238`；`store/private/_isolate.py:215-217`；`plat/private/_winjob.py:85,148,174` |
| D5 | "约 7.2 万行产品代码"（任务书口径） | modules 下 Python 共 71,981 行，其中产品代码（排除 agent_test）30,987 行、测试 40,994 行 | `find ai_new/modules -name '*.py'` 行数统计 |
| D6 | 门禁"100% 覆盖"（`docs/technical-principles.md:97`、`docs/testing-layers.md:18`） | 阈值配置确为 100.0（`scripts/coverage.json:2-9`）；本次按约束未跑门禁，**不声称当前基线全绿** | `scripts/coverage.json`；CI 作业见 `.github/workflows/ci.yml:117-167` |

---

## 二、对比表（7 个维度 × 本系统做法 × 业界做法 × 差异性质）

> 差异性质取值：**等价**（机制同构、实现更简）／**更简**（主动收缩能力面）／**更弱**（局部缺失或仅单机成立）／**独有**（组合形态在业界少见）。表中仓库证据均为 `路径:行号`，业界证据为官方 URL。

| 维度 | 本系统做法（仓库证据） | 业界做法（官方文档） | 差异性质 |
|---|---|---|---|
| **1. 编排表达力** | 需求 YAML `do` 树顺序 `call/send` 为主（174 文件/657 语句）；表达式仅 `get/lit`，比较/拼接/遍历下沉模块纯函数（`ARCHITECTURE.md:136-139`）；引擎另支持 `when/foreach/append` 但禁 `until/wait/retry/parallel`（`_lang.py:115-134`、`test_demands.py:313`）；挂点需求 + 按名需求两类（`ARCHITECTURE.md:147-154`） | LangGraph 用 StateGraph 节点/边/条件边表达图，checkpoint 支撑中断恢复（[Graph API](https://docs.langchain.com/oss/python/langgraph/graph-api)）；Temporal 工作流代码可分支、补偿、等待 Signal/Timer（[Workflow Activity](https://docs.temporal.io/workflow-activity)）；CrewAI Flows 显式提供 conditional/loops/branching 与状态管理（[CrewAI Flows](https://docs.crewai.com/edge/en/concepts/flows)） | **更简**（把控制流与策略赶回 Python/纯函数，YAML 只留骨架）；但引擎已长出 `when/foreach`，"纯顺序"文档口径失效（见 D1） |
| **2. 持久化与恢复** | 无工作流步骤级 checkpoint；hook 队列落盘重启回填（`runtime/private/_core.py:48,155-174`）+ 幂等台账 `claim/renew/settle/sweep`（`store/private/_idem.py:98-176`）+ 租约 epoch fencing（`nodes/private/_pure.py:180-245`）；L4 真 SIGKILL/6 进程、L7 真停服换根（`docs/testing-layers.md:15,17`） | Temporal 每步写入 Event History，Worker 重启后 replay 重建状态、已完成 Activity 不重跑（[Durable Execution](https://docs.temporal.io/encyclopedia/durable-execution)、[Workflow Activity](https://docs.temporal.io/workflow-activity)）；LangGraph 每个 super-step 存 checkpoint、按 thread_id 恢复、支持 human-in-the-loop 与 time-travel（[Persistence](https://docs.langchain.com/oss/python/langgraph/persistence)、[Durable execution](https://docs.langchain.com/oss/python/langgraph/durable-execution)） | **更弱**（缺 do 树步骤级状态与重放），但以"事件重放 + 幂等 + fencing"覆盖副作用不重复，属**等价替代的不同哲学**（`IDEMPOTENCY.md:3,175`） |
| **3. 可观测性** | 自研 JSONL span 树、后台批量追加（`trace/private/_trace.py:1-5,24-31`）；ops 事件成形不自己写盘（`ARCHITECTURE.md:215`）；`gate_ops.py:1-7` 静态闭合指标取数源；无 OTLP/Prometheus 导出（grep 为空）；四通道报文无 trace 上下文（`_wire.py:28`） | OpenAI Agents SDK 内置 task/turn/agent/generation/function/guardrail/handoff span 层级（[Tracing](https://openai.github.io/openai-agents-python/tracing/)）；OTel GenAI 语义约定覆盖 agent span、工具调用、token 指标与事件（[OTel GenAI 迁移页](https://opentelemetry.io/docs/specs/semconv/gen-ai/)、[属性注册表](https://opentelemetry.io/docs/specs/semconv/registry/attributes/gen-ai/)） | **更弱**（无标准出口、跨进程关联与运行时指标聚合）；本地 JSONL 真源 + 指标源静态闸为**独有**轻量做法 |
| **4. 隔离与安全** | Linux bwrap mount namespace 实测（`docs/isolation-status.md:90-99`），`--unshare-all --share-net`、无 seccomp/cgroup（`exec/private/_runner.py:157`、`docs/technical-principles.md:30`）；路径守卫纯函数 + realpath 复核（`sandbox/private/_pure.py:191-225`、`store/private/_isolate.py`）；鉴权/节流 fail-closed（`docs/technical-principles.md:99-102`）；Windows winjob 代码分支存在但未真机 verified（D4） | gVisor 以用户态内核拦截 syscall、面向高密度 agent 沙箱（[gVisor](https://gvisor.dev/)）；Firecracker 用 KVM microVM + jailer 提供虚拟化屏障（[Firecracker](https://firecracker-microvm.github.io/)）；bwrap 官方支持 seccomp 与 `CLONE_NEWNET`（[bubblewrap](https://github.com/containers/bubblewrap)）；Claude Code 权限按 deny→ask→allow 求值、hooks 可审计/拦截/改写工具调用（[Permissions](https://code.claude.com/docs/en/permissions)、[Agent SDK loop](https://code.claude.com/docs/en/agent-sdk/agent-loop)） | **更弱**（网络/系统调用/资源限额未隔离，强档未达 gVisor/Firecracker 级）；"按 workload 起 namespace + 纯函数路径守卫 + verified/supported 分离文档"在零依赖单机场景**更简且诚实**（`docs/isolation-status.md:8-9`） |
| **5. 并发与一致性** | 单机文件锁 CAS 台账（`store/private/_xlock.py:13`、`store/private/_idem.py:98`）；租约 epoch 单调、旧 token/epoch 拒绝（`nodes/private/_pure.py:214-216,241,245`）；文档修订乐观令牌（`store/private/_revision.py:1-6`）；单文件原子替换 + effects 顺序（`ARCHITECTURE.md:324`）；跨主机不伪装（`docs/technical-principles.md:38`）；云端计划阶段冲突检测、无条件写（`docs/technical-principles.md:50`、`cloud/private/_s3.py` 无 If-Match） | Temporal 服务端 Event History + Activity 重试/超时/心跳，Activity 可被观察为"恰好完成一次"但实际可能多次执行（[Activity Definition](https://docs.temporal.io/activity-definition)、[Retry Policies](https://docs.temporal.io/encyclopedia/retry-policies)）；S3 条件写 `If-Match/If-None-Match` 返回 412/409（[S3 Conditional Writes](https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-writes.html)、[PutObject API](https://docs.aws.amazon.com/AmazonS3/latest/API/API_PutObject.html)）；分布式锁常用 fencing token 防旧持有者写 | **等价**（单机 CAS+fencing 与业界分布式锁同构）；**更弱**在跨主机、跨文件事务与云端写时并发（边界已自认，`ARCHITECTURE.md:321-327`） |
| **6. 演进与版本化** | 装配 DAG 由扫描 setup 真实代码推导（`ARCHITECTURE.md:85-89`）；路由∈需求∪平台清单、写路由受管辖（`ARCHITECTURE.md:62-81`）；wire 报文带协议版本 `v`（`_wire.py:5,8`）；api.yaml 入参契约运行时 enforce（`_registry.py:169-178`）；但 204 条需求无 `version` 字段（实测 0/204），业务 YAML 无 schema_version，迁移靠一次性脚本（`scripts/migrate_tickets_into_projects.py`、`migrate_taxonomy.py`）；前端无构建、规格驱动（`ARCHITECTURE.md:272-283`） | LangGraph 支持增删节点/边而不破坏旧 thread 恢复（[Graph API](https://docs.langchain.com/oss/python/langgraph/graph-api)）；Temporal Event History 版本化、可 reset 到故障点（[Durable Execution](https://docs.temporal.io/encyclopedia/durable-execution)）；Pact 消费者驱动契约 + Broker 版本化（[Pact Python](https://docs.pact.io/implementation_guides/python/examples)）；DI 容器管理 transient/scoped/singleton 生命周期与作用域校验（[.NET DI](https://learn.microsoft.com/en-us/dotnet/core/extensions/dependency-injection)） | **更弱**（业务数据 schema 版本与迁移 runner 缺失）；"结构静态可读 + 契约闸 + 编译产物可复现"在单体内部为**独有**轻量演进机制 |
| **7. 评测与门禁** | L0–L7 分层（`docs/testing-layers.md:9-18`）；行/分支/关键模块/改动行 100%（`scripts/coverage.json:2-9`、`docs/testing-layers.md:73-99`）；L3 真浏览器、L4 真 SIGKILL/6 进程、L6 26 场景 + 9 条 agent-bench、L7 真停服/换根（`docs/testing-layers.md:13-17`）；需求↔用例双向绑定（`ARCHITECTURE.md:156-175`）；L2/L4/L7 每日 03:00 定时（`.github/workflows/e2e.yml:5-7,36-40`），PR 门禁为 static/unit/coverage（`.github/workflows/ci.yml:19,73,117`） | Pact 消费者驱动契约测试（[Pact](https://docs.pact.io/implementation_guides/python/examples)）；Hypothesis 属性测试自动生成并收缩最小反例（[Hypothesis](https://hypothesis.readthedocs.io/en/latest/index.html)）；TLA+ 模型检验穷尽状态空间（[TLA+ Proofs](https://www.lamport.org/pubs/tlaps.pdf)）；混沌工程稳态假说/真实事件/自动化/最小爆炸半径（[Principles of Chaos](https://principlesofchaos.org/)）；OpenAI Agents SDK guardrails 运行时 tripwire（[Guardrails](https://openai.github.io/openai-agents-python/guardrails/)） | **独有**（需求即契约 + 静态结构闸 + 100% 覆盖 + 真进程韧性演练的组合）；局部**更弱**：缺属性测试、模型检验、消费者契约与混沌常态化编排 |

---

## 三、哲学差异（4 条，每条含对照）

### 差异 1："业务在数据里" vs 业界声明式编排的表达式边界——是"声明式外壳 + 命令式内核"，且外壳正在被撑大

- **本系统主张**：能力在模块里、业务在数据里（`ARCHITECTURE.md:5`）；需求是 YAML `do` 树，表达式只有 `get/lit`、语句只有 `call/send`，"路径拼接、命名、比较、遍历全部下沉模块纯函数"（`ARCHITECTURE.md:136-139`）；模块不做有政策含义的事，横切动作写进需求（`ARCHITECTURE.md:48-49`）。
- **业界对照**：主流声明式/图编排都**保留表达式与控制流**——Temporal 工作流代码可"sequencing, branching on a result, compensating a failure, waiting on a Signal or Timer"（[Workflow Activity](https://docs.temporal.io/workflow-activity)）；CrewAI Flows 明确提供"conditional logic, loops, and branching"（[CrewAI Flows](https://docs.crewai.com/edge/en/concepts/flows)）；LangGraph 用条件边与图状态表达分支（[Graph API](https://docs.langchain.com/oss/python/langgraph/graph-api)）。业界的取舍是"控制流留在代码里，靠 durable execution/checkpoint 保证恢复"；本系统的取舍是"控制流尽量留在数据里，靠静态闸保证可读、靠纯函数保证可测"。
- **差异与代价**：本系统实际形成了**"声明式外壳（需求 YAML + 前端视图规格）+ 命令式内核（模块纯函数与 Python 业务）"**的双层结构：骨架声明化、策略命令式。但代码已把 `when/foreach/append` 放进引擎（`_lang.py:19-20,115-134`），测试闸同步放行（`test_demands.py:309-313`），文档却仍写"无分支/循环、when 被禁"（`ARCHITECTURE.md:138-140`，见 D1）。**代价有二**：① 分支逻辑现在散落在"YAML `when/foreach`"与"模块纯函数"两处，静态可读的单一事实源被稀释；② 静态禁令的真实口径（禁 `until/wait/retry/parallel/compensate/branch`，`test_demands.py:313`）没有文档化，新读者会误判引擎能力。**建议先补文档对齐（见补充项 2），再决定是否把 `when/foreach` 正式写进架构契约。**

### 差异 2："模块没有特权" vs 六边形架构/横切关注点——把 AOP 织入点显式化到需求数据，代价是编排数量与复用成本

- **本系统主张**：模块"不属于自己的事（写日志、发通知、决定要不要做）一律不做"（`ARCHITECTURE.md:6`），只预留 hook 点，"谁要在那个点做事，写在需求里"（`ARCHITECTURE.md:48-49`）；模块间禁止 import，只能注册表调用（`ARCHITECTURE.md:40-43`）；标准库能力收编到 store/net/host/clock/http（`ARCHITECTURE.md:177-194`）。
- **业界对照**：六边形/端口-适配器架构允许核心通过端口与外部交互，横切关注点（日志、指标、追踪、重试、鉴权）通常由**装饰器、中间件或 DI 容器**承担——Cockburn 的 primary/secondary 端口与 driving/driven 适配器（[Hexagonal Architecture](https://alistair.cockburn.us/hexagonal-architecture/)、[AWS 解读](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/hexagonal-architecture.html)）；Clean Architecture 的依赖规则要求源码依赖只向内（[The Clean Architecture](https://blog.cleancoder.com/uncle-bob/2012/08/13/the-clean-architecture.html)）；DI 容器统一管理服务生命周期与作用域校验（[.NET DI](https://learn.microsoft.com/en-us/dotnet/core/extensions/dependency-injection)）。
- **差异与代价**：本系统把横切动作也变成**需求编排 + 静态闭合闸**（如 hook 需求订阅事件、`ops.record` 成形，`ARCHITECTURE.md:121-134`；注册路由必须 ∈ 需求 do 树 ∪ 平台清单，`ARCHITECTURE.md:62-69`）。这等价于把 AOP 的"织入点"从框架隐式中间件改成**数据层显式声明**，收益是"结构性的事情都能静态读出来"（`ARCHITECTURE.md:7`）、无隐式行为；代价是：① 每条横切动作都要写需求 + `expect` + 用例，编排文件数量与维护成本上升；② 重试/超时/熔断等横切策略难以用统一中间件复用，目前散落在 `_lang.py` 的 `required/optional` 标志、llm 模块与 L6 上游 500 演练中；③ "模块无特权"与平台三例外（boot/api/config，`ARCHITECTURE.md:189-190`）之间存在灰色地带，`internal-calls.yaml` 16 条存量跨模块直调（实测，注释自认"待迁移"）说明纯注册表调用在演进中被现实突破。**这不是对错问题，而是"显式数据化"与"隐式中间件化"两种复杂度承载方式的选择；建议把 16 条技术债台账的迁移进度纳入 L0 门禁趋势，而非只靠注释。**

### 差异 3："结构可静态读出" vs 运行时契约与版本迁移——静态分析解决代码结构，不解决历史数据结构

- **本系统主张**：装配顺序由扫描 setup 真实代码推导 DAG（`ARCHITECTURE.md:85-89`）；路由/写路由静态闭合（`ARCHITECTURE.md:62-81`）；需求↔用例双向闭合（`ARCHITECTURE.md:156-175`）；"结构性的事情都能静态读出来，不靠约定和记忆"（`ARCHITECTURE.md:7`）。
- **业界对照**：业界在静态分析之外普遍叠加三层运行时/演进机制：① 运行时 schema 与 guardrail 拦截（OpenAI Agents SDK 输入/输出/工具 guardrail 触发 tripwire 立即中止，[Guardrails](https://openai.github.io/openai-agents-python/guardrails/)）；② 消费者驱动契约与 Broker 版本化（Pact，[Pact Python](https://docs.pact.io/implementation_guides/python/examples)）；③ 状态/数据版本迁移与兼容恢复（LangGraph 增删节点不破坏旧 checkpoint，[Graph API](https://docs.langchain.com/oss/python/langgraph/graph-api)；Temporal Event History 版本与 reset，[Durable Execution](https://docs.temporal.io/encyclopedia/durable-execution)）。
- **差异与代价**：本系统已有**运行时入参契约**（`_registry.py:169-178` enforce + `api/data/api.yaml` 类型声明）与 L2 真 HTTP 探针（`docs/testing-layers.md:13`），这是优点；但静态可读只覆盖"代码与接线"，**不覆盖"历史 YAML 数据的 schema 版本"**：204 条需求无 `version`（实测 0/204），工单/知识/会话 YAML 无 schema_version，升级靠一次性脚本（`scripts/migrate_tickets_into_projects.py`）。代价是：字段重命名/结构变更后，用户 E 盘与 VPS `/opt/ai_new/data` 的旧数据目录无法自动向前迁移，部署升级可能断在手工脚本；四通道报文虽有 `v`（`_wire.py:5,8`）但无版本协商与兼容矩阵。**建议把"数据 schema 版本 + 迁移 runner"列为与代码门禁同级的演进基础设施（补充项 3、8）。**

### 差异 4："文本即真源、不做向量库" vs 业界 RAG/持久化状态——克制路线成立，但触发条件应从"检索"扩展到"协调与恢复"

- **本系统主张**：知识与业务只以 markdown/yaml 存在，不做向量化/RAG，理由是"少量、长文、强结构"、全目录扫描线性可预测、模型可回溯原文（`ARCHITECTURE.md:310-319`）；并写死引入数据库的三个触发条件：单次 `store.walk` 超 20 万文件或稳定超 300ms、需要跨文件原子事务、需要时间窗口聚合且压不进首屏预算（`ARCHITECTURE.md:321-327`）；届时只加 SQLite 做索引/幂等台账，正文仍留文本（`ARCHITECTURE.md:327`）。
- **业界对照**：业界 agent 系统普遍用向量库做检索（LangGraph Store 等持久化层，[Persistence](https://docs.langchain.com/oss/python/langgraph/persistence)）、用 Temporal/LangGraph checkpoint 做 durable state（[Durable Execution](https://docs.temporal.io/encyclopedia/durable-execution)）。本系统的哲学是"先证明文本扫描不够用，再引入数据库"，且把阈值量化、可证伪，这在同类自研 agent 中少见。
- **差异与代价**：在千级文件、单机、无外部依赖约束下，该选择公允且可辩护；但当前三个触发条件**只覆盖检索/事务/聚合**，而系统已在另外三个方向到达文本文件 + CAS 台账的边界：跨主机协调（`docs/technical-principles.md:38`、`docs/isolation-status.md:166-168`）、云端写时并发（`docs/technical-principles.md:50`）、do 树步骤级恢复（本报告差异 2/维度 2）。`IDEMPOTENCY.md:175` 已预见"等 trace 和数据库就位，idem 表就是 Temporal visibility 表的极小版本"。**建议把触发条件扩展为"检索 + 协调 + 恢复 + 写时并发"四类，并把阈值测量做成自动探针（补充项 1、6、7），避免触发条件只在检索维度被讨论。**

---

## 四、可补充项清单（按投入产出排序，14 条）

> 成本为粗估人日（未跑门禁、未实测工时，仅供排序）；每条均落到本仓具体模块/门禁/文档，不写通用建议。"业界谁在做"附官方 URL。

| # | 缺什么（业界参照） | 本仓库落地位置（模块/门禁/文档，file:line） | 预估成本 | 不做的风险 |
|---|---|---|---|---|
| 1 | **需求执行实例的步骤级恢复（durable execution 最小版）**：Temporal 用 Event History replay、已完成 Activity 不重跑（[Durable Execution](https://docs.temporal.io/encyclopedia/durable-execution)）；LangGraph 每 super-step checkpoint（[Persistence](https://docs.langchain.com/oss/python/langgraph/persistence)）。本仓需求 run 为内存解释，无步骤状态 | `demand_engine/private/_engine.py:543,591,658`（run_callable/_run_callable/_dispatch）；`runtime/private/_core.py:421 apply`；复用 `store/private/_idem.py:98-176` 台账与 `runtime/private/_core.py:48,155-174` hook 队列；新增 L4 用例挂 `scripts/resilience_drill.py` 与 `scripts/lib/layers/l4_resilience.py`；文档 `docs/technical-details.md`、`IDEMPOTENCY.md:175` | 中（3–6 人日，复用现有台账/队列） | do 树执行到一半进程死亡、且某副作用无幂等键时可能重复执行；目前靠 L4/L7 演练与幂等键兜底，但"哪些步骤可安全重放"没有显式契约，长编排（多岗位工单）风险随步骤数上升 |
| 2 | **文档与代码语义对齐（低成本高回报）**：需求语言 `when/foreach/append` 已实现但 `ARCHITECTURE.md:136-140` 仍写"无分支/循环、when 被禁"；`repo-overview.md:9` 写 21 模块实测 23（缺 memory/scope）；Windows 强档"未落地"与 `exec/_runner.py:213-238` winjob 分支并存（D1/D3/D4） | 改 `ARCHITECTURE.md:136-145`（语言语法与禁令真实口径）、`docs/repo-overview.md:9-11`（模块清单）、`docs/isolation-status.md:20,162-163`（区分"代码路径存在"与"真机 verified"）；在 `scripts/gate_docsync.py`（CI `.github/workflows/ci.yml:26` 已跑）增加"语言关键字/模块数与文档一致"断言；`docs/technical-principles.md:13-20` 同步 | 低（0.5–1 人日） | 作者与读者按旧文档判断能力边界：新人以为 `when` 被禁而绕路写 Python，或误以为 Windows 强隔离已可用；架构契约文档失去"权威工作副本"可信度 |
| 3 | **业务数据 schema 版本与迁移 runner**：Temporal Event History 版本化/reset（[Durable Execution](https://docs.temporal.io/encyclopedia/durable-execution)）、LangGraph 旧 checkpoint 兼容（[Graph API](https://docs.langchain.com/oss/python/langgraph/graph-api)）。本仓 204 条需求无 `version`（实测 0/204），工单/知识 YAML 无 schema_version，迁移靠一次性脚本 | `demand_engine/private/_engine.py:72 _load`（需求装载处加版本分发）；`store/private/_revision.py:1-25`（已有文档修订令牌可复用为数据版本原语）；新增 L0 门禁扩展 `scripts/gate_demand_lifecycle.py`（CI `.github/workflows/ci.yml:37`）校验版本与迁移登记；迁移脚本统一到 `scripts/migrate_*.py` 模式（已有 `migrate_tickets_into_projects.py`、`migrate_taxonomy.py`）；文档 `docs/technical-details.md` | 中（2–5 人日） | YAML 字段重命名/结构变更后，用户 E 盘与 VPS `/opt/ai_new/data` 旧目录无法自动升级，部署升级依赖手工脚本，易出现"新代码读旧数据"的静默错误 |
| 4 | **可观测性标准化：OTel GenAI 可选导出 + 跨进程 trace 传播 + 运行时指标**：OpenAI Agents SDK 七级 span（[Tracing](https://openai.github.io/openai-agents-python/tracing/)）；OTel GenAI 语义约定（[迁移公告](https://opentelemetry.io/docs/specs/semconv/gen-ai/)、[属性注册表](https://opentelemetry.io/docs/specs/semconv/registry/attributes/gen-ai/)）。本仓 trace 为自研 JSONL、无 OTLP、报文无 trace 上下文 | `agent_common/trace/private/_trace.py:1-5,24-31`（加 OTLP exporter 适配，保留 JSONL 本地真源）；`api/private/_wire.py:28`（报文加可选 traceparent/span 上下文，四通道共用）；`agent_common/llm/` encode/decode 处补 `gen_ai.usage.*` 与耗时；扩展 `scripts/gate_ops.py:1-7` 校验指标名；`scripts/requirements.txt:1-3` 加可选 OTel 依赖（不进核心依赖） | 中（3–6 人日） | 多节点/四通道排障只能翻本地 JSONL，跨进程调用链无法关联；LLM 成本/延迟无聚合指标与告警，token 成本控制（用户核心关注）缺持续数据 |
| 5 | **强隔离补齐：seccomp + 网络隔离 + cgroup 限额；Windows winjob 真机验证**：bwrap 官方支持 seccomp/`CLONE_NEWNET`（[bubblewrap](https://github.com/containers/bubblewrap)）；gVisor（[gVisor](https://gvisor.dev/)）、Firecracker（[Firecracker](https://firecracker-microvm.github.io/)）为更强参照；Claude Code 权限模型可参考（[Permissions](https://code.claude.com/docs/en/permissions)） | Linux：`agent_common/exec/private/_runner.py:99-171`（`:157` 加 `--seccomp` 白名单、`--unshare-net` 或显式策略开关、cgroup v2 限额）；`agent/sandbox/private/_pure.py:166-171` STRONG 计划补 cgroup/seccomp 描述；Windows：`plat/private/_winjob.py:85 Job` 已接线，补 windows-latest 真机用例（参照 `docs/isolation-status.md:149-156` 的 CI 记录方式）；探针进 `scripts/lib/layers/l2_contract.py` 与 `l4_resilience.py`；更新 `docs/isolation-status.md:157-163` verified 状态 | 中高（seccomp 2–4 人日、cgroup 2–3 人日、Windows 真机 3–5 人日；评估 gVisor/Firecracker 另需 5–10 人日且 VPS 可能不支持嵌套虚拟化） | 当前 `--share-net` 下工单 shell 可访问内网/云元数据服务（如 169.254.169.254），不可信代码执行面存在凭据泄露风险；无 CPU/内存限额时单个 shell 可 OOM 拖垮宿主（`docs/technical-principles.md:30,95` 已自认）；Windows 与 Linux 安全姿态不一致影响商用交付 |
| 6 | **跨主机协调后端或显式边界文档**：Temporal 服务端协调 + 持久化（[Durable Execution](https://docs.temporal.io/encyclopedia/durable-execution)）；本仓 fencing epoch 已在单机实现（`nodes/private/_pure.py:180-245`），但台账是本地文件 | `agent/nodes/` 与 `store/private/_idem.py:98` 抽象 LockBackend（文件/共享 FS/远端）；`scripts/node_worker.py`（`docs/isolation-status.md:168` 指其仍为命令式桩）接 `nodes.renew` 心跳（`docs/isolation-status.md:86-88`）；`docs/deploy-topology.md` 补跨 VPS 前置（共享文件系统或协调服务）；L4 增加跨主机/共享 FS 演练（现 `scripts/node_drill.py` 为单机桩，`docs/isolation-status.md:64-88`） | 中高（远端后端 5–10 人日；仅补边界文档 1 人日） | 多 VPS 各自独立台账会双写/重复申领，fencing 仅在单台账内有效；`docs/technical-principles.md:38` 已声明不伪装，但若部署文档未强制检查，误配共享存储前会产生静默双跑 |
| 7 | **云端对象存储写时条件（If-Match/If-None-Match）**：S3 条件写返回 412/409（[S3 Conditional Writes](https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-writes.html)、[PutObject](https://docs.aws.amazon.com/AmazonS3/latest/API/API_PutObject.html)）。本仓有 ETag/校验和/分片续传但无写时条件 | `agent/cloud/private/_s3.py`（manifest 上传带 `If-Match=<etag>`，首写 `If-None-Match: *`，409/412 走三方差分重试）；`agent/cloud/private/_providers.py:265,275` ETag 透传；L6 `scripts/verify_api_e2e.py` 已有"版本冲突"场景（`docs/testing-layers.md:16`），补真 S3/MinIO 条件写用例；更新 `docs/technical-principles.md:50` | 中（2–3 人日，需 s3/webdav 双后端抽象） | 两台节点同时同步时，计划阶段冲突检测与上传之间的竞态窗口内后写覆盖先写，远端 manifest 被静默覆盖，破坏"远端 manifest 为权威提交点"（`docs/technical-principles.md:44-46`） |
| 8 | **跨进程/前后端消费者契约与报文版本协商**：Pact 消费者驱动契约 + Broker（[Pact Python](https://docs.pact.io/implementation_guides/python/examples)）；本仓 api.yaml 是进程内类型契约，四通道与前端无跨进程消费者快照 | `api/private/_wire.py:5,8,18-19`（`v` 协议版本补协商/兼容矩阵与未知字段策略）；`web/data/console/spec.js` + 需求 view 规格作为消费者契约快照进 L0（`scripts/gate_views.py`、`gate_controls.py` 已存在）；`api/data/api.yaml` 契约扩展到通道报文；L0 transport 闸（`docs/testing-layers.md:11`）补 direct/unix/tcp/shm 兼容测试 | 中（3–5 人日；若引入 Pact 需额外依赖，与零依赖哲学冲突，可先做 JSON Schema 快照 + 兼容矩阵） | 四通道绑定切换或前端字段改名时，旧侧车节点/旧浏览器收到未知字段静默忽略，行为漂移无测试；通道编译产物可复现（`ARCHITECTURE.md:108-111`）但不保证跨版本兼容 |
| 9 | **属性测试（Hypothesis）补纯函数层**：Hypothesis 自动生成边界输入并收缩最小反例（[Hypothesis](https://hypothesis.readthedocs.io/en/latest/index.html)）。本仓 L1 有 41 个 unittest 模块且 100% 覆盖（`docs/testing-layers.md:12,18`），但多为手写样例 | `agent_test/private/` 新增 `test_properties_*.py`（L1，登记进 `data/checks.yaml`）；优先对象：`sandbox/private/_pure.py:191-225` 路径守卫、`agent/nodes/private/_pure.py:180-245` fencing 不变量、`demand_engine/private/_lang.py:37-71` 表达式求值、`react/private/_pure.py:441-480` 压缩合并；`scripts/requirements.txt` 加 hypothesis（仅测试依赖） | 中（3–5 人日写属性与策略） | 100% 行/分支覆盖只证明"写过的输入执行过"，未想到的输入下不变量（如任意路径归一、epoch 单调）可能失守；安全纯函数（路径穿越、fencing）最易漏边界 |
| 10 | **TLA+ 模型检验 CAS/fencing 与 hook 队列认领**：TLA+ + TLC 穷尽状态空间（[TLA+ Proofs](https://www.lamport.org/pubs/tlaps.pdf)）。本仓靠 L4 有限多进程演练（`docs/testing-layers.md:15`） | 新增 `docs/formal/`（或 `scripts/formal/`）对 `nodes/private/_pure.py:180-245` 租约状态机与 `runtime/private/_core.py:201` hook `claimed` 认领建模；L4 保留为实现级验证，TLA+ 作设计级验证；与 `store/private/_idem.py:98-176` 台账状态对齐 | 中高（5–10 人日，含学习曲线） | 时钟偏移、进程崩溃、租约过期交错下的组合状态无法靠有限演练穷尽；但现有真实演练 + fencing 代码已覆盖主路径，优先级低于 1/5 |
| 11 | **混沌演练常态化与稳态指标闭环**：混沌工程强调稳态假说、真实事件、持续自动化、最小爆炸半径（[Principles of Chaos](https://principlesofchaos.org/)）。本仓 L4/L7 已进每日定时（`.github/workflows/e2e.yml:5-7,36-40`），PR 门禁不含（`.github/workflows/ci.yml:19,73,117`） | `scripts/resilience_drill.py`（SIGKILL/6 进程/租约 sweep）与 `scripts/lib/layers/l7_ops.py`（停服/换根/上游挂起）补"稳态断言"（工单不丢、不双跑、恢复条数不减，L7 已有读盘断言，`docs/testing-layers.md:17`）；CI 分层：PR 跑轻量 L4 子集、每日 cron 跑全量并出趋势；`docs/technical-principles.md:89`"门禁必须能真失败"防脚本腐化 | 低中（2–4 人日） | 韧性演练只在手动/基线时跑，代码演进后演练脚本与真实行为漂移；无稳态指标时"演练通过"只证明不崩，不证明恢复后业务语义正确 |
| 12 | **LLM 评测集版本化与压缩成本回归**：OpenAI Agents SDK tracing + evals（[Tracing](https://openai.github.io/openai-agents-python/tracing/)）；本仓 L6 已有 9 条 agent-bench 语义反指需求（`docs/testing-layers.md:16`），`scripts/eval_compressor.py:1-7` 已做真实模型压缩黄金评测 | `scripts/verify_api_e2e.py` 的 bench `SCENARIOS` 与 `agent_test/data/checks.yaml` 的 `agent-bench.cases` 加评测集版本/快照；扩展 `scripts/eval_compressor.py` 为压缩率/实体丢失/兜底率回归基线；与补充项 4 的 token 指标联动；`docs/testing-layers.md:16` 同步 | 中（3–6 人日） | 提示词/模型升级后行为漂移无量化基线，"改了提示词感觉变好"无法证伪；逐轮压缩（`docs/technical-principles.md:60-64`）的 token 节省与质量损失无持续度量，与用户核心关注的成本控制脱节 |
| 13 | **依赖锁定与供应链扫描**：本仓产品依赖极少（`scripts/requirements.txt:1-3` 仅 pyyaml/cryptography/coverage，无版本钉死），CI 无 pip-audit/dependabot（grep 为空） | `.github/workflows/ci.yml` 加 `pip-audit` 或 Dependabot；`scripts/requirements.txt` 钉版本 + 哈希（或引入 constraints）；可选依赖 playwright/vosk/zstandard 单独分组；`docs/deploy-topology.md` 记录 VPS 部署依赖安装 | 低（1 人日） | cryptography/pyyaml 出现 CVE 时无告警；无锁文件导致可复现构建漂移（通道绑定可复现 `ARCHITECTURE.md:108`，但依赖层未锁） |
| 14 | **备份恢复 RPO/RTO 显式化与空机恢复演练**：本仓 L7 验证"整树复制到新根"（`docs/testing-layers.md:17`），`scripts/restore_node_snapshot.py:1-7` 已支持目录级快照还原，nodes 有 backups 字段（`docs/isolation-status.md:101-105`） | `agent/nodes/` backups 台账 + timer 模块定时备份需求（`agent/timer/`）；L7 增加"从快照恢复到空目录/空机"用例（复用 `restore_node_snapshot.py`）；`docs/deploy-topology.md` 写 RPO/RTO 与备份保留策略；`scripts/lib/layers/l7_ops.py` 补恢复后读盘断言 | 中（3–5 人日） | 单机文本文件 + 本地台账，磁盘损坏即全丢；"换根可搬"不等于"从备份可恢复"，无空机恢复演练时备份可能不可用 |

**排序说明**：1–3 为"低成本、补架构可信度"的 P0（其中 2 几乎零风险且应最先做）；4–5 为"商用化外部依赖"的 P1（可观测与隔离）；6–14 为"随多节点/多租户/规模化到来才紧迫"的 P2，其中 6/7 与作者已自认的跨主机、云端竞态边界直接对应，建议在多 VPS 部署前完成。

---

## 五、应当保留的独有做法（业界少见，避免只挑毛病）

1. **需求即契约、需求↔用例双向闭合、上线/下线原子化**：每条需求必须带 `expect(given/calls/payload/promise)`，被 `checks.yaml` 点名，运行时核对调用顺序与载荷，需求文件+预期+用例同生共死（`ARCHITECTURE.md:156-175`）。业界多为"测试覆盖需求"，本仓把契约钉在数据层并由静态闸闭合，是少见的"业务编排即测试规格"。
2. **注册表三分类 + 路由/写路由静态闭合**：注册路由 ∈ 需求 do 树 ∪ 平台清单，多出即红；业务写盘必须经 `store.*` 需求编排，禁止隐式落盘（`ARCHITECTURE.md:51-81`、`api/private/_registry.py:251-289`）。把"所有副作用入口"静态闭合到编排树，比单体常见的约定 + code review 强得多。
3. **零外部依赖的单机 CAS + fencing epoch，且诚实标注边界**：epoch 单调、旧 token/旧 epoch 拒绝、fail-closed 登录节流（`agent/nodes/private/_pure.py:214-216,241,245`、`docs/technical-principles.md:34-40`），并明确"不把本地文件锁伪装成跨主机锁"（`docs/technical-principles.md:38`）。机制与业界分布式锁同构，实现成本极低，边界声明克制。
4. **按 workload 起 bwrap namespace + 路径纯函数双检 + supported/verified 分离的隔离文档**：不常驻 mount 根以避免跨进程泄漏与卸载竞态（`docs/technical-principles.md:28`），文档严格区分"代码路径存在"与"真机 verified"（`docs/isolation-status.md:8-9,15-20`），Windows 未验就写 false（`docs/isolation-status.md:162-163`）。这种"不拿看起来能用冒充商用完成"的诚实度在开源项目中少见。
5. **L0–L7 分层门禁 + 100% 行/分支/关键模块/改动行覆盖 + 真进程韧性演练**：L3 真浏览器逐控件点击、L4 真 SIGKILL/6 进程抢键、L6 26 个真 HTTP 场景、L7 真停服/换根/上游挂起（`docs/testing-layers.md:13-18`、`scripts/coverage.json:2-9`），且"门禁必须能真失败：每条规则要么有反例自测，要么有真实 DOM/落盘证据"（`docs/technical-principles.md:89`）。
6. **文本即真源 + 量化的数据库引入触发条件**：不做向量库/RAG 的理由与三个可测量阈值写死（`ARCHITECTURE.md:310-327`），可证伪、可复核，比"先上向量库"的默认路线更克制。
7. **规格驱动的无构建前端 + 12 原语渲染器 + 控件状态机门禁**：前端不认识"工单/知识"业务名词，视图/控件/点击状态机全部静态登记（`ARCHITECTURE.md:272-283`、`scripts/gate_controls.py`、`gate_views.py`、`gate_screens.py`），业界同类后台多为手写组件 + 事后测试。
8. **独立"压缩者"角色与逐轮压缩硬预算**：`agent_common/memory/__init__.py:1` 明确"独立压缩者的落点，业务角色只读结构化记忆"；压缩只保留 system/滚动摘要/最后用户指令，超限时整段截断、失败保留旧摘要（`docs/technical-principles.md:60-64`、`react/private/_pure.py:404,441,460`），并有真实模型黄金评测 `scripts/eval_compressor.py:1-7`。业界 agent 框架多把压缩藏在框架内部，本仓把它做成可测的独立角色。
9. **四通道同一报文协议 + 编译产物绑定**：direct/unix/tcp/shm 共用 `4 字节长度前缀 + UTF-8 flow 报文`与协议版本 `v`（`ARCHITECTURE.md:93-106`、`api/private/_wire.py:3-19`），通道由 `deploy.yaml` 编译为 `gen/bindings.yaml`，业务侧一行不动（`ARCHITECTURE.md:108-111`）。
10. **代码-文档同步门禁**：`scripts/gate_docsync.py` 进 CI 静态矩阵（`.github/workflows/ci.yml:26`），`gen_docs.py --check` 漂移即非零退出（`docs/repo-overview.md:47`）。本次发现的 D1/D3 漂移说明该门禁尚未覆盖"架构叙述 vs 引擎语义"的一致性，正是补充项 2 的落点，但机制本身值得保留。

---

## 六、参考来源 URL 列表（均为官方文档，2026-12-09 检索/抓取验证）

### 编排与持久化
- LangGraph Durable execution：https://docs.langchain.com/oss/python/langgraph/durable-execution
- LangGraph Persistence（checkpointer vs store）：https://docs.langchain.com/oss/python/langgraph/persistence
- LangGraph Graph API（re-execution/idempotency、增删节点不破坏恢复）：https://docs.langchain.com/oss/python/langgraph/graph-api
- Temporal Durable Execution：https://docs.temporal.io/encyclopedia/durable-execution
- Temporal Workflow Activity（重试/Event History/分支等待）：https://docs.temporal.io/workflow-activity
- Temporal Activity Definition（幂等与"恰好完成一次"语义）：https://docs.temporal.io/activity-definition
- Temporal Retry Policies（默认退避、Workflow 不默认重试）：https://docs.temporal.io/encyclopedia/retry-policies
- Temporal × OpenAI Agents SDK 集成（Workflow 确定性、模型调用走 Activity）：https://docs.temporal.io/develop/typescript/integrations/openai-agents

### 多智能体 SDK 与 agent loop
- OpenAI Agents SDK Tracing（span 层级）：https://openai.github.io/openai-agents-python/tracing/
- OpenAI Agents SDK Handoffs（单次 run 内、输入过滤）：https://openai.github.io/openai-agents-python/handoffs/
- OpenAI Agents SDK Guardrails（input/output/tool、tripwire）：https://openai.github.io/openai-agents-python/guardrails/
- Microsoft AutoGen Multi-agent Conversation Framework：https://microsoft.github.io/autogen/docs/Use-Cases/agent_chat/
- CrewAI Flows（事件驱动、条件/循环/分支、状态管理）：https://docs.crewai.com/edge/en/concepts/flows
- Claude Code How it works（agentic loop、权限模式）：https://code.claude.com/docs/en/how-claude-code-works
- Claude Code Agent SDK loop（工具权限、hooks 审计/拦截）：https://code.claude.com/docs/en/agent-sdk/agent-loop
- Claude Code Permissions（deny→ask→allow 求值顺序）：https://code.claude.com/docs/en/permissions

### 架构范式与协调模式
- Alistair Cockburn — Hexagonal Architecture（Ports & Adapters）：https://alistair.cockburn.us/hexagonal-architecture/
- AWS Prescriptive Guidance — Hexagonal architecture pattern：https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/hexagonal-architecture.html
- Robert C. Martin — The Clean Architecture（依赖规则）：https://blog.cleancoder.com/uncle-bob/2012/08/13/the-clean-architecture.html
- Microsoft .NET Dependency Injection（生命周期与作用域校验）：https://learn.microsoft.com/en-us/dotnet/core/extensions/dependency-injection
- Microsoft Azure Architecture Center — Choreography pattern（编排器优劣）：https://learn.microsoft.com/en-us/azure/architecture/patterns/choreography
- Microsoft Azure Architecture Center — Saga（orchestration vs choreography 对照）：https://learn.microsoft.com/en-us/azure/architecture/patterns/saga

### 测试、形式化与韧性
- Pact 官方文档（消费者驱动契约，Python 示例）：https://docs.pact.io/implementation_guides/python/examples
- Hypothesis 官方文档（属性测试）：https://hypothesis.readthedocs.io/en/latest/index.html
- Leslie Lamport — TLA+ Proofs（TLC 模型检验）：https://www.lamport.org/pubs/tlaps.pdf
- Principles of Chaos Engineering：https://principlesofchaos.org/

### 可观测性与隔离基础设施
- OpenTelemetry GenAI 语义约定（已迁移公告）：https://opentelemetry.io/docs/specs/semconv/gen-ai/
- OpenTelemetry GenAI 语义约定新仓库：https://github.com/open-telemetry/semantic-conventions-genai
- OpenTelemetry GenAI 属性注册表：https://opentelemetry.io/docs/specs/semconv/registry/attributes/gen-ai/
- gVisor 官方站（用户态内核沙箱）：https://gvisor.dev/
- Firecracker 官方站（KVM microVM）：https://firecracker-microvm.github.io/
- bubblewrap 官方仓库（mount/user/net namespace、seccomp 支持）：https://github.com/containers/bubblewrap
- AWS S3 Conditional Writes（If-Match/If-None-Match，412/409）：https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-writes.html
- AWS S3 PutObject API（If-Match/If-None-Match 语义）：https://docs.aws.amazon.com/AmazonS3/latest/API/API_PutObject.html

---

### 附：本次评审的边界与未做事项

- 按约束**未运行** `python3 test_start.py`、`scripts/gates.py` 或任何覆盖率/门禁；"100% 覆盖"仅核对 `scripts/coverage.json` 阈值配置与 CI 作业存在，不代表当前基线全绿（基线由他人并行运行）。
- 仓库结论均来自只读文件读取与 `find/grep/wc/python yaml` 统计；未修改仓库任何文件。
- 业界资料以官方文档为准；个别页面（如 OTel GenAI）处于迁移/演进中，引用时已标注其迁移状态，未对其稳定性等级做超出官方页面的断言。
