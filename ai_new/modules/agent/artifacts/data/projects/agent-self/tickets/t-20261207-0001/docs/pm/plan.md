# T-20261207-0001 修复 test_architecture 两处既有基线失败 — 计划

## 1. 目标与边界（受理结论）

**目标**：消除 `test_architecture` 的两处既有基线失败，并在工作分支上留可复验证据。
1. `ai_new/modules/agent/library/private/_pure.py` 存在非 desc 模板串 → 触发“业务文案不得进 .py”架构门禁。
2. `ai_new/modules/agent/sessions/private/_run_pure.py` 的 `import hashlib` → 触发门禁失败。

**边界**（工单原文给定，视为已确认）：
- 必须工作分支 `fix/arch-test-baseline`；**不动 master、不部署、不 push**。
- 生产运行态不要求重启。
- 只动“文案归属与导入”，不改行为语义（中央集权、模块与业务分离；纯函数无默认数据、需求显性化）。
- 归因：改动 771e6653 文案改造后排查发现的遗留问题，非本次回归。

## 2. 验收规格

| ID | 可判定验收 | 证据期望 |
|---|---|---|
| AC1 | 在修改前跑 `python3 scripts/run_tests.py --modules test_architecture`，复现两处失败 | 报告含命令原文 + 失败断言摘要 + 退出码（非 0） |
| AC2 | 修复后同命令全绿 | 同命令输出 + 退出码 0 |
| AC3 | 受影响模块全绿：`test_run_pure` `test_core` `test_library_pure_edges` `test_architecture` | 各模块命令与结果 |
| AC4 | 改任何 .py 后，`python3 scripts/gen_docs.py` 连跑两次，第二次输出『代码-文档同步通过』 | 两次运行输出 |
| AC5 | 只动文案归属与导入，不改行为语义 | 改动点逐条说明 + diff 摘要 |
| AC6 | 交付 `docs/dev/arch-test-fix-report.md`：根因、改动点、测试证据、与现状差异 | 文件存在且四节齐全 |
| AC7 | 分支/推送边界 | 当前分支=`fix/arch-test-baseline`；`git log/status` 证据；无 push |

## 3. 假设与待确认（按最保守合理假设推进）

- A1（假设）：门禁断言原文为准 —— 修法以 `test_architecture` 实际断言为准，不按需求文本臆断；若断言与需求描述冲突，以断言原文为裁决依据，并在报告“与现状差异”节写明冲突点。
- A2（假设）：非 desc 模板串的修法为“迁到数据层 / 改为纯结构”，具体取哪条由门禁断言决定其允许形态；不得为了过门禁而削弱断言本身（除非断言本身属错误基线，此时必须在报告里给出证据与替代断言理由）。
- A3（假设）：`import hashlib` 的处置按门禁规则（禁纯模块引入非纯依赖 / 需白名单声明）执行，不以此改动运行时行为。
- A4（假设）：`gen_docs.py` 首跑可能生成产物，属预期；只提交与本次修复相关的产物变化。
- 待确认（不阻塞）：无用户级不可逆/破坏性/密钥问题需要停等；如遇基线断言本身有误，按 A2 在报告中说明，不停等。

## 4. 分工、交付节奏与依赖

### 4.1 角色与 owner（一交付件一 owner，无重复派）

| 角色 | 阶段路径 | 唯一产出（owner） | 不做 |
|---|---|---|---|
| `developer` | understand → branch → implement → verify → deliver | ① 两处源码修复（`_pure.py` 文案归属、`_run_pure.py` 导入）② `docs/dev/arch-test-fix-report.md`（AC6） | 不改 master、不 push、不动断言基线（除 A2 例外并留证） |
| `reviewer` | understand → verify → deliver（只读，不出代码） | ③ `docs/dev/arch-test-fix-review.md`（AC5 语义不变 + AC7 边界核对结论） | 不改源码、不改 developer 报告正文、不跑破坏性命令 |
| `pm` | plan → split → execute → accept → knowledge → close | `docs/pm/plan.md`、`docs/handoff/current.yaml`、结单与沉淀 | 不写业务代码、不替角色验收 |

