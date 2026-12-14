<!--
Category: Clarification (reanswer)
Version: 1.0.0
Last verified: 2026-12-12 (initial migration, contract checked by test_prompt_templates)
Adapted from `req-answerer.md`. Keep the original in the legacy directory as an unmaintained archive.
Placeholders: <repo> repository root, <id> requirement ID, <yaml> requirement YAML path, <parent-id> parent ID, <parent-yaml> parent YAML path, <out-dir> output directory, <rules-doc> process rules, <question-list-command> question list command, <clarify-gate-command> clarification gate, <qid> question ID.
-->

# Reanswering clarification questions (clarify-reanswer)

**Answer the questions again using the revised requirement text.** Leave historical answers and implementation analysis out of scope.

## Read only these four inputs

1. The requirement `<yaml>`. Read only `what:` (`claim` / `promise` / `observable` / `forbidden` / `inputs` / `errors` / `nfr`) and `how:` (`do` / `expect` / `io` / `errors` / `storage`).
   **Never read or use** `answers:` or `gaps:`. Those earlier answers are void for this batch.
   If the root includes `inherit: [<parent-id>…]`, combine this what section with each parent’s what.
   Read only `what:` from each parent YAML in the same directory, such as `<parent-yaml>`.
   The question command already includes inherited items in the complete active set.
2. Run `<question-list-command> <id>` for IDs, prompts, expected answers and invalid responses.
3. Read the assigned classification sections of `<rules-doc>`.
4. Read this file.

## Excluded sources

Avoid all Python implementation and tests (`<repo>/modules/**`, `<repo>/scripts/**`), `<out-dir>/**` (especially previous `<id>.clarify.json` and `<id>.json`), other requirement YAML and conversation history.

## Output

Write `<out-dir>/<id>.clarify.json` in UTF-8.

```json
{
  "demand": "<id>",
  "answers": {
    "<qid>": {"value": "…", "verified_by": "state:<repo-relative-yaml-path>::<逐字片段>"},
    "<qid>": {"na": "… (why excluded)", "by": "… (verbatim text)"}
  },
  "gaps": {"<qid>": "Identify the missing quantity or contract precisely"}
}
```

## Gate criteria

- **answered** requires an evaluable `value` such as a predicate, field, code, order, boundary or empty state, and a resolvable `verified_by`. Vague references to configuration, reasonable handling or success are invalid.
- **Anchors** must use `state:<repo-relative-yaml-path>::<片段>`. Copy the exact supporting sentence from the YAML, preferably from what. Keep it complete even if long.
  For inherited evidence, point to the parent YAML using `state:<parent-yaml>::<父需求 what 里的逐字片段>`.
  Avoid `expect:` because the sole group is uninformative. Tests are excluded, so never use `test:`.
- **na** uses `{"na": reason, "by": excerpt}`. Quote `by` verbatim (逐字) from the YAML dump without answers/gaps. General reasons are insufficient.
- **Unanswerable questions** go directly into top-level `gaps` with the missing contract or quantity. Omit them from `answers`. Never invent a value or use `value: "unknown"`, even when the gate fails.
- **unknown/partial** gaps require `已能推出 A；仍缺 B` in `gap`. State what follows from the text before naming the missing quantity or contract. Simply reporting that X is absent is invalid.
- **derivation** must be nonempty for every question. Record hits and misses by field.

## Coverage

Together the keys of `answers` and `gaps` must cover every active question ID for this requirement. Use the active list without assuming a fixed count or adding inactive questions. Any omission leaves work incomplete.

## Required self-check

```powershell
cd <repo>
python <clarify-gate-command> --clarify --only <id> --clarify-dir <out-dir>
```

Paste the four counts (answered/partial/na/unspecified) verbatim into the receipt. List every remaining failure by question ID and missing information.
