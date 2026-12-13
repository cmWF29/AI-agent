# 判定探针台账（contest log）

> 用途：把"二值判定"从"我觉得"变成"可执行判据 + 多路独立采样 + 分歧率"。
> **多路采样不是真理机**：它只用来摊开可能性空间、暴露判据的模糊边界；
> 结论的合法性来自**可执行判据**，不来自票数。
> 分歧率 ≥ 1/3 一律 `contested`，进人工复核，不许按多数硬判。

## 机制

| 项 | 规定 |
|---|---|
| 适用 | 只有二值问题（真/假、应/不应、能/不能）。开放问题不进本台账，进 `open-decisions.md`。 |
| 采样 | 3~5 路隔离子 agent，同一输入、同一判据、互不可见，各自只回 `yes/no` + 执行证据（命令与原始输出）。 |
| 判据 | 必须可执行：跑测试、跑变异体、解析 AST、比对集合、跑 gate。**"读代码觉得"不算判据，直接作废该路。** |
| 结论 | 取多数；分歧率 ≥ 1/3 → `contested`，不采纳多数，转人工。 |
| 记账 | 每条：问题 / 判据（命令）/ 各路结论 / 一致性 / 最终处置。 |

一致性 = 一致路数 / 总路数。

## 已判条目

### C-001 28 个 view 的 1472 条答案，是否存在"锚点复用凑数"

- 判据（可执行）：`python scripts/gate_assertion_diversity.py` 的 `scan_concentration`——
  同一 `verified_by` 被 >10 条答案共用即判"该锚点不可能逐步证明这些步"。
  辅助判据：`docs/demand-mutants/<id>.yaml` 若存在，看该锚点能否杀死对应变异。
- 各路结论：**未起 3 路 agent**。理由：判据是纯机械集合运算，重复执行结果恒等，
  多路采样只会得到同一输出——**这不是"多路"能增加信息的问题**，起 agent 是浪费。
  实际由本机执行一次判据（退出码 + 命中清单）。
- 一致性：判据确定性 → 记为 1.0（机械判定，不适用采样）。
- 结果：**28/30 被打回**（仅 `platform-contract`、`platform-ui-contract` 未被集中度命中）。
  典型：`view-*` 共 1472 条答案、仅 43 个不同锚点；单锚点最多承载 140 条。
- 处置：28 条从 "pass" 降级为 `contested`，列入"逐视图拆 (kind, ref)"队列；
  `gate_assertion_diversity` 已把该判据常态化（`--selftest` 含反例）。

### C-002 `*_loads_via_gate` 两处 meta-anchor：删还是换

- 判据（可执行）：`python scripts/gate_demand_assertion.py` 的 `_is_meta_test`——用例函数体
  出现 `evaluate_demand(`/`demand_body_text(`/`resolve_anchor(`/`classify_answer(` 且不引用
  任何 `ai_new` 实现符号 → 判 meta。
- 结果：`platform-contract`、`platform-ui-contract` 各命中 1 处。
- 处置（待 3 路确认，见下）：
  - 选项 A 删用例 + 换锚（会丢"答案整块丢失"的保护）；
  - 选项 B 保留用例，但把它从行为题的 `verified_by` 撤下（改挂维度专用用例）。
- 当前临时处置：B（保留保护、不作证据），列为 `contested` 待复核。

### C-003 `gate_copy` 30×3 重复句

- 判据（可执行）：`python scripts/gate_copy.py` 逐文件列出重复句；对每条句子判
  "去掉它，该需求 what 是否仍能推出该步"（可执行子判据：删句后 `demand_body_text` 是否
  仍覆盖 `do` 里该步的输入/输出名；覆盖则成立、需改写为本文特有表述；不覆盖则删）。
- 状态：**pending**（需 3 路 × 90 句，成本高，排在需求清零之后）。
- 处置：进 `docs/open-decisions.md` 之外的执行队列，不改判据。

## 待判队列（每项都给了可执行判据，起 3 路 agent 时直接用）

| ID | 二值问题 | 判据（命令） | 路数 | 状态 |
|---|---|---|---|---|
| C-004 | `undeclared_behavior=131` 中每条"是否应有需求声明" | `python scripts/gate_spec_conformance.py --explain <kind>:<name>` → 输出该实体的注册点、调用方、是否对外可见；对外可见(route/facade)且被前端/HTTP 调用 → yes | 3 | pending |
| C-005 | `errcode 48` 中每条"是否属于平台豁免" | 同上；实体定义在 `agent_common/api/**` 且只由注册表内部抛出 → 豁免 yes | 3 | pending |
| C-006 | 每需求"首个变异点能否杀死其主断言" | `python scripts/gate_mutation_discrimination.py --only <id>`（清单存在时） | 3 | blocked（清单为 0） |

### C-004 `undeclared_behavior=131` 逐条判"是否应当有需求声明"（3 路隔离，结果 contested）

