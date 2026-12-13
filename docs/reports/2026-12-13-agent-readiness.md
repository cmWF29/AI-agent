# Hive Agent 架构与发布就绪评审

2026-12-13 · 代码基线 `df852fc2` · 面向产品与工程负责人

**建议保留岗位契约、工单与执行证据这条主线。当前适合受控内测，建议先做单租户私有化试点，暂缓无人值守的跨租户商用。** 最大的工程差距在一次业务操作的完成条件和恢复能力。最大的产品未知数是，同模型、同工具、同预算时，多岗位机制能否让更多真实任务通过外部验收。

以下按“多人通过项目、工单、岗位和工具协作交付”的产品目标评估。如果目标仅为开发者本机框架，租户治理可后置，安装、扩展接口、文档、兼容性和样例则更紧迫。本文没有测市场需求、付费意愿或实际生产故障率。

## 1. 系统如何工作

| 层次 | 现有实现 | 判断 |
|---|---|---|
| 装配与调用 | [启动剖面](../../ai_new/modules/agent_common/boot/data/profiles.yaml)选择模块组，boot 推导依赖，统一 API 注册表处理载荷、调用身份、传输与 trace | 模块化单体，部分通道可替换。字符串路由与字典载荷把接口检查压力转给契约和运行时 |
| 确定性编排 | [需求引擎](../../ai_new/modules/agent_common/demand_engine/private/_engine.py)装载 YAML，按名或按事件触发，解释 do 树，按 effects 检查 runtime.apply 的写入范围 | 201 条启用需求中，46 条调用 runtime.apply，46 条都有 effects。也存在直接编排 store.update 等路径，评审必须覆盖两种写入 |
| 组织与任务 | 项目、秘书、工单、PM、岗位库、会话、阶段、交付件、知识、定时器 | 天然能表达任务归属、阶段移交与交付约束，适合流程较稳定的重复工作 |
| 模型与工具 | [ReAct](../../ai_new/modules/agent_common/react/__init__.py)提供单轮步数、阶段工具集、重复失败检测、检查点、用量累计、上下文压缩，按工具成功回执记阶段证据 | 能约束模型行为。调用成功、文件写入、交付可用仍需分别判定 |
| 持久化与运维 | 文件存储、锁、CAS、幂等台账、恢复扫描、追踪、节点心跳、租约与迁移演练 | 单项机制有实现和测试。跨步骤提交、跨机执行与恢复要沿业务链证明 |
| 研发治理 | 题库、需求答案、证据锚点、门禁、桩端到端回归、少量真实工单记录 | 强于盘点覆盖范围，较弱于证明任务质量与故障后的业务终态 |

主路径从 [ticket-create](../../ai_new/modules/agent_common/demand_engine/data/demands/ticket-create.yaml) 开始，先造单、落工单，再经 session-spawn 创建 PM、绑定、持久化、派发。[session-run](../../ai_new/modules/agent_common/demand_engine/data/demands/session-run.yaml)读取岗位约束和上下文，调用 react-run 执行工具，合并会话并发出 sessions.finished。[session-finished](../../ai_new/modules/agent_common/demand_engine/data/demands/session-finished.yaml)负责后续校验、评审、回催或复盘。这里有两个关键交接点，分别是“造单到可执行”和“会话结束到工单推进”。

## 2. 设计哲学的收益与代价

**最值得保留的是让模型自述接受外部证据检验。** [设计哲学](../../DESIGN-PHILOSOPHY.md)要求给出判据、异常和终态。在 ReAct 的工具许可、真实成功回执、阶段动作与交付件记录上，这个思路已经成形。下一步应让独立验收器检查交付内容，例如代码任务要求隐藏测试、变更范围和人审都通过，文档任务要求引用可追溯、关键事实正确。

**“政策在数据里”需要更精确地划界。** 流程成为 YAML 有利于追溯。与此同时，session-run 共有 761 行、53 个静态 call 节点，其中 7 个 config.get、6 个 store.read。公共层 react 仍识别 shell、artifact_write、Git 分支、岗位约束和业务兜底文案，tickets.create 决定何时结算幂等。建议让需求保留业务选择、审批条件、成功与补偿规则。把参数装配、存储布局、重试与提交语义放进少量有类型、有版本的操作。用编译后的执行计划做静态检查和追踪，优先重构这两个交接点，无需整库换框架。

