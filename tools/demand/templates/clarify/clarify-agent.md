<!--
Category: Clarification
Version: 1.1.0
Last verified: 2026-12-12 (initial migration, contract checked by test_prompt_templates)
Adapted from `clarify-agent.md`. Keep the original in the legacy directory as an unmaintained archive.
Placeholders: <repo> repository root, <id> requirement ID, <yaml> sanitized promise packet from dispatcher, <out-dir> output directory, <rules-doc> process rules, <question-list-command> question list command, <qid> question ID.
-->

# Clarification agent (portable edition)

Read the assigned sections of `<rules-doc>` and the packet `<yaml>`. The dispatcher uses input_packet.py to provide only this promise, effective decisions and essential facts. The full requirement and answers from this round are excluded. Get questions with `<question-list-command> <id>`.

Work on `<id>`. Write `<out-dir>/<id>.clarify.json`.

Do not read code (`.py` or tests), other requirement YAML, other outputs, conversation history, gate logic or anchor resolution. Leave other assignments for `<id>` and all YAML unchanged. Never convert unspecified to na. Script bulk changes.

Use four answer classes, `answered` / `partial` / `na` / `unspecified`.

- **derivation** is mandatory for every question. Record hits and misses field by field across the visible promise, inherited contracts and effective decisions.
- **partial** requires both the supported part and the remaining gap. Never mark the whole question unknown if part is derivable.
- **Fields** follow `answers[qid] = {value, status, gap, verified_by, evidence}`. For partial answers put the evaluable part in `value`, use `已能推出 A；仍缺 B` in `gap` and set `status` to `partial`.
- Use `verified_by = state:<repo-relative-yaml-path>::<逐字片段>` with the same path convention in `evidence[].file`. Only a concrete value, `"unknown"` or `"na"` is valid in `value`.
- Use **unknown** only after exhausting all fields without evidence. Format `gap` as `已能推出 A；仍缺 B`. Simply saying the requirement omits X is invalid.
- Never paraphrase the question as an answer. Quote verbatim and match anchor line numbers.
- Never reduce the workload with `na`. Its `by` must quote verbatim (逐字) the sentence excluding this dimension. General reasoning is insufficient.
- Keep code and gates out of scope.
- Write `<out-dir>/<id>.clarify.json`.

## Read only what in split YAML

When YAML separates `what:` (meaning) from `how:` (orchestration and implementation contract), read **only what**.
Use `claim` / `promise` / `observable` / `forbidden` / `inputs` / `errors` / `nfr`.

The `how:` fields `route` / `do` / `expect{given,calls,payload}` / `io` / `errors` / `storage` / `view`
belong to verification and the engine. Reading them would bias the gap analysis toward implementation details.

Report missing dimensions in what as `unknown` or `partial` with a `gap`. Never fill them from `how`.
