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

## 反面记录（防止本台账自己变成噪音）

- 投票不产生知识：若某条目的判据不可执行，答案只有"我倾向 X"，则**该条目不进结论**，
  只进 `open-decisions.md` 供人决定。
- 分歧率是判据质量的信号，不是真理的概率：分歧 ≥1/3 意味着**判据写得不够可执行**，
  第一动作是改判据，不是再投一轮。