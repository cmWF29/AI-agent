---
version: "2.0.0"
changelog:
  - "2026-12-12 v2.0.0. Added version, changelog and last-verified. Checked redactions of local absolute paths and internal IDs against the release rules. Aligned the header with INDEX. The method stayed the same."
  - "v1. Shared a platform contract through inherit and required missing parents and cycles to fail. Preserving raw parent what before flattening restored anchors. Recorded a keyword effect (22 to 30 questions and back), added duplicate checks and measured eight requirements. Shared gaps fell from 32 to 2, answered rose from 37 to 139 and unspecified fell from 244 to 140."
last-verified: "2026-12-12. A script checked all three v2 fields, the date and agreement with INDEX. The redaction scan found no drive-letter paths or specific internal IDs. A reviewer reread the text."
---

# 07 Declare shared terms once with `inherit`

## When to use it

Dozens or hundreds of requirements may share rules for encoding and time zones, module ownership and failure detection, retirement conditions, and compatibility after renaming. Copying each rule can turn one change into 80 edits and fill checklists with repeated gaps.

## What goes wrong

Copies can diverge into 18 versions in six months. Relying on “everyone knows” leaves the same questions unanswered. A comment template gives the execution and review tools nothing to apply.

## Prompt

```
Collect shared obligations in one platform requirement and inherit it.

1. Create <platform-contract-id> with callable: false and keep it enabled. Give each obligation an observable and a forbidden outcome.
2. Add inherit: [<platform-contract-id>] at the root of each child. Multiple parents are allowed.
3. Show the clarification reviewer the child's what and all parents' what sections. Answer anchors may refer to parent clauses.
4. Resolve inherit in the merged view. Fail closed on a missing parent or a cycle. Never silently drop the contract.
5. Do not copy the parent contract into child requirements.

Choose accurate, neutral wording. A domain keyword such as logs can activate an entire question group in every child. Avoid triggering unrelated business questions.
```

The [QA gate](../../scripts/gate_demand_qa.py) stores parent clauses under `inherited`. Its clarification path reports unresolved parents, including cycles. This review mechanism does not imply that the runtime executes the parent's `do`.

## Acceptance checks

- Across all requirements (18/18 or N/N), all four shared categories should be `answered` with traceable parent clauses.
- Test a missing parent and a cycle separately. Each must fail.
- Use a script to check each parent sentence for verbatim copies in the child bodies. Expect zero occurrences.
- Confirm that the checklist and gate read the same merged view and count the same questions.

## What happened

Flattening the parent before collecting its `what` lost the entire section. Every parent anchor failed. Reading the original `what` first fixed the merge.

The original-language equivalent of `runtime logs` activated eight questions, taking one requirement from 22 to 30. `runtime observation data` returned it to 22.

In a comparison of eight requirements, shared gaps fell from 32 to 2. The `answered` count rose from 37 to 139 and `unspecified` fell from 244 to 140. The last two gaps concerned separate issues in two children.

Some agents still recopied parent text. Automated duplicate checks kept `inherit` useful.
