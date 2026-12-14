---
version: "2.0.0"
changelog:
  - "2026-12-12 v2.0.0. Added version, changelog and last-verified. Checked redactions of local absolute paths and internal IDs against the release rules. Aligned the header with INDEX. The method stayed the same."
  - "v1. Ran structural, count and hookup checks before dispatch. Merging stored answers for 199 requirements cleared 185 and located 58 open questions in 14. Repeating every answer would have cost tens of times more. Measured 78% recall in one assessment. Of 288 symbols, 223 were absent from the text and 65 appeared only in wiring fields. Kept candidate and confirmed counts separate."
last-verified: "2026-12-12. A script checked all three v2 fields, the date and agreement with INDEX. The redaction scan found no drive-letter paths or specific internal IDs. A reviewer reread the text."
---

# 10 Run automated checks before parallel review

## When to use it

For a backlog of dozens or hundreds of items that each need judgment, writing, new answers and verification, finish the repeatable checks before assigning reviewers.

## What goes wrong

Splitting the work by count across N agents can lead to 180 separate investigations of one shared defect. Automating interpretation creates another problem. Keyword matches can produce enough false positives to require a second review. A scanner reporting five missing keys gives no grounds to add five new promises.

## Prompt

```
Complete the automated checks before dispatch.

1. Check required fields, hook registration, reproducible counts and the four categories of shared gaps.
2. Leave interpretation to reviewers. Does a sentence make a promise? Can callers see this key? Does this behavior exceed the contract?
3. Report only candidates, each with file:line. Record drift only after a reviewer confirms it against the code.
4. Report candidate and confirmed counts separately. Never count all candidates as defects.
5. Decide how to schedule parallel work after scanning. Group by module family to share code and context. Alphabetical order loses that advantage.
```

Use family groupings for scheduling. For independent judgments, [design philosophy §8.5](../DESIGN-PHILOSOPHY.md) calls for a fresh context per requirement.

## Acceptance checks

- Save a reproducible table with one object per row, the four answer counts and the list of gaps. Two runs on the same inputs must agree.
- Measure recall and precision. One assessment reported 78% recall of known gaps. About 77% of reported symbols were genuinely absent from the text. This measures candidate quality, leaving defect confirmation to reviewers.
- Persist every object's automated findings before parallel work starts so workers can use them directly.

## What happened

A script combined existing answers to compute clarification counts for 199 requirements. It cleared 185 immediately and located 58 open questions across 14 others. Dispatching 199 agents to answer again would have cost an estimated tens of times as much and risked damaging correct answers.

A literal-key scan missed three of 18 known gaps because constant tuples supplied the keys. It could not see dynamically assembled error codes. Report recall for each sample. Three misses out of 18 imply 15/18 detected, a different figure from the separately reported 78%.

Of 288 reported symbols, 223 never appeared in the text. The other 65 appeared only in wiring fields. Reviewers had to decide whether those references declared the behavior. Without this breakdown, they could have treated all 65 as defects.
