---
version: "2.0.0"
changelog:
  - "2026-12-12 v2.0.0. Added version, changelog and last-verified. Checked redactions of local absolute paths and internal IDs against the release rules. Aligned the header with INDEX. The method stayed the same."
  - "v1. Prohibited weakening checks or rewriting intent for a pass. After 210 lines were removed, refreshed stale coverage data with --append to recover from 97%. Required evidence in resolved_from_previous for 34 stale findings. Required by for na and proposed alerts for unusual rates."
last-verified: "2026-12-12. A script checked all three v2 fields, the date and agreement with INDEX. The redaction scan found no drive-letter paths or specific internal IDs. A reviewer reread the text."
---

# 05 Keep a failing gate independent of the fix

## When to use it

When a gate has good grounds to fail and a real repair is expensive, protect the criteria from pressure to pass.

## What goes wrong

- Adding `# noqa`, `# pragma: no cover` or a coverage `omit` for hard-to-test files.
- Lowering a threshold from 100 to 90 to be “realistic.”
- Editing the keyword list to pass the current answers.
- Rewriting the requirement to describe existing code or cutting behavior to fit vague wording.
- Asking the assigned agent to “optimize the gate while you're there.”

A manipulated pass can be worse than having no gate. People stop looking at the evidence.

## Prompt

```
Keep the failure visible until the underlying problem is fixed.

Do not change the gate's decision logic, thresholds, allowlists or exemptions.
Do not add noqa, pragma: no cover or omit.
Do not rewrite a requirement, specification or contract to fit the current implementation.
Do not reduce the implementation to fit ambiguous text. Clarify the promise first.
Do not delete failed entries from the artifact or give them unrecognized classifications.

If you believe the gate itself is wrong, follow these steps.
1. Stop and document the rule, input, expected result and actual result.
2. Refer the decision to the human reviewer responsible for the ADR and gate change.
3. Leave the gate intact this round. Do not bypass it.
```

The example assigns the ADR to a human. Follow the actual delegation of authority in [design philosophy §8.5](../DESIGN-PHILOSOPHY.md) for a live decision.

## Acceptance checks

- Check `git diff` for zero changes to gate scripts and coverage configuration. Any authorized change needs a corresponding ADR number.
- The review calls for zero `pragma`, `noqa` and `omit` exclusions in the coverage report.
- Link each new pass to a specific code or text change and a test.
- Manually rerun the gate for three newly passing requirements. All three must still pass.

## What happened

Coverage fell to 97%. Omitting a difficult module looked convenient, but deleting 210 lines had left old coverage results pointing at the wrong lines. In that run, refreshing the coverage data with `--append` restored the result.

The old gate counted only three `kind` values. An unknown value could hide a stale finding. Reviewers instead required `resolved_from_previous` and supporting grounds. The historical account calls eight findings stale in one passage. Its changelog and [patterns 01](01-clarify-vs-impl-two-stage.md) and [08](08-fresh-agent-no-old-artifacts.md) agree on 34 stale findings and eight confirmed problems out of 42. The [current gate](../../scripts/gate_demand_qa.py) rejects unknown kinds. The [review template](../../tools/demand/templates/verify/impl-verifier.md) records prior resolutions.

Calling uncertainty `na` can have the same effect without editing the gate. Require `by` for every `na` and flag unusual rates for review. The rate alert is a recommendation.
