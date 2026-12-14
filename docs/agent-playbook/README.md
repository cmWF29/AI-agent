# Agent playbook

These reusable prompts turn ambiguous requests for AI-written code into work that someone can test, trace to a decision and repeat. Use the [index](INDEX.md) to select patterns and the [Hive map](../../README.md) to find the current source of authority.

## Choosing prompts

Pick the three to five most relevant patterns. Using all of them at once dilutes the constraints and makes the first few dominate. Put the selected wording in the task instructions. When a workflow uses generated assignments, keep the dispatch itself to the assigned path as required by the [patrol playbook](../../tools/inspection/PATROL.md).

For parallel work, read [10](10-mechanical-scan-before-concurrency.md) and [11](11-concurrency-grouping-and-file-ownership.md) first. Prefer a runnable acceptance command with an exit code, then a reproducible count. Reserve manual inspection for questions those checks cannot settle.

## Reading a pattern

Patterns 01–12 use five sections in order.

1. **When to use it** explains where the pattern fits and where its scope ends.
2. **What goes wrong** describes failures the prompt is meant to prevent.
3. **Prompt** preserves reusable wording and constraints after redaction.
4. **Acceptance checks** give commands or measurable criteria wherever possible.
5. **What happened** records actual incidents and measurements from earlier runs.

Patterns 13–16 give the rule, rationale, steps and counterexamples. Pattern 17 also covers cost and supporting records.

## Why preserve exact wording?

Reconstructing an informal prompt from memory tends to drop the safeguards first. “Never substitute `na` for `unspecified`,” “never read old artifacts” and “leave gaps visible as failures” are part of the contract. Review changes to phrasing, prohibitions, field names and numbers accordingly.

Examples and old measurements describe their own runs. Consult the [design philosophy](../DESIGN-PHILOSOPHY.md) for current intent and authority and the [architecture contract](../ARCHITECTURE.md) for implementation boundaries. A proposed prompt alone cannot establish what a gate enforces today.

## Redaction

The release convention replaces local repository paths, internal system names, customer data and private network addresses with placeholders such as `<repo>/` and `internal-system` (“an internal system”). Preserve the method and measurements. Remove details that identify a specific organization.

## Version headers since v2

- `version` is the pattern's own semantic version. Patterns 01–12 reached 2.0.0. Patterns 13–17 started at 1.0.0 and 17 later reached 1.1.0.
- `changelog` records what changed in practice and why. The v2 entries document completed headers and the redaction review. Earlier entries draw on the incidents in each pattern.
- `last-verified` records a historical date and method. Most entries describe the 2026-12-12 checks. Pattern 17 records a 2026-12-13 replay.

The [index](INDEX.md) summarizes these records. When revising a pattern's contract, bump its version, append the change, refresh `last-verified` after verification and update the index together.
