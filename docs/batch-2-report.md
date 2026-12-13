# 第二批（commit df852fc2 之后）执行报告

所有数字均来自 Windows 本机 `E:\AI\hive-ai` 实测，命令与退出码写在对应小节。
**本轮未出现"全绿"：红项逐条列在第 6 节。**

---

## 1. 判定探针：undeclared_behavior=131 三路分诊 → 失败（contested）

三路隔离子 agent，同一提交 df852fc2、同一份输入、互不可见，各自给二值判定
「该行为是否应当有需求声明」。

| 路 | yes（declare/existing） | no（exempt） | 未定 |
|---|---:|---:|---:|
| A1 | 37 | 94 | 0 |
| A2 | 126 | 1 | 4 |
| A3 | 123 | 5 | 3 |

- 逐项：unanimous **34** / contested **90** / undecided **7**
- 两两分歧率：A1↔A2 **70.1%**、A1↔A3 **69.5%**、A2↔A3 3.2%
- 判定：分歧率 ≥ 1/3 → 90 条全部 `contested`，**不采纳任何多数结论**（"两票对一票"不作数）
- 根因单一：77 条 route 的分歧全在同一个谓词——「进程内能力路由（`platform:http` 被
  `_authorize` 拒、前端零字面调用）算不算对外行为面」
- 处置：提为 **OD-005**（`docs/open-decisions.md`），由平台模型定义权拍板；拍板后判据可机械执行
- 明细：`docs/triage-undeclared-contested.tsv`（131 行，三路结论并列）、
  `docs/triage-undeclared-merge.md`（合并报告）、`docs/triage-undeclared-A{1,2,3}.yaml`（原始证据）

**没有产出「补声明队列」，因为产出它就要先替用户回答 OD-005。**

---

## 2. 28 条 contested 需求（锚点复用凑数）→ 改造完成并落地 Windows

判据：同一锚点被 >10 条答案共用即红（`gate_assertion_diversity.scan_concentration`）。

改造前：`view-*` 共 1472 条答案、仅 43 个锚点、单锚最高 140 条。
改造后（Windows 实测）：

- `python scripts\gate_demand_qa.py --only <id>` × 28 → **28/28 exit=0**
- 单锚点最大共用 **≤10**
- 28 条不再被 `scan_concentration` 点名；全库集中度命中 185 → **115**
- `python scripts\gate_mutation_discrimination.py --all` → **demands=14 killed=14 红=0，exit=0**
  （view 侧 28 条各自 2~3 个变异点，合计 83 killed：27 个 view ×3 + view-forms ×2）

变异点覆盖：路由响应字段（heading / empty.text 空态原因 / data.as / section.kind / form.id）、
路由匹配 return、错误码 `no_view`。

---

## 3. gate_copy 113 条文案 → 已修，但全库仍红（红源换成了别的簇）

- 实测基线 **113 条**（28 view 各 3~4 + platform 两份各 9），裁定 **删 28 / 改写 85**，
  台账 `docs/copy-triage.md`（278 行）
- 30 个文件（28 view + 2 platform）：**0 违规**
- `python scripts\gate_copy.py --self-test` → **PASS（21 条注入全中、0 误判）**
- 但 `python scripts\gate_copy.py` → **exit=1**，733 条 `where` 全部落在**另一簇**
  （node-bind 16、node-configure 16、archive-gc 14、ticket-* 各 12…）——
  即 demand_engine/tickets/nodes 那 47 条闭合时用了同一段闭合模板话术。
  这是**红源转移，不是修好了**。

---

## 4. 100 条 VM 闭合需求落回 Windows → 事实是 1/93 通过

VM 上跑绿不等于 Windows 跑绿，实测证实了这一点。

- 落地：store 35 / projects 19 / cloud 24 / config 22 共 100 条，其中 7 条与
  demand_engine 簇的 47 条 id 重叠（api-notify、api-snapshot、health-live、
  runtime-params、ticket-list、ticket-split、ticket-stall-scan），按"保留已验版本"跳过，
  实落 **93** 条（`docs/ledger-landed-batch-ids.txt`）