**“全配对”适合发现遗漏，长期维护要看能否区分错误行为。** 启用 YAML 共 37,370 行，按 PyYAML 节点行跨度计，answers 约 23,829 行，占 64%。[artifacts-write](../../ai_new/modules/agent_common/demand_engine/data/demands/artifacts-write.yaml) 的 64 条答案都引用同一个 expect，那里主要核对调用序列，无法单独证明内容完整、原子替换等所有承诺。6 份需求有重复 how.io 键，含 session-run、session-finished、session-resume、session-send、decompose-install、timer-toggle。本机加载后只剩后一段，丢失的是约定文本，未证明执行步骤也丢失。建议 YAML 加重复键检查，将高风险承诺绑定到独立终态与反例，同类通用问题由平台契约继承，保留全量离线扫描。

**“对外行为”要拆成两个可判定集合。** 注册且内部可调用的能力需要内部契约。能通过 HTTP、UI、工具或异步结果让用户观察到的行为需要产品契约，包含能经过多步映射到用户结果的内部错误。两者允许交叠，用入口、主体、目标资源、可见结果建立映射。工作树的 [分诊记录](../contest-log.md)中，131 项里 34 一致、90 争议、7 未定，77 条争议路由共用同一个边界问题。先定口径再补声明，可避免把每条内部能力都包装成用户需求。

## 3. 两组能复现的发布阻断问题

### P0 建单提前结算，失败后重试可能收到假成功

在临时数据根真实装配，替换单条路由返回失败，将后台派发替换为记录器。第一轮结束后恢复路由，同参数重试。两次均观察请求与存储结果，未启动真实模型。

| 条件 | 首次调用 | 相同输入重试 |
|---|---|---|
| 正常对照 | 成功，派发一次，PM 有 ID | 返回原单，PM 仍在，无二次派发 |
| 首轮 runtime.apply 返回失败 | 建单失败，未完成写入 | 提示原单已不在、需人工核对 |
| sessions.spawn 返回失败 | 整体返回失败，仍请求 session-run，key 与 input.id 均为空 | **返回成功、reused=true，PM 字段为空，无补派** |

