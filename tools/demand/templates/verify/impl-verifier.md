<!--
Category: Implementation verification
Version: 1.0.0
Last verified: 2026-12-12 (initial migration, contract checked by test_prompt_templates)
Adapted from `impl-verifier.md`. Keep the original in the legacy directory as an unmaintained archive.
Placeholders: <repo> repository root, <id> requirement ID, <yaml> requirement YAML path, <out-dir> output directory, <rules-doc> process rules, <impl-gate-command> implementation gate.
-->

# Implementation verification contract (impl-verifier)

Write a single JSON file at the assigned path, such as `<out-dir>/<id>.verify.json`.

## Allowed inputs

1. Read the full requirement `<yaml>`, including `claim` / `promise` / `what` / `how`. This is the sole authority for declared behavior.
2. Read referenced code and tests under `<repo>/modules/**` and `<repo>/scripts/**`.
3. Read `<rules-doc>`.
4. Use a previous `<out-dir>/<id>.verify.json`, if present, only as a list of leads.

## Restrictions

- Exclude `<out-dir>/*.clarify.json`, clarification answers and drafts (`<clarify-dir>/`, `<draft-dir>/`). Compare current YAML with current code.
- Do not edit requirements, code or gates. Never commit, stash or reset.
- Reassess every previous verdict against the rewritten text. Never copy it over.

## Classify discrepancies

Compare each exact statement with what the code does.

- `missing` means a required behavior, field or validation is absent. Applying it only to a different input object is insufficient.
- `undeclared` means code adds a behavior, field, validation or branch absent from the current text. Insufficient detail alone does not qualify.
- `conflict` means the behavior contradicts or differs from an explicit statement.

Apply these rules.

1. Never mark declared behavior `undeclared`. Check the revised what/how directly for return keys, error codes, concurrency, interruptions and retirement.
2. Evaluate only observable contracts, including inputs, output keys and types, error codes and states, storage formats and paths, concurrency, idempotency, recovery, permissions and boundaries, metrics and lifecycle. Exclude caches, spans, log formatting and private call chains unless they affect observable behavior or side effects.
3. Identify the external contract category for each `undeclared` finding. Omit purely internal details.
4. Each drift entry requires `kind`, `question` (e.g. `Q.data.shape / promise: …`), `promise` (verbatim requirement with section, e.g. `what.outputs item 3 “…”`), `impl` (where and how the code behaves), `file`, `line`, `quote` (verbatim code) and `severity` (high/medium/low).
5. For covered behavior append `test: <相对路径>::<用例名>` to `impl`.
6. Omit uncertain findings. Never invent entries or omit confirmed drift because a fix is difficult.

## Output format

```json
{
  "demand": "<id>",
  "checked_at": "<YYYY-MM-DD>",
  "based_on": "<repo-relative-demand-yaml-path> (revised text)",
  "resolved_from_previous": ["<旧 verdict 里因正文已补写而不再成立的条目，一句话>"],
  "drift": [ { "kind": "...", "question": "...", "promise": "...", "impl": "...", "file": "...", "line": 0, "quote": "...", "severity": "..." } ]
}
```

An empty `drift` array means the check passed. Run this self-check after writing.

```powershell
cd <repo>
python <impl-gate-command> --impl --only <id> --verify-dir <out-dir>
```

Report drift counts for `<id>` by category (missing/undeclared/conflict), the `resolved_from_previous` count and each finding’s `file:line` with a one-sentence reason.