- 判据：三条可达性证据 —— E1/D2/X1 有 HTTP 或前端调用点 → 必须有声明；E3/D3/X2 仅注册表内部 → 豁免；
  D1 已被现有需求覆盖 → 不需新增。每条结论须绑定 file:line 或命令输出。
- 输入：同一提交 `df852fc2`，`ai_new/modules/agent_common/api/data/platform-routes.yaml`、
  `api/private/_registry.py`、`capability-routes.yaml`、206 个需求 yaml。三路互不可见（事后确认三路均未读到彼此产物）。
- 各路结论（yes=应有声明 / no=豁免）：
  - A1：yes 37 / no 94 / 未定 0（以 `_registry` 对 `platform:http` 的准入拦截为出口判据）
  - A2：yes 126 / no 1 / 未定 4（以路由契约存在与异常序列化路径为判据）
  - A3：yes 123 / no 5 / 未定 3（以全仓外部调用者为判据）
- 一致性：逐项 unanimous 34 / contested 90 / undecided 7；两两分歧率 A1↔A2 **70.1%**、A1↔A3 **69.5%**、A2↔A3 3.2%。
  **≥1/3 → 全 90 条记 contested，不采纳任何多数结论**。
- 根因：90 条里 77 条 route 的分歧同源——「进程内能力路由（HTTP 被 `_authorize` 拒、前端零字面调用）
  算不算对外行为面」。三个判据对"对外可见"取的不是同一个事实。
- 最终处置：不产出补声明队列；根因提为 **OD-005**（`docs/open-decisions.md`），由平台模型定义权拍板；
  拍板后判据即可机械执行，不再需要多路。明细见 `docs/triage-undeclared-contested.tsv`，
  合并报告 `docs/triage-undeclared-merge.md`。

### C-100 28 条 view 锚点改造后的复盘（判据：集中度 + 变异杀死）

- 判据：`scan_concentration(limit=10)` 不再点名 + `gate_mutation_discrimination --demand <id>` 有 killed。
- 结果：28/28 不再点名，单锚点 max=10；mutation 83/83 killed（27 view ×3 + view-forms ×2）。
- 途中两次判据失效（都是"选错了观测面"，不是采样问题）：
  ① view-forms 无 `view_spec` 契约，M2 改 `_engine.py` key 匹配对其 survived；
  ② 7 个 view 的 M1 被 AST 误选为测试不断言的 subheading → survived。
  改法是换观测面（`empty.text`/`data.as`/`form.id`/逐字 heading），不是放宽判据。
- 记录：这两次 survived 是**断言太弱**的证据，不是"变异点难写"。

### C-301 / C-302 batch 批变异复盘

- C-301（platform-ui-contract）：单点变异 survived，因为同一令牌在 yaml 里重复 5 处，
  子串断言杀不死单点损坏；改 `count:5` 全量替换后 killed。
  → 语义：断言若只覆盖"存在性"，对重复出现的字段没有区分力。
- C-302（命令口径）：`gate_mutation_discrimination.py` 只认 `--demand <id>`，
  `--only` 是 `gate_demand_qa.py` 的参数，混用 exit=2。
  → 记录在案：任务书模板写错过一次，两个 agent 独立撞上。

### C-401 47 条 demand_engine/tickets/nodes 闭合：qa 过、copy 闸红

- 判据：`gate_demand_qa --only` 逐条 exit=0（47/47）+ `gate_copy` 对同一批文件 0 违规。
- 结果：47/47 qa 通过，但 `gate_copy` 在该批 47 个文件上命中 **733 条**（C8/C9），
  原因是闭合时 47 个文件共用同一段"闭合补写模板"。
- 处置：**这 47 条不算 clean pass**，进"模板话术改写"队列；
  在改写前，`gate_copy` 的红源就是它们（28 view + 2 platform 已 0 违规）。

### C-402 93 条 VM 闭合需求落 Windows：1/93

- 判据：`gate_demand_qa --only <id>` 在 Windows 实测 exit=0 才算 pass。
- 结果：pass **1 / 93**。主因是题库漂移（need 涨、答案没涨；`Q.log.*` 8 题无答案），
  少数是 `na.by` 非正文逐字子串（3 条 / 24 题）。
- 语义：**VM 绿不具有跨机权威性**——题库文件与需求 yaml 同仓，跨机比较必须固定同一提交，
  否则"绿"只是那个提交的绿。这条此后作为落盘复跑的唯一口径。

## 反面记录（防止本台账自己变成噪音）

- 投票不产生知识：若某条目的判据不可执行，答案只有"我倾向 X"，则**该条目不进结论**，
  只进 `open-decisions.md` 供人决定。
- 分歧率是判据质量的信号，不是真理的概率：分歧 ≥1/3 意味着**判据写得不够可执行**，
  第一动作是改判据，不是再投一轮。