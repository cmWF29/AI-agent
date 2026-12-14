---
version: "2.0.0"
changelog:
  - "2026-12-12 v2.0.0. Added version, changelog and last-verified. Checked redactions of local absolute paths and internal IDs against the release rules. Aligned the header with INDEX. The method stayed the same."
  - "v1. Defined answered, partial, na and unspecified to prevent false passes. Counting partial as answered inflated completion across 107 requirements from 62% to 96%. Two na answers among 22 questions hid real gaps about sorting and empty states."
last-verified: "2026-12-12. A script checked all three v2 fields, the date and agreement with INDEX. The redaction scan found no drive-letter paths or specific internal IDs. A reviewer reread the text."
---

# 03 Keep gaps visible in all four answer states

## When to use it

Use this when a failed check means rework and reviewers have an incentive to make the result look better.

## What goes wrong

- Calling an omission `na` hides an `unspecified` answer.
- Counting `partial` as `answered` hides unfinished work.
- Fillers such as `unknown`, `tbd` and `see implementation` supply no answer.
- Broader keyword matches and new allowlist entries can make the same answers pass without improvement.

A false pass costs more than a visible failure because nobody goes back to repair it.

## Prompt

```
Choose exactly one state per question. Give your grounds.

- answered — Cite a specific sentence in the requirement or an inherited parent that supports the answer.
- partial — State what the text covers and what remains open.
- na — Explain why this question cannot apply to this requirement. Silence is insufficient.
- unspecified — The text is silent and you do not know. Record that gap.

Never substitute na for unspecified or answered for partial.
Avoid unsupported phrases such as “by convention,” “usually” or “see also.”
Never use implementation behavior to supply a missing promise.
For each answer quote the exact requirement, parent clause or established platform rule that supports it. If none exists, report the missing basis.
```

For live records, use the [answer contract](../demand-yaml.md) and [QA gate](../../scripts/gate_demand_qa.py). A substantive answer needs a resolvable `verified_by`. A lone `expect:1` remains `unspecified`. A supported answer with an outstanding inline `gap` remains `partial`. For `na`, quote `by` verbatim from the rendered body excluding `answers` and `gaps`.

## Acceptance checks

- Recompute the four counts from individual answers. Their sum must equal the size of the question set.
- Every `na` must carry a nonempty `by`.
- Trace ten `answered` entries back to their anchors. Fail any reference that cannot be resolved.
- Freeze the gate during review. Record a proposed change in an ADR first.

## What happened

Across 107 requirements the gate counted `partial` as `answered` and reported 96% completion. Corrections to `followup_active` and `classification` left the same answers at 62%. The original rule had inflated the result.

Watch for unusually frequent or clustered `na` answers. In one batch of 22 questions, two concerned sorting and empty states. Review confirmed that both were genuine gaps.
