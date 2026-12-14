# Requirements engineering prompt templates (portable edition v1)

These six groups replace the legacy templates. Substitute paths and identifiers such as `<repo>` and `<id>` for your repository. The templates omit local absolute paths and internal IDs.

## Template origins and uses

| Group | Directory | Original filename | Purpose |
|---|---|---|---|
| Clarify | `clarify/` | `clarify-agent.md`, `req-answerer.md` (reanswer) | Answer questions from the requirement text and produce `answers` and `gaps` |
| Review | `review/` | `clarify-review-agent.md` | Give a `keep` or `redo` decision with evidence for each answer |
| Verify | `verify/` | `impl-verifier.md` | Compare implementation with requirements and report `missing`, `undeclared` or `conflict` drift |
| Fix | `fix/` | `req-writer.md` | Draft additions and repairs with a source for each |
| Judge | `judge/` | `req-reviewer.md` | Review a draft independently and return `PASS` or `REJECT` |
| Dispatch | `dispatch/` | `dispatch-template.md` | Supply the four assignment elements without repeating rules |

The fix template currently covers requirement drafts. If an agent later repairs implementation code using verification findings, add its template under `fix/` and retain the six groups.

## Placeholders

| Placeholder | Meaning |
|---|---|
| `<repo>` | Target repository root after migration |
| `<id>` | Requirement ID, with `<parent-id>` for the inherited parent |
| `<yaml>` / `<parent-yaml>` | Repository-relative paths to requirement and parent YAML |
| `<out-dir>` | Output directory for clarification, verification and related results |
| `<draft-dir>` | Requirement draft directory |
| `<rules-doc>` | Process rules document for the target repository |
| `<question-list-command>` | Local command to generate the question list |
| `<clarify-gate-command>` / `<impl-gate-command>` / `<draft-validate-command>` | Clarification gate, implementation gate and draft validator |
| `<template-path>` | Required template for the assignment |
| `<qid>` | Question ID, with `<suffix>` for the output file extension |

## Migration

- Retain the original directory as an unmaintained archive. Each new header identifies the original filename.
- Migration removes local identifiers and paths, standardizes placeholders and revises wording. Keep the same constraints and field contracts, including the four states, anchor rules, three source categories, three drift categories and receipt format.
- This directory takes precedence in a conflict. Update the process rules to switch references.

## Regression checks

The private test module `test_prompt_templates.py` renders these templates using a fixed requirement YAML with an unknown dimension and a question list. It checks that

- prompts assume no fixed answer count,
- prompts allow abstention when evidence is missing,
- `unknown` and `partial` gaps contain `已能推出 A；仍缺 B`,
- `na` includes a verbatim `by`,
- `derivation` is nonempty, and
- templates render, omit absolute drive paths and internal IDs, and contain all required markers for their group.

`scripts/test_prompt_templates.py` wraps the private tests. Run them directly with `scripts/run_tests.py --modules test_prompt_templates`.

## Suggested update to section 6 of the process rules

The coordinator can replace the template list and example at the end of section 6 with the following repository-relative references under `<repo>`. This directory does not update the rules automatically.

```
The six template groups live under tools/demand/templates/.
- Clarify with tools/demand/templates/clarify/clarify-agent.md (first answer) or clarify-reanswer.md (reanswer)
- Review with tools/demand/templates/review/clarify-review-agent.md
- Verify with tools/demand/templates/verify/impl-verifier.md
- Fix with tools/demand/templates/fix/demand-fix-agent.md
- Judge with tools/demand/templates/judge/demand-review-agent.md
- Dispatch with tools/demand/templates/dispatch/dispatch-template.md

Include only “Required reading: tools/demand/templates/<类别>/<文件>.md” for the template in a dispatch.
Do not repeat its contents. Update this section when templates change. Keep the old directory for archival use only.
```