- 逐条 `python scripts\gate_demand_qa.py --only <id>` → **pass 1 / 93**
- 失败主因（实测 `artifacts-index`）：题库在 df852fc2 相对闭合基线 5a0ed009 发生漂移，
  新增维度（`Q.log.body/maxlen/rotate/sensitive/level/fields/place/fail` 等）在需求里
  没有答案；已答部分的 `na.by` 也不是需求正文的逐字子串
  （例：`by: ai_new/modules/agent/artifacts/private/_pure.py:176`）
- 结构性问题：93 条里只有 3 条是"na 的 by 未逐字命中"（24 条 Q.log），其余 89 条是
  **need 涨了、答案没涨**（如 need=38 而 answered=24）
- 因此这 93 条一条也不算 pass（1 条通过），台账 `docs/demand-answer-ledger.md` 已按此口径重算

---

## 5. 变异清单从 0 到真跑：已点亮

- `docs/demand-mutants/` 现有 **42 条需求的清单**（14 条来自 batch 批，28 条来自 view 批）
- `python scripts\gate_mutation_discrimination.py --sample 5` → **killed 5/5，GATE PASS，exit=0**
- `python scripts\gate_mutation_discrimination.py --all` → **demands=14 killed=14 红=0，exit=0**
- CI 条件：`.github/workflows/ci.yml` 的 `if: hashFiles('docs/demand-mutants/*.yaml') != ''`
  现在为真 → **mutation job 不再 skipped**
- 🔴 命令口径纠错：变异闸的参数是 `--demand <id>`，不是 `--only`（`--only` 属 `gate_demand_qa`）。
  我上一批的任务书写错了，两个 agent 都撞上并记录（C-302）

---

## 6. 当前红项（照实，read as red）

| 项 | 状态 | 证据 |
|---|---|---|
| `gate_demand_qa` | exit=1 | red 123/201，pass=78，need=10121 answered=4570 unspecified=5294 |
| `gate_assertion_diversity` | exit=1 | 集中度命中 115（存量 `expect:1`：artifacts-read 22/30、artifacts-write 64/64…） |
| `gate_change_coupling` | exit=1 | R2：`artifacts-list`/`asr-transcribe`/`auth-*`/`channel-tail` 等只改了 answers，what/how 没动 |
| `gate_copy` | exit=1 | 733 条，全部在 demand_engine/tickets/nodes 47 条（共享闭合模板） |
| `gate_assertion_freeze` | 未解 | 需 commit 引用，与"冻结口径"冲突，等 OD-001 |
| undeclared_behavior | 131 未收敛 | 90 条 contested，等 OD-005 |

通过：`gate_demand_assertion` exit=0、`gate_spec_conformance` exit=0（unstructured 7755 → 5294，
棘轮只许降）、`gate_mutation_discrimination` exit=0、`gate_copy --self-test` PASS。

---

## 7. 需求账本口径（`docs/demand-answer-ledger.md`）

`rows=201 pass=78 contested=0 blocked=123 unimplemented=0`，
`need=10121 answered=4570 real_assertions=4695`。

pass=78 的构成：28（view 改造后不再集中）+ 47（demand_engine/tickets/nodes，qa 通过）
+ 2（platform 两份契约）+ 1（93 条里唯一通过的那条）。
**其中 47 条同时触发 `gate_copy` 与（部分）`gate_change_coupling` 红**，因此
"pass"仅是 qa 口径的 pass，不等于该批已达标 —— 见第 6 节。

---

## 8. 本轮改动边界

- 未 commit / 未 push（本报告写完后由 Organizer 统一提交）
- 每个子 agent 的产物都以独立包交付并用 sha256 核对（B 包 66453 B，
  `2a3b7c3a…d25399a4`），未使用任何 agent 的"口头结论"作为数据来源