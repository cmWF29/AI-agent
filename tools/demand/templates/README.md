# 需求工程提示词模板（对外可用版 v1）

本目录把需求治理流程的提示词资产统一为**六类**，由旧模板目录迁移并重写：去除本机绝对路径与具体内部 id，统一用 `<repo>` / `<id>` 等占位符，可直接复制到其它仓库使用。

## 六类与来源映射

| 类别 | 目录 | 迁移自旧模板（basename） | 用途 |
|---|---|---|---|
| 澄清 clarify | `clarify/` | `clarify-agent.md`、`req-answerer.md`（重答变体） | 按题单澄清需求正文，产出 `answers` / `gaps` |
| 复核 review | `review/` | `clarify-review-agent.md` | 逐题复核澄清答案，给 `keep` / `redo` 与依据 |
| 核对 verify | `verify/` | `impl-verifier.md` | 实现符合性核对，产出 `missing` / `undeclared` / `conflict` drift |
| 修复 fix | `fix/` | `req-writer.md` | 需求正文补写 / 修复草案，逐条带来源 |
| 评审 judge | `judge/` | `req-reviewer.md` | 独立评审需求草案，给 `PASS` / `REJECT` |
| 派发 dispatch | `dispatch/` | `dispatch-template.md` | 派发提示词四要素，不复述规则 |

说明：修复类当前由「需求撰写 / 补写」模板承载（修复的是需求正文草案）；若后续新增「按核对结论修改实现代码」的修复 Agent，在 `fix/` 下增补对应模板即可，六类目录结构不变。

## 占位符约定

| 占位符 | 含义 |
|---|---|
| `<repo>` | 目标仓库根目录（迁移后由使用方替换为实际路径） |
| `<id>` | 需求 id；`<parent-id>` 为继承的父需求 id |
| `<yaml>` / `<parent-yaml>` | 需求 yaml / 父需求 yaml 的仓库相对路径 |
| `<out-dir>` | 澄清、核对等产物输出目录 |
| `<draft-dir>` | 需求草案输出目录 |
| `<rules-doc>` | 流程规则文档（原流程规则文件的对外占位） |
| `<question-list-command>` | 题单生成命令（由使用方按自身工具链替换） |
| `<clarify-gate-command>` / `<impl-gate-command>` / `<draft-validate-command>` | 澄清门禁 / 实现核对门禁 / 草案校验命令 |
| `<template-path>` | 派发时必读的模板文件路径 |
| `<qid>` | 题库题号；`<suffix>` 为产物文件后缀 |

## 取代关系

- 旧模板目录**保留不删**，仅作历史归档，不再维护；每个新文件头部注释都注明了它取代的旧模板 basename。
- 迁移只改「路径与 id 脱敏、占位符统一、措辞合规」，保留原模板的约束密度与字段契约（四态、锚点口径、来源三分类、drift 三类、回执格式等）。
- 旧目录与本目录若出现不一致，以本目录为准；切换引用由流程规则文档的指向更新完成。

## 回归测试

测试私有目录下的 `test_prompt_templates.py` 用固定 fixture（一份含未知维度的需求 yaml + 题单）渲染并校验本目录模板：

- 无条数预期词（不预设固定答题条数）；
- 无「不许空手而归」类强制作答措辞；
- `unknown` / `partial` 缺口必须带「已能推出 A；仍缺 B」；
- `na` 必须带逐字 `by`；
- `derivation` 非空；
- 模板可渲染、对外脱敏（无盘符绝对路径、无具体内部 id）、六类必备契约标记齐全。

`scripts/test_prompt_templates.py` 仅为薄壳入口；测试实体在 private 目录，可被 `scripts/run_tests.py --modules test_prompt_templates` 直接调用。

## 附：流程规则文档 §6 指向更新建议（供主控采用，本目录不自动改规则文档）

建议把流程规则文档 §6「派发模板」末尾的模板文件清单与派发示例，替换为下面这段（路径均为仓库相对路径，使用方按 `<repo>` 落地）：

```
模板文件统一收敛到 tools/demand/templates/，按六类组织：
- 澄清：tools/demand/templates/clarify/clarify-agent.md（首答）、clarify-reanswer.md（重答）
- 复核：tools/demand/templates/review/clarify-review-agent.md
- 核对：tools/demand/templates/verify/impl-verifier.md
- 修复：tools/demand/templates/fix/demand-fix-agent.md
- 评审：tools/demand/templates/judge/demand-review-agent.md
- 派发：tools/demand/templates/dispatch/dispatch-template.md

派活只写「必读 tools/demand/templates/<类别>/<文件>.md」，模板内容不在提示词里复述；
模板改了要同步本节指向。旧模板目录保留归档，不再作为派发入口。
```
