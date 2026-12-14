<!--
Category: Requirement drafting and repair
Version: 1.0.0
Last verified: 2026-12-12 (initial migration, contract checked by test_prompt_templates)
Adapted from `req-writer.md`. Keep the original in the legacy directory as an unmaintained archive.
Placeholders: <repo> repository root, <id> requirement ID, <yaml> requirement YAML path, <draft-dir> draft directory, <out-dir> output directory, <rules-doc> process rules, <question-list-command> question list command, <draft-validate-command> draft validator.
-->

# Requirement drafting and repair (portable edition)

Read only the following inputs, in order.

1. The requirement YAML `<yaml>`
2. The question list from `<question-list-command> <id>`
3. `<rules-doc>`
4. The exact project rules supplied this round. Never paraphrase them.

Reading implementation (`<repo>/modules/**/*.py`, tests or frontend), `<out-dir>/**` (clarification, verification or judgments), gate scripts (`<gate-script-glob>`), other requirement YAML or conversation history invalidates the draft.

## Output

Write a **complete copy** of the YAML to `<draft-dir>/<id>.yaml`. Preserve all bytes outside these permitted edits.

- Preserve `what.claim` and `what.promise` verbatim, including punctuation.
- Add entries to `what.observable` / `what.forbidden` / `what.inputs` / `what.errors` / `what.nfr` and add `how.io` / `how.errors` / `how.storage` sections.
- You may split a sentence into two entries if each is a contiguous substring of the original.
- `what.unspecified` must be a list of the names of subsections still missing. Remove completed subsections from it.
- Keep all other fields unchanged, including `id` / `title` / `tags` / `enabled` / `callable` / `on` / `effects` / `answers` / `gaps` / `how.do` / `how.expect` / `how.view` / `how.route`.

## End each addition with one of these source comments

```yaml
- '端点路径含 .. 穿越段时整次保存被拒'   # 来源: 原句「端点做协议/白名单/穿越校验」
- '并发保存同一 id 时后写覆盖先写，不出现半条记录'   # 来源: 项目规则「所有需求，考虑并发/异常/服务中断与恢复/弹性部署/云化多节点部署等场景，并设置对应用例。」
- 'path_traversal'   # 来源: 平台约定 错误码命名
```

- `原句` requires a verbatim quotation from `claim` or `promise` in this YAML. The validator checks the exact text.
- `项目规则` requires an exact rule from this assignment.
- `平台约定` must name a convention declared by the dispatcher, such as `错误码命名` / `纯函数无默认数据` / `需求显性化`.

**Do not write unsupported entries.** Leave the subsection in `what.unspecified` when evidence is missing. Never invent assertions or turn guesses into requirements.

## Writing rules

- Make each sentence a testable requirement (可验收) with a given input, expected result and observable failure.
- Specify the error code and trigger. Omit function names, line numbers and internal variables.
- Give units and ranges for numbers (seconds, bytes, records or characters). Avoid vague terms such as reasonable, appropriate or soon.
- Consider normal operation, errors, concurrency, and interruption and recovery (restart, reentry and idempotency). Include scenarios supported by the original statement or project rules in the relevant subsection. Leave the rest `unspecified`.
- Describe commitments and boundaries in requirements language. Omit implementation plans.

## Required self-check

```
python <draft-validate-command> <id>
```

Require `OK`. On FAIL, fix the draft until it passes. Leave the validator unchanged.

## Receipt for the dispatcher

1. Report additions by subsection (observable / forbidden / inputs / errors / nfr / io / errors / storage).
2. Count additions by source (原句 / 项目规则 / 平台约定).
3. List subsections remaining in `what.unspecified` with a one-sentence reason each.
4. Include the exact output of `<draft-validate-command>`.
