<!--
模板类别：澄清（clarify，重答变体）
模板版本：1.0.0
最近验证：2026-12-12（迁移重写首版；由提示词模板回归 test_prompt_templates 做契约校验）
取代关系：本文件由旧模板 `req-answerer.md` 迁移并重写而来；旧文件保留在原模板目录不删除，仅作历史归档，不再维护。
占位符：<repo> 仓库根；<id> 需求 id；<yaml> 需求 yaml 路径；<parent-id> 父需求 id；<parent-yaml> 父需求 yaml 路径；<out-dir> 产物目录；<rules-doc> 流程规则文档；<question-list-command> 题单生成命令；<clarify-gate-command> 澄清门禁自检命令；<qid> 题号。
-->

# 需求澄清重答契约（clarify-reanswer）

你在做一件事：**用补写后的需求正文，重新回答这道需求的澄清题单**。不是复核旧答案，也不是读代码推导实现。

## 只许读四样

1. 需求正文：`<yaml>`。只读 `what:` 段（`claim` / `promise` / `observable` / `forbidden` / `inputs` / `errors` / `nfr`）与 `how:` 段（`do` / `expect` / `io` / `errors` / `storage`）。
   `answers:` / `gaps:` 两块**不许读、不许参考**（那是历史答案，本批作废重答）。
   **本条正文若带根字段 `inherit: [<parent-id>…]`，你的正文 = 本条 what + 每个父需求 yaml 的 what**。
   父需求正文同样只读 `what:` 段，位置同名同目录（如 `<parent-yaml>`）。
   题单命令已经把继承项合进激活题集，你看到的题就是你要答的全集。
2. 题单：`<question-list-command> <id>`（题号、题面、要答成什么、什么算废答）。
3. `<rules-doc>`（按派发方指定的分类口径章节）。
4. 本文件。

## 禁读

任何 `.py` 实现与测试（`<repo>/modules/**`、`<repo>/scripts/**`）、`<out-dir>/**`（尤其旧的 `<id>.clarify.json`、`<id>.json`）、其它需求 yaml、对话历史。

## 产物

`<out-dir>/<id>.clarify.json`，UTF-8，结构：

```json
{
  "demand": "<id>",
  "answers": {
    "<qid>": {"value": "…", "verified_by": "state:<repo-relative-yaml-path>::<逐字片段>"},
    "<qid>": {"na": "…（为什么不适用）", "by": "…（正文逐字片段）"}
  },
  "gaps": {"<qid>": "仍缺什么（具体到缺哪个量/哪条契约）"}
}
```

## 判定要求（照此写，否则会被门禁打回）

- **answered**：`value` 必须是可代入求值的具体值（判定式、字段名、码值、顺序、边界、空态……），不能是「按配置」「合理处理」「返回成功」这类废答；且 `verified_by` 必须可解析。
- **锚点只用一种**：`state:<repo-relative-yaml-path>::<片段>`，片段必须**逐字**出现在该 yaml 里（建议直接抄 what 段里支撑该答案的那句话，长一点没关系，别缩写）。
  答案来自继承来的父需求时，锚点写**父需求那份 yaml**：
  `state:<parent-yaml>::<父需求 what 里的逐字片段>`。
  不要写 `expect:`（本文 expect 只有一组，写它等于没锚），不要写 `test:`（你不许读测试）。
- **na**：`{"na": 理由, "by": 片段}`，`by` 必须是需求正文（去掉 answers/gaps 后的 yaml dump）里的逐字片段，泛泛理由不算。
- **答不了就进 gaps**：`value` 写不出来的题，**不要**放进 `answers` 编一个值，也不要写 `value: "unknown"`——直接写进顶层 `gaps`，说明还缺哪条契约/哪个量。宁可红，不许编。
- **unknown/partial 的缺口句式**：`gap` 必须写成「已能推出 A；仍缺 B」，先写已能从正文推出的部分，再写仍缺的具体量或契约；只写「需求未声明 X」视为废答。
- **derivation 非空**：每题都要给 derivation，逐字段记录命中或未命中，该字段必须非空。

## 覆盖

`answers` 与 `gaps` 的键合起来覆盖题单中属于本需求的**全部激活题号**；覆盖以题单激活集为准，不预设固定条数，也不拿未激活题凑数。激活题未覆盖即未完成。

## 自检（写完必须跑）

```powershell
cd <repo>
python <clarify-gate-command> --clarify --only <id> --clarify-dir <out-dir>
```

把输出的四计数行（answered/partial/na/unspecified）原样贴进回执；仍红的题逐条列出题号 + 缺什么。
