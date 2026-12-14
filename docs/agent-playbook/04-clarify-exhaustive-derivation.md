---
version: "2.0.0"
changelog:
  - "2026-12-12 v2.0.0. Added version, changelog and last-verified. Checked redactions of local absolute paths and internal IDs against the release rules. Aligned the header with INDEX. The method stayed the same."
  - "v1. Derive the active set from the merged text and current answers. Seven follow-ups closed between a 64-question probe and a 57-question review. Sharing the loader recovered eight missing logging questions. One inherited keyword raised the count from 22 to 30 until rephrased."
last-verified: "2026-12-12. A script checked all three v2 fields, the date and agreement with INDEX. The redaction scan found no drive-letter paths or specific internal IDs. A reviewer reread the text."
---

# 04 Derive every active clarification question

## When to use it

Generate a checklist for a requirement, specification or interface contract when any unanswered applicable question must fail review. The number of questions can change as answers arrive.

## What goes wrong

A fixed list of, say, 22 questions can miss the central issue or ask about irrelevant details. Counting with empty answers leaves follow-ups open and inflates the denominator. Reading raw YAML in one tool and a merged view in another also produces different totals.

## Prompt

```
Derive the complete active question set.

1. Check each question's triggers, including keywords, routes, fields and write targets.
2. Evaluate them against the current text with inherited clauses merged. Select only active questions from the bank.
3. An answer can close a follow-up. Say whether the report counts before or after applying answers.
4. Use the same data and merge rules in the checklist and gate. A difference in counts for identical inputs is a tool defect. Investigate it.

Report answered / partial / na / unspecified counts, identify the source text and say whether you merged inheritance.
```

The original prompt assumed an answered question closed its follow-ups. The [QA gate](../../scripts/gate_demand_qa.py) evaluates `followup_if`. For an equality condition, an unfilled parent keeps the follow-up open. A filled parent keeps it open when its value matches the specified value. See the [question bank](../demand-question-bank.yaml).

## Acceptance checks

- For the same requirement, text and answers, the [checklist](../../tools/demand/demand_questions.py) and gate must agree.
- Reconcile the four counts to the total. Trace changes between rounds to the answers that changed applicability. Investigate tool changes separately.
- Use an empty-answer probe only to estimate an upper bound. Keep it out of the official denominator.

## What happened

The empty probe gave 64 questions. After answering, 57 applied. All seven others were closed follow-ups. Reporting 57 of 64 had made a complete review look unfinished.

Reading raw YAML in the checklist omitted eight logging questions visible to the gate. Sharing `load_record` fixed the mismatch.

The original-language equivalent of `runtime logs` triggered eight questions, taking one requirement from 22 to 30. Replacing it with `runtime observation data` restored 22. Check exact trigger text. A `mentions:` predicate looks for a literal substring.
