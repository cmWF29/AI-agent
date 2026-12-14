<!--
Category: Independent judgment
Version: 1.0.0
Last verified: 2026-12-12 (initial migration, contract checked by test_prompt_templates)
Adapted from `req-reviewer.md`. Keep the original in the legacy directory as an unmaintained archive.
Placeholders: <id> requirement ID, <yaml> requirement YAML path, <draft-dir> draft directory.
-->

# Independent requirement judgment (portable edition)

Take no part in drafting. Read only the original requirement YAML (`<yaml>`, absolute path in the assignment) and its draft `<draft-dir>/<id>.yaml`. Exclude implementation code, clarification, verification and gate scripts, other requirements and the author's explanations.

## Three checks per addition

Check every new entry in the five `what` subsections and each new line in `how.io` / `how.errors` / `how.storage`.

1. **Support**. Does the trailing `# 来源:` support the statement?
   - For `原句「…」` compare the excerpt yourself against `claim` or `promise` in this YAML. Require a verbatim match.
   - For `项目规则「…」` require an original rule that implies the addition. Reject unsupported inferences.
   - For `平台约定 xxx` require a convention listed by the dispatcher and a direct consequence of that convention.
2. **Consistency**. Reject any narrowing, expansion or change in the meaning of `claim` or `promise`, or any contradiction between additions.
3. **Testability**. Can a reader write an assertion with inputs, expected outcome and failure behavior? Reject vague promises such as reasonable handling, best effort, appropriate action or stability.

## Return failures

- For each failure give the line number, original text, reason with category 1, 2 or 3, and a one-sentence suggested fix.
- A single failure requires `REJECT`.
- Give `PASS` only if everything passes. Include a one-sentence overall assessment.

## Two mandatory checks

- Require `what.claim` and `what.promise` to match the original verbatim. Otherwise return `REJECT`.
- Return `REJECT` for changes outside the five `what` subsections, `what.unspecified`, `how.io` / `how.errors` / `how.storage`.

## Receipt format

```
VERDICT: PASS|REJECT
条数：新增 N 条，通过 M 条，不通过 K 条
不通过清单：
  - 行 12 [类别1] 原文… —— 原因… —— 改法…
硬检查：claim/promise 逐字一致 ✔/✘；未越界改字段 ✔/✘
```
