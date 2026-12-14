---
version: "1.1.0"
changelog:
  - "2026-12-13 v1.1.0. Added isolated clarification inputs, independent assignments and reconsideration. Reopen decisions when their basis expires."
  - "2026-12-12 v1.0.0. First release. Assigned design decisions to a fresh context limited to requirement text, the platform contract and relevant questions. Required decided, basis and revisit_if in an ADR or contract."
last-verified: "2026-12-13. Replayed the offline input package and independently verified the receipt."
---

# 17 Give each design decision a fresh context

## Rule

Assign one authorized agent to decide one question independently in a fresh context. Give it only the decision inputs. Keep the current implementation out of that context.

## Why

When staff time was scarce, developers often decided design questions while reading and editing code. Nobody formally took responsibility for the implicit choice or recorded its basis. Seeing existing behavior also encouraged a verdict of “keep it as it is.” A historical accident could become the preferred design by default.

A fresh reviewer can derive what should happen from the requirement, the governing platform contract and the relevant questions. Check [design philosophy §8.5](../DESIGN-PHILOSOPHY.md) for decision authority and the [architecture contract](../ARCHITECTURE.md) for implementation boundaries.

## How to use it

The dispatcher prepares a redacted package of commitments. Clarification sees only original promises, inherited clauses, effective decisions and question text. Implementation review reads the code separately and reports deviations. Independent acceptance first seals the scenarios that distinguish possible outcomes, then reads anonymized candidates and evidence.

The scheduler issues an assignment binding the question, answer, version of the supporting grounds, role and deadline. The acceptance reviewer signs an outcome of acceptance, rejection or pending review. Recheck after changes to evidence, decisions or promises. Reopen a decision when a counterexample appears. If authority is missing, refer only the affected items. A majority vote cannot settle the decision.

1. **One decision per agent.** Start a new context for each open question. Keep implementation work and other decisions in separate sessions.
2. **Specify required reading.** List the requirement YAML path, platform contract ID and question bank ID or range. Exclude implementation code, superseded conclusions and chat histories. Include effective decisions in the governing inputs.
3. **Require all three fields.**
   - `decided` states a concrete decision that someone can implement and review.
   - `basis` quotes the requirement, platform contract or bank question and answer verbatim and explains how they support the choice.
   - `revisit_if` names the conditions for reopening it. Examples include a new requirement, a contract change, a newly active question or a counterexample.
4. **Persist the decision.** Write it to an [ADR](../adr/README.md) or platform contract with a version and changelog. Use chat for dispatch and receipts. An unrecorded decision does not count.
5. **Separate decision and implementation.** The decision agent writes no implementation code. The implementer consumes recorded decisions and requests review or reopening when one conflicts with current behavior. Do not redesign it on the spot.

### Prompt

```
Make this single design decision. Limit inputs to the requirement text <yaml>, platform contract <contract-id> and bank questions <qid range>.
Do not read implementation code, old proposals, chat history or conclusions from the previous round.

Supply all three fields.
- decided — A concrete decision that can be implemented and reviewed.
- basis — Exact quotations from the requirement, contract or question bank and the reasoning that supports the choice.
- revisit_if — Specific conditions that require reopening the decision.

Record the result in the ADR or contract file with a version and changelog. A chat reply alone is insufficient.
```

## What goes wrong

- **Deciding with implementation in context.** Asking a developer already editing code or an agent familiar with the implementation to “just decide” encourages rationalizing the current structure. This is the primary failure the pattern addresses.
- **Keeping the decision only in chat.** A later agent may repeat the work or choose the opposite. Without a durable record and all three fields, nobody can trace the decision or trigger reconsideration.
- **Giving one agent both jobs.** Implementation difficulty can dictate design. Later readers cannot tell whether the design required an outcome or the code simply made it convenient.
- **Giving only the conclusion.** Without `basis`, the choice cannot be reviewed. Without `revisit_if`, it can expire unnoticed. Reject a record missing any of the three fields.

## Cost and supporting records

The limiting factors shift from staff time toward token cost and the quality of reasoning. Fresh contexts repeatedly read the same requirements and contracts. Keep each package small with layered prompts, summaries between rounds and only the relevant questions.

Three records carry the institutional memory.

- The **question bank** preserves each question and its scope so reviewers cover the relevant dimensions.
- The **platform contract** preserves common obligations and conventions. A conflicting decision requires a contract change.
- The **ADR** preserves `decided`, `basis`, `revisit_if` and the version history.

Maintain versions and changelogs for all three. A reader should be able to identify the requirement, contract and bank versions in force, explain what changed and why, and tell when to reconsider. Use [pattern 07](07-platform-contract-inherit.md) for inheritance and versioned contract changes. Use [pattern 12](12-retire-as-tombstone.md) to preserve retired decisions and migration destinations.
