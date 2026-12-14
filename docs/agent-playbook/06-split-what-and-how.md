---
version: "2.0.0"
changelog:
  - "2026-12-12 v2.0.0. Added version, changelog and last-verified. Checked redactions of local absolute paths and internal IDs against the release rules. Aligned the header with INDEX. The method stayed the same."
  - "v1. Separated public promises from implementation plans after four of 18 requirements listed codes only in how.errors. Reconciled a disclaimer with the deny audit. Used inheritance to control length without weakening the wording."
last-verified: "2026-12-12. A script checked all three v2 fields, the date and agreement with INDEX. The redaction scan found no drive-letter paths or specific internal IDs. A reviewer reread the text."
---

# 06 Separate `what` and `how` in YAML

## When to use it

Turn a business rule known mostly by word of mouth into a structured record that tools can question and execute.

## What goes wrong

One paragraph can bind public promises to implementation choices. Function names, files and data structures in `what` go stale during refactoring. Return semantics and error meanings buried in `how` let the implementer quietly change the promise. Disclaimers such as “out of scope this time” leave users guessing what they can rely on.

## Prompt

```
Write two sections for this business rule.

what describes the caller's observable contract.
- claim — Summarize the business operation in one sentence.
- promise — State a testable implication, such as “For every new kind of X, first declare Y in the specification.”
- observable — Write each result the caller can see as a sentence.
- forbidden — Name outcomes that must never occur. Avoid weak recommendations.
- inputs — Define required and optional arguments, domains and whitespace handling.
- errors — Identify the failure categories callers must distinguish. Leave enumeration names to implementation.
- nfr — Give one requirement each for concurrency, exceptions, service interruption and recovery, and elastic deployment.

how describes the execution plan.
- do — Give the statement tree, call order and argument sources.
- io — Specify field types, nullability, boundary values and error codes.
- errors — Give the actual error and status codes. The established platform convention “ApiError + business code + 4xx” can serve as a source.
- storage — Name the persistence location, serialization format, atomicity and cleanup owner.

Keep file names, function names and data structure names out of what.
Keep public promises such as “guarantees” and “must show the caller” out of how.
For every observable, forbidden and input entry, quote the exact source sentence, project rule or platform convention.
```

This prompt proposes the content of a review. For fields the engine consumes, check the [YAML guide](../demand-yaml.md), [schema adapter](../../ai_new/modules/agent_common/demand_engine/private/_schema.py) and [architecture contract §5](../ARCHITECTURE.md).

## Acceptance checks

- A tester can derive cases from `what` alone.
- An implementer can work from `how` without guessing what the promise means.
- Every code in `how` maps to a semantic category in `what.errors`.
- The number of unsourced entries is zero.

## What happened

Four of the first 18 requirements left `what.errors` empty while `how.errors` listed many codes. Separating caller-visible categories from concrete codes and citing the platform convention made all four traceable.

One draft promised “no persistence or audit this time,” yet the implementation wrote a `deny` audit. The clarified promise read “This operation saves neither `profiles` configuration nor credentials. Platform audit rules add one `deny` record.” That made the extent of the obligation clear while preserving the audit.

A single configuration-save requirement grew to 3 KB. Use [platform inheritance](07-platform-contract-inherit.md) to contain repetition while keeping precise wording.
