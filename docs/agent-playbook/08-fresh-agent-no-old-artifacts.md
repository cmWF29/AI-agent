---
version: "2.0.0"
changelog:
  - "2026-12-12 v2.0.0. Added version, changelog and last-verified. Checked redactions of local absolute paths and internal IDs against the release rules. Aligned the header with INDEX. The method stayed the same."
  - "v1. Restricted reassessment to current text, code and tests. Two attempts using old artifacts kept 34 stale findings among 42. A fresh review confirmed eight. Required a template path because a dispatch summary compressed 200 lines into three sentences and lost the later rules."
last-verified: "2026-12-12. A script checked all three v2 fields, the date and agreement with INDEX. The redaction scan found no drive-letter paths or specific internal IDs. A reviewer reread the text."
---

# 08 Give fresh reviewers no hints from old work

## When to use it

Reassess a batch after the text changes, the previous answers prove too lenient or earlier verdicts become unreliable.

## What goes wrong

Asking the same agent to “look again” leaves the old verdict in context. Letting a new agent read prior answer sheets or findings encourages piecemeal corrections. Directions such as “refer to the previous judgment” and “improve on the existing result” have the same effect. A polished rewrite can reproduce every systematic error.

## Prompt

```
Start this review from scratch.

- Use only the current requirement or specification (<path>), code (<path>) and tests (<path>).
- Never open old answer sheets (*.clarify.json), prior verdicts (*.verify.json), backups (*_before_*) or previous drafts (*.draft.*), even if present.
- Avoid wording such as “keep the last result,” “reuse the earlier judgment” or “consistent with the previous conclusion.”
- Cite a current requirement sentence or code location for every finding. If you find no grounds, say so.

The dispatcher must point to the rules with “Required reading <templates/xxx.md>.”
Keep the rules in the template. Repeating them in the dispatch can dilute or alter them and make obligations sound optional.
```

This example covers implementation reassessment. For clarification, apply the [input limits in pattern 17](17-decisions-go-to-fresh-context.md). Carry forward governing decisions under [design philosophy §8.5](../DESIGN-PHILOSOPHY.md). Withhold earlier workers' conclusions.

## Acceptance checks

- After independent delivery, the coordinator compares answers to identical questions. The historical check expected disagreement above 0%. If a whole batch agrees, audit the process. Never require a reviewer to invent a difference.
- A search in the source language for equivalents of “previous round,” “earlier,” “reuse” and “retain” should find zero references to reused judgments.
- Sample five findings and resolve each anchor to an existing passage.
- Check that the dispatch gives the template path and leaves the rule text in the template.

## What happened

Of 42 drift findings, 34 were stale and eight were real. Twice the original agents reviewed the old artifacts and retained all 34 because they seemed well supported. Fresh agents using the same text and code without prior artifacts confirmed just the eight in one pass.

A 200-line template became three sentences in a dispatch summary. The fourth rule and everything after it disappeared.