因果链可定位到 [tickets.__init__ 357–418](../../ai_new/modules/agent/tickets/__init__.py#L357)。_create 只产生记录、路径和待执行效果，_route_create 已用工单 ID 结算 done。此时 YAML 的第一次 runtime.apply 尚未开始。重放直接读取记录返回。[解释器 164–181、214–231](../../ai_new/modules/agent_common/demand_engine/private/_lang.py#L164)在 required 失败后仍允许 runtime.apply 执行。建单的后续写入和派发恰好走这条路径。此处实测的是无效派发请求，未执行空 ID 的后台任务。

**修复验收**　把幂等键绑定到整个建单操作，区分处理中、已落盘、已绑定、派发意图已持久化、失败待修复。只有明确声明的补偿能越过失败继续执行。重试从最后确认的步骤接续或返回可诊断失败。普通工单成功时，必须恰有一张单、一个有效 PM、一份可恢复的派发意图。分别在每次写入前后、进程重启和并发重试下验证，单独保留无需 PM 的审计工单分支。

### P0 事件认领后缺少完成确认

[Runtime 135–188](../../ai_new/modules/agent_common/runtime/private/_core.py#L135)先从队列摘掉一批并写回剩余项，[Hooks 80–110](../../ai_new/modules/agent_common/hooks/private/_hooks.py#L80)才逐条派发。恢复读取失败按空队列处理，持久化异常被忽略。队列上限 200，溢出淘汰最旧事件。对 sessions.finished 实测如下。

- 入队后重建 Runtime，待处理数为 1。认领 1 条、尚未派发时重建，待处理数为 0。
- 连续入队序号 0 至 200，重建后剩 200 条，最早为 1。
- [会话恢复](../../ai_new/modules/agent/sessions/private/_run_pure.py#L580)会重新驱动部分未完成岗位，已完成岗位不在该条件中。重跑会话与重放特定收尾事件语义不同。此实验验证队列恢复窗口，未实测所有补偿路径或生产丢单率。

**修复验收**　业务事件随状态提交进入持久发件箱，消费者按租约领取，成功后确认，超时可重投。每个订阅者按稳定事件 ID 去重，连续失败进入待人工处理队列。满载拒收或施加背压并告警。把现有 [L4 原语演练](../../scripts/lib/layers/l4_resilience.py)扩到真实工单，从写入、认领、执行、确认每个位置中断进程，核对工单最终推进一次。单机可先用 SQLite 对关键状态与发件箱做同事务提交，附件、文本仍可存文件。数据库选型应服从事务边界。

## 4. 证据能支持到什么程度

| 检查 | 观察 | 解读 |
|---|---|---|
| Windows 本地装配与单测 | smoke_boot 计划装配 41 个模块通过。test_idem、test_idem_edges、test_hooks_edges、test_react_mechanisms、test_react_routes 共 75 项通过 | 验证相关机制。与 [metrics](../metrics.json) 文件布局统计 43 个模块口径不同 |
| 静态检查 | 15 个岗位状态机契约、接线、16 个调用方 70 条跨模块边、需求用例关联通过。201 条需求对应 18 个检查项，bench 9 类有 26 条终态断言 | 能发现接线和引用问题。一次实际建单跨越数个独立测试单元 |
| 提交快照未通过项 | 规格双向差集 131 项，含 80 路由、3 事件、48 错误码。断言集中度命中 185 项。1,379 个 test 锚点均未冻结，基线 82 | 三项在 [CI 静态矩阵](../../.github/workflows/ci.yml)中。本地可复现失败，未查询远端 CI。冻结只证明版本身份，需先审查断言质量 |
| 需求问答 | 提交快照 10,121 个应答项，8,279 未指定，30/201 条通过。评审中工作树一次抽样为 6,213 未指定，77/201 条通过 | 本地辅助检查，未接入合入闸。工作树持续更新，问答通过率不能解释为用户任务成功率 |
| 覆盖率 | [配置](../../scripts/coverage.json)对门面要求行、分支 100%，private/_pure.py 为 86% 和 73%，全局仅报告 | 是门槛，未重跑全量覆盖率 |
| 真实模型 | [压缩评测](compressor-golden.md)记录 12/12，[真实工单复盘](compressor-real-ticket.md)记录压缩兜底修复，[真实请求](../llm-concurrency-2026-11-24.md)为 4 路对话 | 有真实使用证据。缺少可复现、带独立结果判定的完整工单成功率、成本和人工介入率 |
| 性能和调度 | [历史 HTTP 样本](perf-baseline-2026-11-25.json)中并发 8 到 128，RPS 约 62 到 72，p95 从 310 毫秒升到约 4.1 秒。另有[跨机演练](../adr/0006-drill-findings.md) | 旧样本只提示需复测，不能换算并发工单数。[dispatch](../../ai_new/modules/agent_common/runtime/private/_core.py#L381)提交本地线程池。节点心跳、租约和作业入口已存在，本次未找到普通工单从远端领取到写入时强制校验租约代次的完整证据 |

[端到端工作流](../../.github/workflows/e2e.yml)的 bench 使用 AI_NEW_STUB。[pass^k 场景](../../scripts/verify_api_e2e.py#L1379)三次建单、对话、结单检查的是闭环稳定性。建议把模拟回归、真实模型能力、故障恢复三类结果独立发布。

## 5. 跟主流方案逐层对照

下表只对照公开能力与交付方式。没有跑相同任务的竞品评测，不能推断能力排名。

| 参照 | 可核实能力 | Hive 应对齐的差距 |
|---|---|---|
| [CrewAI Flows](https://docs.crewai.com/en/concepts/flows) | Flow 组织任务与 Crew，支持状态持久化 | Hive 工单和岗位有更具体的领域约束。需要让第三方在不改内核的情况下新增岗位、工具和验收规则，给出可运行例子 |
| [LangGraph Persistence](https://docs.langchain.com/oss/python/langgraph/persistence) | 按线程保存图状态，支持恢复、人工介入、历史检查 | 用同一运行 ID 关联工单、步骤输入输出、检查点、待提交效果和恢复位置。外部副作用仍需应用保证幂等 |
| [OpenAI Agents SDK](https://openai.github.io/openai-agents-python/human_in_the_loop/) | 工具审批、中断、保存运行状态、批准或拒绝后恢复 | 阶段授权和人工冻结已有基础。补齐按具体动作、具体参数审批，审批过期和重启后恢复 |
| [Dify](https://github.com/langgenius/dify) | 提供 Docker Compose 自托管入口与配置说明 | 一条受支持的安装路径、无密钥演示、可复制的扩展模板、升级回滚比继续扩充岗位更有利于外部采用 |
| [GitHub Copilot 企业治理](https://docs.github.com/en/copilot/concepts/enterprise/governance-controls) | 组织策略和审计日志 | 业务岗位与人的访问权限分开。按用户、项目和工具授权，记录谁授权了哪次执行、产生哪些文件 |
| [AWS AgentCore Runtime](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-sessions.html) | 支持会话级 microVM 隔离 | [隔离台账](../isolation-status.md)记录 Linux bwrap 验证和 Windows 强档缺口。多租户须验证进程、网络、凭据、资源和数据边界，方案可自建或托管 |

### 怎样验证多岗位值得保留

选定一个首发场景，例如“仓库工单 → 修改 → 自动验证 → 提交待审交付件”。抽取 50 张脱敏历史工单，覆盖简单修复、跨模块、需求不全、长上下文、工具失败。设置单 Agent 与 Hive 两组，固定模型版本、工具、初始仓库、预算和停止条件，每题各独立运行 3 次，共 300 次。先用 10 题校准验收器，正式留出集另计，避免看过答案后调判据。

根据隐藏测试、变更范围、产物检查和盲审算首轮验收率、三次全过比例、每张合格单的总成本（含失败与重试）、p95 耗时、人工分钟、错误宣告成功率。参考 [Anthropic 评测方法](https://www.anthropic.com/research/demystifying-evals-for-ai-agents)。按难度分组报告配对差值与不确定性。若复杂单受益、简单单成本上升，则简单单默认单 Agent，复杂单才启用多岗位。若质量和人工成本都无改善，暂停扩岗位，优先打磨最常失败的任务。

## 6. 发布距离与优先级

下表是**从当前起算的条件估算**，假设 4–6 名全职工程师，已有一个明确场景与可接触试点用户，并行推进评测、可靠性和交付。后两阶段估算置信度低。指标是建议的内部退出条件，用户增长、社区规模、认证及采购周期无法由仓库推算。

| 目标 | 估计时间 | 通过条件 |
|---|---|---|
| 受控内测 | 现在 | 隔离环境、可信操作者、可丢弃数据、重要动作人工复核，可手动对账 |
| 对外开源预览 | 2–4 周 | 修复两组 P0 或明确缩小公开执行范围。确定项目许可证，复核第三方资产与仓库历史，移除部署标识和运行样本，给出可重复安装、桩演示、一个完整样例、问题反馈与安全报告入口 |
| 单租户付费试点 | 6–10 周 | 首个场景能比单 Agent 节省人工或提高验收率，双方约定成本和交付时限。故障矩阵无漏推进、无重复关键动作，有审批、预算硬上限、备份恢复、升级回滚、至少两周试运行 |
| 支持规模化开源采用 | 3–6 个月 | 多次版本升级兼容，有稳定扩展规范和贡献流程。建议 10 名外部开发者中至少 8 人能在 15 分钟内独立跑通，3 个外部团队分别完成扩展或升级 |
| 多租户生产服务 | 6–12 个月以上 | 租户身份贯穿存储、队列、缓存、工具、追踪。强隔离不可用时拒绝高风险执行。完成配额计量、删除与审计、压测、告警值班和恢复演练。按约定峰值的 2 倍做突发压测，持续 72 小时做稳定性验证 |

**开源前已有几项可立刻修正的偏差。** 快照未见项目级 LICENSE，需由权利人明确授权范围，见 [GitHub 许可说明](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository)。已跟踪 4 个运行形态 JSONL，README 和演练文档有部署地址，发布前复核内容与历史，不能据此断言已有凭据泄漏。入口要求 Python 3.13，CI 安装 requirements.txt，另有 requirements.lock。README 的 server.token 配置指引与 [HTTP 非回环启动条件](../../ai_new/modules/agent_common/http/private/_server.py#L60)不一致。[test_start.py](../../test_start.py#L35) 的 smoke 仍按 JSON 读取、按组目录枚举模块，服务端使用 YAML，配置加载器读 config.yaml。应以一次干净环境安装和真实 HTTP 冒烟校准文档。ADR 0006 还记录了数据根中的旧契约造成控制台失败，发布包应区分只读版本契约与可写用户状态，并检查版本匹配。

### 下一轮两周

1. 第 1–3 天把下方探针转成长期回归，冻结成功与失败的用户可见终态，确认首个付费场景，抽样 10 张工单。
2. 第 4–8 天修复建单结算、失败后错误派发、收尾事件确认。验证真实重启、重复提交、满队列与存储失败。并行修正安装、示例、公开内容和 CI。
3. 第 9–14 天完成首批配对评测与故障复测，发布质量、成本、恢复三张结果表。再决定扩展多岗位、加强单机或投入分布式。

## 附录　范围与复现

本机仅找到 Python 3.11.3，低于 [正式入口](../../agent_start.py#L16) 3.13 下限。只跑可独立运行的装配、单测、静态检查及进程内实验。未修改版本守卫，未跑完整 3.13 CI、真实模型基准或线上压测。临时根路径过长会影响 Windows 夹具复制，此次给 TMPDIR 指定短路径。关键实验与红项在 git archive 导出的 df852fc2 快照复跑，未改运行时代码。下方脚本用于复现观察结果，使用临时数据、真实需求解释器和文件存储，后台派发只记录请求。推荐在独立的干净快照、Python 3.13 上复验。

将代码保存为临时 Python 脚本，在仓库根目录、项目依赖已安装的环境中运行，确保根目录在 PYTHONPATH。结果中的 normal 为对照组，后两组仅首轮注入故障。

```python
from pathlib import Path
import tempfile,os
from ai_new.modules.agent_common.boot.private._boot import _build
from ai_new.modules.agent_common.boot.private._context import Context
from ai_new.modules.agent_test.private import _fixtures
with tempfile.TemporaryDirectory() as td:
    path=Path(td)/'data'
    _fixtures.stage(path)
    _fixtures.write_config(path,{'server':{'host':'127.0.0.1','port':0},'tickets':{'stall_check':{'enabled':False}}})
    os.environ['AI_NEW_DATA']=str(path)
    ctx=Context(path)
    print('loaded',len(_build(ctx,start_phase=False)))
    launched=[]
    ctx.runtime.dispatch=lambda p:launched.append((p['demand'],p.get('key'),p.get('input'))) or {'ok':True}
    run=ctx.demand_engine.run_callable
    print('project',run('projects-create',{'name':'testmock'})['ok'])
    from ai_new.modules.agent_common.runtime.private._core import Runtime
    rt=ctx.runtime
    rt.clear_hooks()
    print(ctx.hooks.emit('sessions.finished',{'id':'fake','seq':1}))
    print('pending before',Runtime(ctx).pending_hooks())
    print('claimed',len(rt.claim_hooks(1)))
    print('pending after',Runtime(ctx).pending_hooks())
    for i in range(201):
        rt.enqueue_hook('sessions.finished',{'data':{'seq':i}})
    restored=Runtime(ctx)
    print('restored',restored.pending_hooks(),'first',restored.claim_hooks(1)[0]['data']['seq'])
    rt.clear_hooks()
    for name in ['normal','runtime.apply','sessions.spawn']:
        req=dict(project='testmock',title=name,goal='do')
        if name!='normal':
            old=ctx.api.route(name)['fn']
            ctx.api.substitute(name,lambda p:{'ok':False,'code':'injected'})
        for i in range(2):
            launched.clear()
            res=run('ticket-create',req)
            view=res.get('result') or {}
            err=res.get('failed') or {}
            print(name,i, res.get('ok'),err.get('code'),err.get('call'),str(err.get('error'))[:90],res.get('calls'),view.get('id'),view.get('reused'),(view.get('rec') or {}).get('pm'),launched)
            if name!='normal' and i==0:ctx.api.substitute(name,old)
```
