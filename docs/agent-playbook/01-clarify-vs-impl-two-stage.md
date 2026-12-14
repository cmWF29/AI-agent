---
version: "2.0.0"
changelog:
  - "2026-12-12 v2.0.0. Added version, changelog and last-verified. Checked redactions of local absolute paths and internal IDs against the release rules. Aligned the header with INDEX. The method stayed the same."
  - "v1. Split clarification and implementation review to keep each from accommodating the other. For 18 requirements we found 424 gaps and 42 drift findings. After a rewrite, fresh reviewers with no prior artifacts discarded 34 stale findings and confirmed eight."
last-verified: "2026-12-12. A script checked all three v2 fields, the date and agreement with INDEX. The redaction scan found no drive-letter paths or specific internal IDs. A reviewer reread the text."
---

# 01 Separate clarification from implementation review

## When to use it

A requirement may omit a promise. The implementation may break a promise. Judge each question independently and produce separate records, especially when reviewing a large backlog in batches.

## What goes wrong

A reviewer reading text and code together may see absent code and report a gap in the requirement, then see missing text and report unauthorized behavior. A single table obscures which side needs work.

The team may rewrite the promise to save coding time or reduce the implementation to the vaguest reading of the text to avoid writing a precise promise. Both records then mislead the next reviewer.

## Prompt

**Implementation review**

```
Judge only whether the implementation violates the current written requirement.

Use exactly three kinds of drift.
- conflict — The code contradicts or differs from an explicit statement.
- undeclared — The code adds a behavior, field, check or branch that the text never declares.
- missing — The text explicitly requires a behavior, field or check that you cannot find in the code.

Respect these limits.
- Insufficient detail alone is a clarification gap. Leave it to clarification. Do not mark it undeclared.
- Never read earlier verdicts or answer sheets. Use only the current text, code and tests.
- Leave both the text and the code intact. Report findings only.
```

**Clarification**

```
Determine how much the text actually settles.

Answer every active question for this requirement.
- Cite a basis for each answer or state that none exists. Anchors can identify an exact sentence, a parent clause or a referenced code location.
- Use unspecified for missing grounds. Reserve na for a genuinely irrelevant question and explain why it cannot apply.
- Never read implementation code to fill in missing promises. An omission remains an omission.
```

A code location can identify evidence for verification. Keep implementation evidence out of the clarification decision. See [design philosophy §8.5](../DESIGN-PHILOSOPHY.md).

## Acceptance checks

- Keep two artifacts. Run `gate --clarify` and `gate --impl` separately and record both exit codes. Here `gate` stands for `python scripts/gate_demand_qa.py`. See the [QA gate](../../scripts/gate_demand_qa.py).
- Neither table may use the other to excuse a finding. “Clarification never asked about it” cannot dismiss implementation drift.
- Randomly sample five failures and check by hand whether each belongs to clarification or implementation review.

## What happened

One gate once grouped `unspecified` and `undeclared` under “noncompliant.” For the same requirement it recommended both adding text and removing code.

On the first separate runs for 18 requirements, `--clarify` found 424 gaps and `--impl` reported 42 instances of `drift`. Of those, 34 judgments predated a rewrite. The combined report had hidden their age. **Reassess implementation after a rewrite.** [Fresh agents](08-fresh-agent-no-old-artifacts.md) who had no access to old artifacts confirmed eight real problems.
