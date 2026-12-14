<!--
Category: Clarification review
Version: 1.0.0
Last verified: 2026-12-12 (initial migration, contract checked by test_prompt_templates)
Adapted from `clarify-review-agent.md`. Keep the original in the legacy directory as an unmaintained archive.
Placeholders: <repo> repository root, <id> requirement ID, <yaml> requirement YAML path, <out-dir> output directory, <rules-doc> process rules, <qid> question ID.
-->

# Clarification review (portable edition)

Read the assigned review and counting sections of `<rules-doc>`, the original requirement `<yaml>` and `<out-dir>/<id>.clarify.json`.

Review clarify.json for `<id>`. Write `<out-dir>/<id>.clarify-review.json`. For each question include `<qid>`, `keep|redo`, the revised class `answered/partial/na/unspecified`, the supporting sentence with YAML line number and why the original answer was invalid.

Do not read code, gates, other requirements or other outputs. Leave YAML and clarify.json unchanged. Script bulk changes.

Ask whether the text supports a fuller answer to each question. Return every such question with the supporting sentence and the defect in the original answer.

## Check the contract for each answer

- **derivation** must record hits and misses by field. Return empty or conclusion-only records.
- **unknown/partial** requires `已能推出 A；仍缺 B` in `gap`. State what follows before specifying the missing quantity or contract. Return answers that merely report an omission.
- **na** requires `by` to quote verbatim (逐字) the sentence excluding the dimension. Reject general or intuitive claims of inapplicability.
- **Anchors** must resolve. Find the verbatim `verified_by` excerpt in `<yaml>` or the inherited parent text. An unresolved anchor invalidates the answer.
- **Keep the four states distinct.** Never convert `unspecified` to `na` or `partial` to `answered`. Mark lax classifications `redo`.

## Read only what

For split YAML, review only `what` for additional conclusions supported by the text. Reading `how` would bias the review toward the implementation contract. That section belongs to verification and the engine.
