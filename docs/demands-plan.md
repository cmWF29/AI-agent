# 需求语义化：工作清单

一份可执行的分阶段清单。需求逐条清单在 `docs/demands-migration.md`（204 行），问题在 `docs/demand-question-bank.yaml`。

## 阶段

| 阶段 | 内容 | 状态 | 产出 |
| --- | --- | --- | --- |
| P0 | 立规矩：术语与边界设计、统一 yaml 形态、判定规则 | ✅ 完成 | `demand-semantics.md`、`demand-yaml.md`、`demand-questions.md` |
| P1 | 起库：问题库结构与首批 base 问题 | ✅ 完成（48 题 / 10 base） | `demand-question-bank.yaml` |
| P2 | 敲定 base 问题集（与人对齐边界） | ⬜ 进行中 | 本文件下方"待定" |
| P3 | 逐条迁移：demand_engine 家族 | ✅ 5 / 待补余量 | 5 条 yaml 已改 |
| P4 | 逐条迁移：channel / session | ⬜ | — |
| P5 | 逐条迁移：ticket / timer / secretary | ⬜ | — |
| P6 | 逐条迁移：其余模块（config / nodes / library / cloud / projects / artifacts / auth / runtime / clock …） | ⬜ | — |
| P7 | 全量复扫：按最新题库重算欠答，旧需求退回未迁移 | ⬜ | 覆盖率报告 |
| P8 | 一次性收口：门禁 + 契约用例重生成 | ⬜ | L0 全绿 |

## 工作方法（每条需求）

1. 读原文：`title` 承诺了什么。
2. 顺着 `call` 读路由：真做了什么、返回什么、错误码有哪些、被谁引用。
3. 写回 yaml：`means` / 每步 `why·reads·writes·on_fail` / `outcomes` / `gaps`。
4. 按题库自检：命中 `applies_to` 的题逐条回答；答不出 → 进 `gaps`。
5. 读的时候冒出新问题 → 立刻入库（`raised_while` 写清来源）。

## 进度口径

- 完成 = 该条需求命中题库的题**全部**有答案或明确进 `gaps`，且 yaml 里没有"代码细节未抽取"的残留。
- 进度不是"改了多少文件"，是"欠答多少题"。204 条 × N 题，随题库增长，分母会变大——这是设计，不是退化。

## 待定（P2）

- base 问题的边界原则：是"不问一定出事"，还是"答不出也要写明为什么不可能"？
- `Q.data.empty`、`Q.term.unit`、`Q.fail.silent`、`Q.act.order` 是否升为 base。
- 是否需要"反驳式"问题（"这条需求能不能删掉，删了谁会坏"）作为独立一组。

## 题库规模测算（2026-12-10）

用 `applies_to` 谓词对 204 条求值，49 题（10 base）当前命中情况：

| 指标 | 值 |
| --- | --- |
| 需求数 | 204 |
| 题目数 | 49（base 10） |
| 待答总数 | 5,959 |
| 每条最少 / 中位 / 均值 / 最多 | 22 / 23 / 29.2 / 48 |
| 从未命中的题 | 0 |

也就是说，**这一轮迁移的真实分母是 5,959 个答案，不是 204 个文件**。题库每加 10 题，分母大约再涨 1,000～1,500。

进度按"已答 / 应答"计：已迁移的 5 条需求约 130 题，占 2.2%。
