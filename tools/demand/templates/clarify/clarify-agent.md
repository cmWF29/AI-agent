<!--
模板类别：澄清（clarify）
模板版本：1.0.0
最近验证：2026-12-12（迁移重写首版；由提示词模板回归 test_prompt_templates 做契约校验）
取代关系：本文件由旧模板 `clarify-agent.md` 迁移并重写而来；旧文件保留在原模板目录不删除，仅作历史归档，不再维护。
占位符：<repo> 仓库根；<id> 需求 id；<yaml> 需求 yaml 路径；<out-dir> 产物目录；<rules-doc> 流程规则文档；<question-list-command> 题单生成命令；<qid> 题号。
-->

# 澄清 Agent 提示词模板（对外可用版）

必读：`<rules-doc>`（按派发方指定章节照做）；该条需求原文 `<yaml>`；题单：`<question-list-command> <id>`。
范围：`<id>`。
产物：`<out-dir>/<id>.clarify.json`。
边界：不读任何代码（`.py` / 测试 / 其它需求 yaml / 其它产出 / 对话历史）；不碰其它批 `<id>`；不读门禁判定实现及其锚点解析逻辑；不改任何 yaml；不把 unspecified 改写成 na；批量改动写脚本。

答案四类：`answered` / `partial` / `na` / `unspecified`。

- **derivation 必填**：每题一条，逐字段扫 `title` / `description` / `do`（含 `with`、`get`）/ `expect`（`given`、`calls`、`payload`、`promise`）/ `view`（若有）/ `tags` / `id`，记录命中或未命中。
- **partial 必写**：能推出部分答案的，给「可推出的部分 + 剩余缺口」两部分；不许整题判 unknown。
- **产物键**：`answers[qid] = {value, status, gap, verified_by, evidence}`；partial 用 `value` 写可推出的部分（可代入求值），`gap` 写「已能推出 A；仍缺 B」，`status` 写 `partial`。
- **锚点口径**：`verified_by = state:<repo-relative-yaml-path>::<逐字片段>`，`evidence[].file` 同口径；`value` 只有三种形态：具体值 / `"unknown"` / `"na"`。
- **unknown**：仅在穷尽全部字段后仍无依据时使用，`gap` 必须写成「已能推出 A；仍缺 B」；只写「需求未声明 X」视为废答。
- **禁复述题面**：不许把题面换个说法当答案；引用必须逐字，锚点行号必须对得上。
- **禁 na 减量**：`na` 的 `by` 必须逐字引用需求里排除该维度的句子；泛泛理由不算依据。
- 禁读代码、禁读门禁。
- 产物路径：`<out-dir>/<id>.clarify.json`。

## 输入边界：yaml 有 what/how 两段时只读 what

需求 yaml 若已拆成 `what:`（语义）与 `how:`（编排与实现契约），澄清 Agent **只读 what**：
`claim` / `promise` / `observable` / `forbidden` / `inputs` / `errors` / `nfr`。

`how:` 下的 `route` / `do` / `expect{given,calls,payload}` / `io` / `errors` / `storage` / `view`
是核对 Agent 与引擎的输入，读了就等于看实现契约，答出来的缺口会被实现细节污染。

what 里没写的维度就是缺口，如实写 `unknown` 或 `partial` + `gap`，不许去 `how` 里找答案补上。
