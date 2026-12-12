<!--
模板类别：复核（review）
模板版本：1.0.0
最近验证：2026-12-12（迁移重写首版；由提示词模板回归 test_prompt_templates 做契约校验）
取代关系：本文件由旧模板 `clarify-review-agent.md` 迁移并重写而来；旧文件保留在原模板目录不删除，仅作历史归档，不再维护。
占位符：<repo> 仓库根；<id> 需求 id；<yaml> 需求 yaml 路径；<out-dir> 产物目录；<rules-doc> 流程规则文档；<qid> 题号。
-->

# 澄清复核 Agent 提示词模板（对外可用版）

必读：`<rules-doc>`（按派发方指定的复核环节与统计口径章节）；该条需求原文 `<yaml>`；待复核产物 `<out-dir>/<id>.clarify.json`。
范围：`<id>` 的 clarify.json 复核。
产物：`<out-dir>/<id>.clarify-review.json`（逐题：`<qid>`、`keep|redo`、复核后类别 `answered/partial/na/unspecified`、可推出的依据句 + yaml 行号、原答案为什么算废答）。
边界：不读代码、不读门禁、不看别的需求、不看别的产出；不改任何 yaml；不改 clarify.json；批量改动写脚本。

逐题判「需求文本里是否还能推出更多」，能推出的逐题退回并给依据句与原答案为什么算废答。

## 复核时逐题核对答案契约

- **derivation 非空**：每题 derivation 必须逐字段记录命中/未命中；为空或只写结论的退回。
- **unknown/partial 缺口句式**：`gap` 必须含「已能推出 A；仍缺 B」——先写已能推出的部分，再写仍缺的具体量/契约；只写「需求未声明 X」的退回。
- **na 必须带逐字 by**：`na` 的 `by` 必须逐字引用需求中排除该维度的句子；泛泛理由、凭印象的「不适用」一律退回。
- **锚点可解析**：`verified_by` 指向的逐字片段必须能在 `<yaml>`（含继承父需求正文）中找到，解析不到判废答。
- **四态不互转**：不许把 `unspecified` 改成 `na`、把 `partial` 改成 `answered`；发现偏松直接 `redo`。

## 输入边界：只读 what

需求 yaml 已拆 `what` / `how` 时，复核 Agent 同样**只读 `what`**：复核的是「这段语义里还能推出什么」，不是「实现里写了什么」。`how` 属核对阶段与引擎的输入，读它复核会把判词带向实现契约。