不派 tester：AC1–AC4 均为指定脚本命令的可执行复验，由 developer 在 verify 阶段自跑留原文，PM 验收时只核对证据指针；无独立用例设计需求（改动仅文案归属与导入）。若 developer 自查发现需要新增/改写用例，视为范围外，报 PM 而非自行扩题。

### 4.2 交付节奏（串行门禁，阶段门禁未过不进下步）

| 步 | 动作 | 门禁（缺项即退回本步，不进下一步） | 负责 |
|---|---|---|---|
| S0 | 写交接文档 `docs/handoff/current.yaml` | confirmed 每条带 evidence+action；open 给默认假设与 owner | pm |
| S1 | 取证复现：跑未修改前的架构测试 + 定位两处失败断言原文（文件:行号） | 命令原文 + 退出码 + 两处失败摘要；四模块基线是否有范围外失败已判别 | developer |
| S2 | 分支确认/创建 `fix/arch-test-baseline` | `git status/branch` 原文，确认无未提交改动或已显式说明 | developer |
| S3 | 最小改动（两处，按门禁断言允许形态） | diff 仅涉及文案归属与导入；无断言削弱（或按 A2 留证） | developer |
| S4 | AC 逐条复验：AC2 → AC3 → AC4（连跑两次） | 各命令原文 + 退出码；AC4 第二次含『代码-文档同步通过』 | developer |
| S5 | 报告落盘 `docs/dev/arch-test-fix-report.md`（AC6，含根因/改动点/测试证据/与现状差异 + 新增坑/口径段） | 四节齐全且含 S1–S4 证据原文指针 | developer |
| S6 | 只读复核：AC5 语义 + AC7 边界 | 评审结论逐条对应 AC5/AC7，冲突点明示 | reviewer |
| S7 | PM 验收对照 AC1–AC7 | 仅凭系统上报角色终态 + 证据指针；blocked 则记录 reason 不硬结 | pm |

### 4.3 依赖

- 硬依赖（串行）：S0 → S1 → S2 → S3；S3 → S4 → S5；S5 → S6；S6（completed）→ S7。
- 可并行：无。S4 的 AC4 与 AC2/AC3 必须同一次改动后连续执行，不可跳步或重排——`.py` 改动后未跑 gen_docs 即视为 AC4 未验收。
- 外部依赖：仓库内 `scripts/run_tests.py`、`scripts/gen_docs.py` 可执行、git 可用（分支证据）。若 developer 报 blocked 说明脚本或 git 不可用，PM 按外部依赖缺失 rejected 关单，不重派。

### 4.4 缺项反馈方式

developer / reviewer 交付时若缺门禁项，在报告末尾“未完成/缺证据”节列明：缺哪条 AC、缺什么证据、已尝试命令与原始输出、需谁补。PM 只按此派一次明确返工（更新任务书），不重复整份任务书。

## 5. 待核对要点（交 developer 首先取证）

1. `test_architecture` 中两处失败断言原文（文件:行号）。
2. `_pure.py` 中被判定的非 desc 模板串具体位置与文案内容，及数据层文案的既有落点约定（同模块是否有 `_data.py` / 文案表可迁）。
3. `_run_pure.py` 门禁对 `hashlib` 的允许/禁止规则原文（是否要求改 `hashlib` 的替代实现或在纯层禁用）。
4. 现有分支状态：是否已在 `fix/arch-test-baseline`，是否存未提交改动。
5. 四模块基线是否另有既有失败（区分本单范围内外）。

## 6. 交付节奏总览

取证复现 → 分支确认/创建 → 最小改动 → AC 逐条复验 → 报告落盘 → reviewer 只读复核 → PM 对照 AC1–AC7 结单。
